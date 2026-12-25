-- pob_mcp API: JSON dispatcher + tool implementations.
-- Runs inside PoB's own Lua state after HeadlessWrapper.lua has initialised PoB.
-- Globals used from PoB: build, main, launch, data, runCallback, wipeGlobalCache,
-- new, StripEscapes, calcLib, SkillType, LoadModule, treeVersions, latestTreeVersion.
local itemProblems = ...
local dkjson = require("dkjson")
local t_insert = table.insert
local t_concat = table.concat
local m_min, m_max, m_floor, m_ceil, m_huge = math.min, math.max, math.floor, math.ceil, math.huge

API = { }

-- ====================================================================== helpers
local function fail(fmt, ...)
	local msg = select("#", ...) > 0 and string.format(fmt, ...) or fmt
	error({ msg = msg }, 0)
end

local EMPTY_ARRAY = setmetatable({ }, { __jsontype = "array" })
local function arr(t)
	-- make sure empty Lua tables are encoded as [] and not {}
	if next(t) == nil then
		return setmetatable(t, { __jsontype = "array" })
	end
	return t
end
local function obj(t)
	if next(t) == nil then
		return setmetatable(t, { __jsontype = "object" })
	end
	return t
end

local function jsonSafe(v, depth, seen)
	depth = depth or 0
	local tv = type(v)
	if tv == "nil" or tv == "boolean" or tv == "string" then
		return v
	elseif tv == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			return tostring(v)
		end
		return v
	elseif tv == "table" then
		seen = seen or { }
		if seen[v] then
			return "<cycle>"
		end
		if depth > 6 then
			return "<table>"
		end
		seen[v] = true
		local out = { }
		local n = #v
		local count = 0
		local isArray = n > 0
		for k in pairs(v) do
			count = count + 1
			if type(k) ~= "number" then
				isArray = false
			end
		end
		if isArray and count ~= n then
			isArray = false
		end
		if isArray then
			for i = 1, n do
				out[i] = jsonSafe(v[i], depth + 1, seen)
			end
		else
			local c = 0
			for k, val in pairs(v) do
				c = c + 1
				if c > 3000 then
					out["<truncated>"] = true
					break
				end
				out[tostring(k)] = jsonSafe(val, depth + 1, seen)
			end
			if c == 0 then
				obj(out)
			end
		end
		seen[v] = nil
		return out
	else
		return "<" .. tv .. ">"
	end
end

local function strip(s)
	if type(s) ~= "string" then
		return s
	end
	return (StripEscapes(s))
end

local function lower(s)
	return type(s) == "string" and s:lower() or ""
end

-- all whitespace separated words of query must occur (plain, case-insensitive) in the haystack
local function matchWords(haystack, words)
	for _, w in ipairs(words) do
		if not haystack:find(w, 1, true) then
			return false
		end
	end
	return true
end
local function splitWords(q)
	local words = { }
	for w in lower(q):gmatch("%S+") do
		t_insert(words, w)
	end
	return words
end

local function round(v, digits)
	if type(v) ~= "number" then
		return v
	end
	if v ~= v or v == math.huge or v == -math.huge then
		return tostring(v)
	end
	local mult = 10 ^ (digits or 2)
	return m_floor(v * mult + 0.5) / mult
end

-- PoB error prompt -> plain one-paragraph message (drops the GUI key hints)
local function cleanPrompt(msg)
	msg = strip(tostring(msg))
	msg = msg:gsub("^Error:%s*", "")
	local cut = msg:find("\nv[%d%?]") or msg:find("\nPress Enter")
	if cut then
		msg = msg:sub(1, cut - 1)
	end
	return (msg:gsub("%s+$", ""))
end

-- Raise if PoB swallowed an error into its on-screen prompt; drop GUI popups.
local function checkPrompt(context)
	if launch.promptMsg then
		local msg = cleanPrompt(launch.promptMsg)
		launch.promptMsg = nil
		fail("PoB error%s: %s", context and (" during " .. context) or "", msg)
	end
end
local function dropPopups()
	local titles = { }
	if main.popups and #main.popups > 0 then
		for _, popup in ipairs(main.popups) do
			t_insert(titles, strip(tostring(popup.title or "?")))
		end
		main.popups = { }
	end
	return titles
end

local function ensureBuild()
	if main.mode ~= "BUILD" or not build.spec or not build.calcsTab or not build.calcsTab.mainOutput then
		fail("no build is loaded (PoB mode=%s); call new_build or load_build first", tostring(main.mode))
	end
end

-- The part of PoB's recalculation that the tools read (output, warnings, granted skills, weapon set bindings),
-- without the Calcs tab and the drawing
local function buildMainOutput()
	local calcsTab, skillsTab = build.calcsTab, build.skillsTab
	wipeGlobalCache()
	build.outputRevision = build.outputRevision + 1
	calcsTab.mainEnv = calcsTab.calcs.buildOutput(build, "MAIN")
	if skillsTab:ReconcileSocketGroupWeaponSets(calcsTab.mainEnv) then
		wipeGlobalCache()
		calcsTab.mainEnv = calcsTab.calcs.buildOutput(build, "MAIN")
		skillsTab:CacheSocketGroupWeaponSetValidity(calcsTab.mainEnv)
	end
	calcsTab.mainOutput = calcsTab.mainEnv.player.output
	calcsTab.calcs.initEnv(build, "CALCULATOR") -- adds the rune limit warnings to mainEnv
	build:RefreshStatList()
	build.buildFlag = false
end

local trialRunning = false -- set by runTrials: changes that are undone later need only the main output
local function recalc(context)
	ensureBuild()
	build.buildFlag = true
	if trialRunning then
		buildMainOutput()
	else
		runCallback("OnFrame")
	end
	checkPrompt(context or "recalculation")
	if build.buildFlag then
		fail("PoB did not recalculate the build (buildFlag still set)")
	end
end

-- One calculator pass, as PoB does for its tooltips: about 5 ms instead of 130 ms, and the build stays as it is.
-- `override` (addNodes, removeNodes, mainSocketGroup) must be a new table each time, because PoB writes into it.
-- PoB can also reuse parts of an earlier environment (`accelerate`), but that gives wrong numbers here.
local passCount = 0
local function calcPass(override)
	passCount = passCount + 1
	wipeTable(GlobalCache.cachedData.CALCULATOR)
	local calcs = build.calcsTab.calcs
	local env = calcs.initEnv(build, "CALCULATOR", override)
	env.triggerSourceCache = { }
	calcs.perform(env)
	return env.player.output, env
end

-- what PoB collects in env.skillsUsed, which only its full recalculation fills
local function skillsUsed(env)
	local used = { }
	for _, skill in ipairs(env.player.activeSkillList) do
		for _, effect in ipairs(skill.effectList) do
			used[effect.grantedEffect.name] = true
		end
		for _, minionSkill in ipairs(skill.minion and skill.minion.activeSkillList or { }) do
			used[minionSkill.activeEffect.grantedEffect.id] = true
		end
	end
	return used
end

-- Enemy debuffs that need an explicit source, with the word stem that names them in mods, stats and gem texts
local DEBUFFS = {
	{ "conditionEnemyArmourBroken", "break" }, { "conditionEnemyBlinded", "blind" }, { "conditionEnemyCrushed", "crush" },
	{ "conditionEnemyDazed", "daze" }, { "conditionEnemyDebilitated", "debilitat" }, { "conditionEnemyHindered", "hinder" },
	{ "conditionEnemyIntimidated", "intimidat" }, { "conditionEnemyMaimed", "maim" }, { "conditionEnemyPinned", "pin" },
	{ "conditionEnemyTaunted", "taunt" }, { "conditionEnemyUnnerved", "unnerv" },
}

-- Debuffs that the config switches on although no passive, item or gem of the build mentions them
local function unsourcedDebuffs()
	local input, texts = build.configTab.input, nil
	local out = { }
	for _, debuff in ipairs(DEBUFFS) do
		local var, stem = debuff[1], debuff[2]
		if input[var] then
			if not texts then
				texts = { }
				for _, node in pairs(build.calcsTab.mainEnv.allocNodes) do
					t_insert(texts, t_concat(node.sd or { }, "\n"))
				end
				for _, item in pairs(build.calcsTab.mainEnv.player.itemList) do
					t_insert(texts, item:BuildRaw())
				end
				for _, group in ipairs(build.skillsTab.socketGroupList) do
					for _, gem in ipairs(group.enabled and group.gemList or { }) do
						local effect = gem.enabled and gem.gemData and gem.gemData.grantedEffect
						if effect then
							t_insert(texts, effect.name .. "\n" .. (effect.description or ""))
							for _, set in ipairs(effect.statSets or { }) do
								t_insert(texts, t_concat(set.stats or { }, "\n"))
								for _, stat in ipairs(set.constantStats or { }) do
									t_insert(texts, stat[1])
								end
							end
						end
					end
				end
				texts = t_concat(texts, "\n"):lower()
			end
			if not texts:find("%f[%a]" .. stem) then
				t_insert(out, string.format("%s is on, but no passive, item or gem of the build mentions it", var))
			end
		end
	end
	return out
end

local function nodeList(nodes, limit)
	local out = { }
	for i, node in ipairs(nodes) do
		if limit and i > limit then
			t_insert(out, string.format("and %d more", #nodes - limit))
			break
		end
		t_insert(out, string.format("%d %s", node.id, strip(node.dn)))
	end
	return t_concat(out, ", ")
end

-- Nodes of `only` that the links of the tree do not connect to the class start over the nodes of `alloc`
-- (node id -> 0, or weapon set 1-3), the unallocated nodes that would connect them (nearest first, not a minimum)
-- and those that no path reaches.
local function treeGaps(spec, alloc, only)
	local gaps = { }
	local function byId(a, b) return a.id < b.id end
	for set = 0, 3 do
		local function usable(node)
			return alloc[node.id] and not node.isFreeAllocate and (alloc[node.id] == 0 or alloc[node.id] == set)
		end
		local connected, queue = { }, { }
		local function flood(node)
			connected[node.id] = true
			t_insert(queue, node)
			while #queue > 0 do
				for _, other in ipairs(table.remove(queue).linked) do
					if usable(other) and not connected[other.id] then
						connected[other.id] = true
						t_insert(queue, other)
					end
				end
			end
		end
		for _, node in pairs(spec.allocNodes) do
			if node.type == "ClassStart" or node.type == "AscendClassStart" then
				flood(node)
			end
		end
		local lost = { }
		for id, mode in pairs(alloc) do
			local node = spec.nodes[id]
			if mode == set and only[id] and node and not connected[id] and usable(node) then
				t_insert(lost, node)
			end
		end
		local missing, left = { }, #lost
		while left > 0 do
			local from, frontier, hit = { }, { }, nil
			for id in pairs(connected) do
				from[id] = false
				t_insert(frontier, spec.nodes[id])
			end
			while #frontier > 0 and not hit do
				local nextFrontier = { }
				for _, node in ipairs(frontier) do
					for _, other in ipairs(node.linked) do
						if from[other.id] == nil and other.type ~= "ClassStart" and not other.isFreeAllocate
							and (not alloc[other.id] or usable(other)) then
							from[other.id] = node
							if alloc[other.id] == set and only[other.id] then
								hit = other
								break
							end
							t_insert(nextFrontier, other)
						end
					end
					if hit then break end
				end
				frontier = nextFrontier
			end
			if not hit then
				break
			end
			local step = from[hit.id]
			while step and not connected[step.id] do
				if not alloc[step.id] then
					t_insert(missing, step)
				end
				connected[step.id] = true
				step = from[step.id]
			end
			flood(hit)
			left = 0
			for _, node in ipairs(lost) do
				left = left + (connected[node.id] and 0 or 1)
			end
		end
		if #lost > 0 then
			local unreached = { }
			for _, node in ipairs(lost) do
				if not connected[node.id] then
					t_insert(unreached, node)
				end
			end
			t_insert(gaps, { set = set, lost = lost, missing = missing, unreached = unreached })
		end
	end
	return gaps
end

-- Allocated node ids of every <Spec> of a build XML, as PoB stores them
local function specAllocs(xml)
	local out = { }
	local tree = (xml:gsub("<!%-%-.-%-%->", "")):match("<Tree[%s>].-</Tree>") or ""
	for spec in (tree:gsub("<Spec%s", "\0%0")):gmatch("%z([^%z]*)") do
		local alloc = { }
		for id in (spec:match("^<Spec[^>]-%snodes=[\"']([^\"']*)") or ""):gmatch("%d+") do
			alloc[tonumber(id)] = 0
		end
		for set, ids in spec:gmatch("<WeaponSet(%d)%s+nodes=[\"']([^\"']*)") do
			for id in ids:gmatch("%d+") do
				alloc[tonumber(id)] = tonumber(set)
			end
		end
		t_insert(out, alloc)
	end
	return out
end

local function allocKey(spec)
	local ids = { }
	for id in pairs(spec.allocNodes) do
		t_insert(ids, id)
	end
	table.sort(ids)
	return t_concat(ids, ",")
end

-- When PoB loads a build, it drops allocated nodes that are not connected to the class start. Keep the warning for
-- the nodes of `alloc` (the XML) that it dropped, shown until the tree changes.
local function droppedAtLoad(spec, alloc)
	local only, kept = { }, { }
	for id, mode in pairs(alloc) do
		if spec.nodes[id] and not spec.allocNodes[id] then
			only[id], kept[id] = true, mode
		end
	end
	if not next(only) then
		return nil
	end
	for id, node in pairs(spec.allocNodes) do
		kept[id] = node.allocMode or 0
	end
	local dropped, missing, unreached, seen = { }, { }, { }, { }
	local function add(list, node)
		if not seen[node.id] then
			seen[node.id] = true
			t_insert(list, node)
		end
	end
	for _, gap in ipairs(treeGaps(spec, kept, only)) do
		for _, node in ipairs(gap.lost) do add(dropped, node) end
		for _, node in ipairs(gap.missing) do add(missing, node) end
		for _, node in ipairs(gap.unreached) do t_insert(unreached, node) end
	end
	if #dropped == 0 then
		return nil
	end
	local byId = function(a, b) return a.id < b.id end
	table.sort(dropped, byId)
	table.sort(missing, byId)
	local line = string.format("Passive tree: PoB dropped %d node(s) at load because they are not connected to the class start in the game: %s",
		#dropped, nodeList(dropped, 12))
	if #missing > 0 then
		line = line .. string.format("; reconnecting them needs about %d more point(s): %s", #missing, nodeList(missing))
	end
	if #unreached > 0 then
		line = line .. string.format("; %d cannot be reconnected", #unreached)
	end
	return { line = line .. " (shown until the tree changes)", key = allocKey(spec) }
end

-- allocated nodes reached from the starts over allocated nodes, without the link a-b
local function reachedWithout(spec, a, b)
	local reached, queue = { }, { }
	for id, node in pairs(spec.allocNodes) do
		if node.type == "ClassStart" or node.type == "AscendClassStart" then
			reached[id] = true
			t_insert(queue, node)
		end
	end
	while #queue > 0 do
		local node = table.remove(queue)
		for _, other in ipairs(node.linked) do
			if other.alloc and not reached[other.id] and not ((node.id == a and other.id == b) or (node.id == b and other.id == a)) then
				reached[other.id] = true
				t_insert(queue, other)
			end
		end
	end
	return reached
end

-- Also name links that a build needs and that are drawn across an unallocated node (data_patch.lua removes the
-- false ones, keeps the rest).
local function treeWarnings(spec)
	local out = { }
	local dropped = spec.pobMcpDropped
	if dropped and dropped.key == allocKey(spec) then
		t_insert(out, dropped.line)
	end
	for _, c in ipairs(spec.tree.pobMcpCrossings or { }) do
		local a, b = spec.nodes[c.a], spec.nodes[c.b]
		local free = { }
		for _, id in ipairs(c.crossed) do
			if spec.nodes[id] and not spec.nodes[id].alloc then
				t_insert(free, spec.nodes[id])
			end
		end
		if a and b and a.alloc and b.alloc and #free > 0 then
			local reached = reachedWithout(spec, c.a, c.b)
			if not (reached[c.a] and reached[c.b]) then
				t_insert(out, string.format("Passive tree: the link %d %s - %d %s is drawn across unallocated %s; check in the game that it exists",
					a.id, strip(a.dn), b.id, strip(b.dn), nodeList(free)))
			end
		end
	end
	return out
end

local function warnings()
	local out = { }
	for _, line in pairs(build.controls.warnings and build.controls.warnings.lines or { }) do
		t_insert(out, strip(line))
	end
	local env = build.calcsTab.mainEnv
	local mainSkill = env and env.player and env.player.mainSkill
	if mainSkill and mainSkill.activeEffect and mainSkill.activeEffect.statSet and mainSkill.activeEffect.statSet.skillFlags
		and mainSkill.activeEffect.statSet.skillFlags.disable then
		t_insert(out, "Main skill disabled: " .. strip(tostring(mainSkill.disableReason or "?")))
	end
	for _, node in pairs(build.spec.allocNodes) do
		if node.isMultipleChoice then
			local names, chosen = { }, false
			for _, option in ipairs(node.linked) do
				if option.isMultipleChoiceOption then
					t_insert(names, strip(option.dn))
					chosen = chosen or option.alloc
				end
			end
			if not chosen then
				table.sort(names)
				t_insert(out, string.format("%s has no option allocated; allocate one of: %s", strip(node.dn), t_concat(names, ", ")))
			end
		end
	end
	for _, slot in ipairs(build.itemsTab.orderedSlots) do
		local item = build.itemsTab.items[slot.selItemId]
		local level = item and item.requirements.level or 0
		if level > build.characterLevel and (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) then
			t_insert(out, string.format("%s: %s needs level %d", slot.slotName, strip(item.name), level))
		end
	end
	for _, line in ipairs(unsourcedDebuffs()) do
		t_insert(out, line)
	end
	local o = build.calcsTab.mainOutput
	for _, attr in ipairs({ "Str", "Dex", "Int" }) do
		local req = o["Req" .. attr]
		if req and o[attr] and req > o[attr] then
			t_insert(out, string.format("Unmet %s requirement: have %d, need %d", attr, o[attr], req))
		end
	end
	for _, line in ipairs(treeWarnings(build.spec)) do
		t_insert(out, line)
	end
	return arr(out)
end

local SUMMARY_KEYS = { "Life", "EnergyShield", "Mana", "Spirit", "CombinedDPS", "FullDPS", "TotalDPS", "TotalEHP" }
local function summary()
	local o = build.calcsTab.mainOutput
	local s = { }
	for _, k in ipairs(SUMMARY_KEYS) do
		if type(o[k]) == "number" then
			s[k] = round(o[k], 1)
		end
	end
	local mainSkill = build.calcsTab.mainEnv.player.mainSkill
	if mainSkill and mainSkill.activeEffect and mainSkill.activeEffect.grantedEffect then
		s.mainSkill = mainSkill.activeEffect.grantedEffect.name
	end
	return s
end

-- ====================================================================== engine info
function API.engine_info()
	local tree = main.tree[latestTreeVersion]
	local classes = { }
	if tree then
		for classId, class in pairs(tree.classes) do
			local ascendancies = { }
			for ascId, asc in pairs(class.classes or { }) do
				if ascId ~= 0 then
					t_insert(ascendancies, asc.name)
				end
			end
			table.sort(ascendancies)
			t_insert(classes, { id = classId, name = class.name, ascendancies = arr(ascendancies) })
		end
		table.sort(classes, function(a, b) return a.id < b.id end)
	end
	local nGems, nUniques, nBases = 0, 0, 0
	for _ in pairs(data.gems) do nGems = nGems + 1 end
	for _ in pairs(main.uniqueDB.list) do nUniques = nUniques + 1 end
	for _ in pairs(data.itemBases) do nBases = nBases + 1 end
	return {
		pobVersion = launch.versionNumber,
		pobBranch = launch.versionBranch,
		latestTreeVersion = latestTreeVersion,
		treeVersions = treeVersionList,
		liveTargetVersion = liveTargetVersion,
		luaVersion = jit and jit.version or _VERSION,
		buildLoaded = main.mode == "BUILD" and build.spec ~= nil,
		classes = classes,
		counts = { gems = nGems, uniques = nUniques, itemBases = nBases },
		dataPatch = POB_MCP_PATCH and jsonSafe(POB_MCP_PATCH) or "disabled (POB_MCP_NO_PATCH=1)",
	}
end

local evalRunning = false -- set by the dispatcher
function API.eval_lua(args)
	local code = args.code or ""
	local chunk, err = loadstring("return " .. code, "=eval")
	if not chunk then
		chunk, err = loadstring(code, "=eval")
	end
	if not chunk then
		fail("syntax error: %s", tostring(err))
	end
	local res = { chunk() }
	build.buildFlag = true -- the code may have changed the build: the next rotation_dps recalculates it
	if args.recalc then
		recalc("eval_lua")
	end
	if #res <= 1 then
		return { value = jsonSafe(res[1]) }
	end
	return { value = jsonSafe(res) }
end

-- ====================================================================== character
local function findClass(name, tree)
	tree = tree or build.spec.tree
	local want = lower(name)
	for className, classId in pairs(tree.classNameMap) do
		if lower(className) == want then
			return classId, className
		end
	end
	local names = { }
	for className in pairs(tree.classNameMap) do
		t_insert(names, className)
	end
	table.sort(names)
	fail("unknown class '%s'; available: %s", tostring(name), t_concat(names, ", "))
end

local function findAscendancy(name, class)
	local want = lower(name)
	if want == "" or want == "none" then
		return 0, "None"
	end
	class = class or build.spec.curClass
	for ascId, asc in pairs(class.classes or { }) do
		if lower(asc.name) == want or lower(asc.id) == want then
			return ascId, asc.name
		end
	end
	local names = { }
	for ascId, asc in pairs(class.classes or { }) do
		if ascId ~= 0 then
			t_insert(names, asc.name)
		end
	end
	table.sort(names)
	fail("ascendancy '%s' is not available for class %s; available: %s", tostring(name), class.name, t_concat(names, ", "))
end

local function characterInfo()
	local spec = build.spec
	return {
		class = spec.curClassName,
		ascendancy = spec.curAscendClassName,
		level = build.characterLevel,
		levelAutoMode = build.characterLevelAutoMode,
		treeVersion = spec.treeVersion,
	}
end

local function levelArg(value)
	local level = tonumber(value)
	if not level or level < 1 or level > 100 or level ~= m_floor(level) then
		fail("level must be an integer 1..100")
	end
	return level
end

local function applyCharacter(args)
	local spec = build.spec
	local notes = { }
	if args.class ~= nil then
		local classId, className = findClass(args.class)
		if classId ~= spec.curClassId then
			local used = spec:CountAllocNodes()
			if used > 0 and not spec:IsClassConnected(classId) then
				spec:ResetNodes()
				t_insert(notes, string.format("passive tree was reset (%d nodes) because it is not connected to the %s start", used, className))
			end
			spec:SelectClass(classId)
			if spec.curClassId ~= classId then
				fail("PoB did not switch class to %s", className)
			end
		end
	end
	if args.ascendancy ~= nil then
		local ascId, ascName = findAscendancy(args.ascendancy)
		if ascId ~= spec.curAscendClassId then
			spec:SelectAscendClass(ascId)
			if spec.curAscendClassId ~= ascId then
				fail("PoB did not switch ascendancy to %s", ascName)
			end
		end
	end
	if args.level ~= nil then
		local level = levelArg(args.level)
		build.characterLevel = level
		build.characterLevelAutoMode = false
		if build.controls.characterLevel then
			build.controls.characterLevel:SetText(tostring(level))
		end
		if build.controls.levelScalingButton then
			build.controls.levelScalingButton.label = "Manual"
		end
		build.configTab:BuildModList()
	end
	spec:AddUndoState()
	return notes
end

function API.new_build(args)
	-- check the arguments before the current build is discarded
	local tree = main.tree[latestTreeVersion]
	if args.class ~= nil then
		local classId = findClass(args.class, tree)
		if args.ascendancy ~= nil then
			findAscendancy(args.ascendancy, tree.classes[classId])
		end
	end
	levelArg(args.level or 1)
	if GlobalCache and GlobalCache.cachedData then
		wipeGlobalCache()
	end
	main:SetMode("BUILD", false, args.name or "pob_mcp build")
	runCallback("OnFrame")
	checkPrompt("new_build")
	dropPopups()
	ensureBuild()
	local notes = applyCharacter({ class = args.class, ascendancy = args.ascendancy, level = args.level or 1 })
	recalc("new_build")
	local res = characterInfo()
	res.notes = arr(notes)
	res.summary = summary()
	return res
end

function API.set_character(args)
	ensureBuild()
	local notes = applyCharacter(args)
	recalc("set_character")
	local res = characterInfo()
	res.notes = arr(notes)
	res.summary = summary()
	return res
end

function API.load_build_xml(args)
	local xml = args.xml
	if type(xml) ~= "string" or not xml:find("<PathOfBuilding2", 1, true) then
		fail("not a PoB-PoE2 build: root element <PathOfBuilding2> not found")
	end
	-- keep a copy of the current build so that a failed load does not destroy it
	local backup
	if main.mode == "BUILD" and build.spec and build.calcsTab and build.calcsTab.mainOutput then
		local okSave, saved = pcall(build.SaveDB, build, "code")
		backup = okSave and type(saved) == "string" and saved or nil
		launch.promptMsg = nil
	end
	if GlobalCache and GlobalCache.cachedData then
		wipeGlobalCache()
	end
	-- convertBuild=true: accept builds saved with another targetVersion instead of opening the conversion popup
	main:SetMode("BUILD", false, args.name or "imported build", xml, true)
	runCallback("OnFrame")
	local popups = dropPopups()
	if launch.promptMsg or main.mode ~= "BUILD" or not build.calcsTab or not build.calcsTab.mainOutput then
		local msg = launch.promptMsg and cleanPrompt(launch.promptMsg) or ("PoB left build mode (mode=" .. tostring(main.mode) .. ")")
		launch.promptMsg = nil
		-- leave the engine in a usable state: previous build if we have it, otherwise an empty one
		main:SetMode("BUILD", false, backup and "restored build" or "pob_mcp build", backup, backup and true or nil)
		runCallback("OnFrame")
		dropPopups()
		local restored = backup ~= nil and not launch.promptMsg and main.mode == "BUILD"
		if not restored and (launch.promptMsg or main.mode ~= "BUILD") then
			launch.promptMsg = nil
			main:SetMode("BUILD", false, "pob_mcp build")
			runCallback("OnFrame")
		end
		launch.promptMsg = nil
		fail("load failed: %s (%s)", msg, restored and "previous build was restored" or "engine now holds an empty build")
	end
	for i, alloc in ipairs(specAllocs(xml)) do
		local spec = build.treeTab.specList[i]
		if spec then
			spec.pobMcpDropped = droppedAtLoad(spec, alloc)
		end
	end
	recalc("load_build")
	local res = characterInfo()
	res.popups = arr(popups)
	res.pointsUsed = build.spec:CountAllocNodes()
	res.socketGroups = #build.skillsTab.socketGroupList
	local nItems = 0
	for _ in pairs(build.itemsTab.items) do nItems = nItems + 1 end
	res.items = nItems
	res.summary = summary()
	res.warnings = warnings()
	-- Since 0.27 PoB takes campaign rewards from quest nodes of the tree; the config options of older releases do nothing
	local oldQuests = { }
	for name in xml:gmatch('<Input[^>]-name="(quest[^"]*)"') do
		t_insert(oldQuests, name)
	end
	local questNodes, questAlloc = 0, 0
	for _, node in pairs(build.spec.nodes) do
		if node.isQuestReward then
			questNodes = questNodes + 1
			questAlloc = questAlloc + (node.alloc and 1 or 0)
		end
	end
	if questNodes > 0 and (#oldQuests > 0 or questAlloc == 0) then
		t_insert(res.warnings, string.format("Campaign rewards: %s; PoB takes them from the quest nodes of the passive tree, which cost no points: "
			.. "allocate them with alloc_nodes (search_nodes type='quest')", #oldQuests > 0
			and string.format("the configuration holds %d choice(s) of an older PoB that have no effect now", #oldQuests)
			or "no quest node is allocated"))
	end
	-- the same test as PoB's "convert tree" banner (TreeTab)
	for i, spec in ipairs(build.treeTab.specList) do
		if not spec.treeVersion:match("^" .. latestTreeVersion) then
			t_insert(res.warnings, string.format("tree spec %d%s uses passive tree %s, older than the engine's %s: PoB calculates the old tree "
				.. "with current items and gems (convert it in PoB or rebuild the tree)", i, spec.title and (" '" .. spec.title .. "'") or "",
				spec.treeVersion, latestTreeVersion))
		end
		if spec ~= build.spec then
			for _, line in ipairs(treeWarnings(spec)) do
				t_insert(res.warnings, string.format("tree spec %d%s: %s", i, spec.title and (" '" .. spec.title .. "'") or "", line))
			end
		end
	end
	return res
end

function API.save_build_xml()
	ensureBuild()
	recalc("save_build")
	local xml = build:SaveDB("code")
	checkPrompt("save_build")
	if type(xml) ~= "string" or #xml == 0 then
		fail("PoB returned no XML")
	end
	local res = characterInfo()
	res.xml = xml
	res.warnings = warnings()
	return res
end

-- ====================================================================== passive tree
local NODE_TYPES = {
	keystone = function(n) return n.type == "Keystone" end,
	notable = function(n) return n.type == "Notable" and not n.ascendancyName end,
	normal = function(n) return n.type == "Normal" and not n.ascendancyName and not n.isQuestReward end,
	small = function(n) return n.type == "Normal" and not n.ascendancyName and not n.isQuestReward end,
	quest = function(n) return n.isQuestReward end,
	attribute = function(n) return n.isAttribute end,
	ascendancy = function(n) return n.ascendancyName ~= nil and n.type ~= "AscendClassStart" end,
	socket = function(n) return n.type == "Socket" end,
	jewel = function(n) return n.type == "Socket" end,
	["jewel socket"] = function(n) return n.type == "Socket" end,
	any = function(n) return true end,
}

local function nodeTypeLabel(node)
	if node.ascendancyName then
		return node.type == "Notable" and "AscendancyNotable" or (node.type == "Normal" and "AscendancySmall" or node.type)
	elseif node.isAttribute then
		return "Attribute"
	end
	return node.type
end

local function nodeStats(node)
	local sd = { }
	for _, line in ipairs(node.sd or { }) do
		t_insert(sd, strip(line))
	end
	return arr(sd)
end

local function trim(s)
	return (tostring(s):gsub("^%s+", ""):gsub("%s+$", ""))
end

local function nodeBrief(node, withStats)
	local out = { id = node.id, name = trim(node.dn), type = nodeTypeLabel(node) }
	if node.ascendancyName then
		out.ascendancy = node.ascendancyName
	end
	if withStats then
		out.stats = nodeStats(node)
	end
	return out
end

local function isSelectableNode(node)
	return node.dn and node.type ~= "OnlyImage" and node.type ~= "ClassStart" and node.type ~= "AscendClassStart"
		and node.type ~= "Mastery" and not node.isProxy
end

local function nodeUsable(node)
	-- other ascendancies' nodes can never be allocated by the current character
	return not node.ascendancyName or node.ascendancyName == build.spec.curAscendClassBaseName
		or node.ascendancyName == build.spec.curAscendClassName
end

function API.search_nodes(args)
	ensureBuild()
	local spec = build.spec
	local words = splitWords(args.query or "")
	local typeName = lower(args.type or "any")
	local typeFn = NODE_TYPES[typeName]
	if not typeFn then
		fail("unknown node type '%s'; use keystone, notable, normal, attribute, ascendancy, socket, quest or any", tostring(args.type))
	end
	local limit = tonumber(args.limit) or 30
	local maxDist = tonumber(args.max_distance)
	local results = { }
	for id, node in pairs(spec.nodes) do
		if isSelectableNode(node) and typeFn(node) and (args.all_ascendancies or nodeUsable(node)) then
			local hay = lower(node.dn) .. "\n" .. lower(t_concat(node.sd or { }, "\n")) .. "\n" .. tostring(id)
			if node.ascendancyName then
				hay = hay .. "\n" .. lower(node.ascendancyName)
			end
			local variantNode = spec.tree.nodes[id]
			if variantNode and variantNode.isMultipleChoiceVariant then
				hay = hay .. "\n" .. lower(variantNode.dn)
				for _, opt in ipairs(variantNode.options or { }) do
					hay = hay .. "\n" .. lower(opt.dn) .. "\n" .. lower(t_concat(opt.sd or { }, "\n"))
				end
			end
			local dist = node.alloc and 0 or node.pathDist
			if matchWords(hay, words) and (not args.unallocated_only or not node.alloc)
				and (not maxDist or (dist and dist <= maxDist)) then
				local r = nodeBrief(node, true)
				r.allocated = node.alloc and true or false
				if not node.alloc then
					r.pathDist = node.path and node.pathDist or nil
					r.reachable = node.path ~= nil
				end
				local treeNode = spec.tree.nodes[id]
				if node.isAttribute and node.options then
					local opts = { }
					for _, opt in ipairs(node.options) do
						t_insert(opts, opt.dn)
					end
					r.attributeOptions = opts
				elseif treeNode and treeNode.isMultipleChoiceVariant and treeNode.options then
					local opts = { }
					for _, opt in ipairs(treeNode.options) do
						local sd = { }
						for _, line in ipairs(opt.sd or { }) do
							t_insert(sd, strip(line))
						end
						t_insert(opts, { name = opt.dn, stats = arr(sd) })
					end
					r.variantOptions = opts
					r.baseName = treeNode.dn
				end
				t_insert(results, r)
			end
		end
	end
	table.sort(results, function(a, b)
		local da = a.allocated and 0 or (a.pathDist or 9999)
		local db = b.allocated and 0 or (b.pathDist or 9999)
		if da ~= db then
			return da < db
		end
		if a.name ~= b.name then
			return a.name < b.name
		end
		return a.id < b.id
	end)
	local total = #results
	for i = total, limit + 1, -1 do
		results[i] = nil
	end
	return { total = total, returned = #results, nodes = arr(results) }
end

-- resolve a user supplied node reference (numeric id or name) to a spec node
local function resolveNode(ref, forAlloc)
	local spec = build.spec
	local id = tonumber(ref)
	if id then
		local node = spec.nodes[id]
		if not node then
			return nil, string.format("node id %s does not exist in tree %s", tostring(ref), spec.treeVersion)
		end
		return node
	end
	local want = lower(trim(ref))
	local matches = { }
	local variantOf = { }
	for id, node in pairs(spec.nodes) do
		if isSelectableNode(node) and nodeUsable(node) then
			local treeNode = spec.tree.nodes[id]
			if lower(trim(node.dn)) == want or (treeNode and treeNode.dn and lower(trim(treeNode.dn)) == want) then
				t_insert(matches, node)
			elseif treeNode and treeNode.isMultipleChoiceVariant then
				-- "choose one of N" nodes: the option name selects node + variant
				for _, opt in ipairs(treeNode.options or { }) do
					if lower(trim(opt.dn)) == want then
						t_insert(matches, node)
						variantOf[node] = opt
					end
				end
			end
		end
	end
	if #matches == 0 then
		return nil, string.format("no passive node named '%s' (use search_nodes)", tostring(ref))
	end
	if #matches == 1 then
		return matches[1], nil, nil, variantOf[matches[1]]
	end
	-- several nodes share the name (small passives): pick the closest suitable one
	local best
	for _, node in ipairs(matches) do
		if forAlloc then
			if not node.alloc and node.path and (not best or node.pathDist < best.pathDist) then
				best = node
			end
		else
			if node.alloc and (not best or #node.depends < #best.depends) then
				best = node
			end
		end
	end
	if not best then
		return nil, string.format("%d nodes are named '%s' but none can be %s; use ids", #matches, tostring(ref), forAlloc and "allocated" or "deallocated")
	end
	return best, nil, #matches, variantOf[best]
end

local function findVariant(node, name)
	local treeNode = build.spec.tree.nodes[node.id]
	if not (treeNode and treeNode.isMultipleChoiceVariant) then
		return nil
	end
	local want = lower(trim(name))
	local names = { }
	for _, opt in ipairs(treeNode.options or { }) do
		if lower(trim(opt.dn)) == want then
			return opt
		end
		t_insert(names, opt.dn)
	end
	-- options with the same name (Goddess of Justice) are told apart by a line of their stats
	local found = { }
	for _, opt in ipairs(treeNode.options or { }) do
		for _, line in ipairs(opt.sd or { }) do
			if lower(trim(strip(line))) == want then
				t_insert(found, opt)
				break
			end
		end
	end
	if #found == 1 then
		return found[1]
	elseif #found > 1 then
		return nil, string.format("node '%s': %d options have the line '%s'; name the option", tostring(treeNode.dn), #found, tostring(name))
	end
	return nil, string.format("node '%s' has no variant '%s'; options: %s", tostring(treeNode.dn), tostring(name), t_concat(names, ", "))
end

local function attributeIndex(node, attrName)
	local want = lower(attrName)
	local short = { str = "strength", dex = "dexterity", int = "intelligence" }
	want = short[want] or want
	local treeNode = build.spec.tree.nodes[node.id]
	for index, opt in ipairs(treeNode and treeNode.options or { }) do
		if lower(opt.dn) == want then
			return index
		end
	end
end

local function allocSnapshot()
	local snap = { }
	for id in pairs(build.spec.allocNodes) do
		snap[id] = true
	end
	return snap
end

local function pointsInfo()
	local spec = build.spec
	local used, ascUsed, secAscUsed, sockets, ws1, ws2, ws3 = spec:CountAllocNodes()
	local o = build.calcsTab.mainOutput
	local extra = o and o.ExtraPoints or 0
	local questPointsTotal = build.acts and build.acts[build.maxActs] and build.acts[build.maxActs].questPoints or 0
	-- quest points of the acts that PoB's act table puts at or below this level (as EstimatePlayerProgress uses it)
	local questPoints = 0
	for _, act in ipairs(build.acts or { }) do
		if act.level <= build.characterLevel then
			questPoints = m_max(questPoints, act.questPoints)
		end
	end
	local wsMostUsed = m_max(ws1, ws2, ws3)
	-- same accounting as Build.lua EstimatePlayerProgress: a weapon set point is paid once per "slot"
	local weaponSetCount = m_max(build.itemsTab:GetWeaponSetCount(), ws3 > 0 and 3 or 2)
	local shared = -wsMostUsed
	local wsUsed = { ws1, ws2, ws3 }
	for set = 1, weaponSetCount do
		shared = shared + wsUsed[set]
	end
	local normalUsed = used - shared
	local availableAtLevel = (build.characterLevel - 1) + questPoints + extra
	return {
		used = normalUsed,
		availableAtLevel = availableAtLevel,
		remaining = availableAtLevel - normalUsed,
		maxAtLevel100 = 99 + questPointsTotal + extra,
		questPoints = questPoints,
		questPointsTotal = questPointsTotal,
		extraPoints = extra,
		ascendancyUsed = ascUsed,
		ascendancyMax = 8,
		weaponSet1Used = ws1,
		weaponSet2Used = ws2,
		weaponSet3Used = ws3,
		-- weapon set points come from the same quests; PoB's own warning counts all of them at every level
		weaponSetMax = questPoints + (o and o.PassivePointsToWeaponSetPoints or 0),
		jewelSockets = sockets,
		level = build.characterLevel,
	}
end

function API.alloc_nodes(args)
	ensureBuild()
	local spec = build.spec
	local refs = args.nodes
	if type(refs) ~= "table" or #refs == 0 then
		fail("nodes must be a non-empty list of node ids or names")
	end
	local weaponSet = tonumber(args.weapon_set) or 0
	if weaponSet < 0 or weaponSet > 3 then
		fail("weapon_set must be 0 (normal), 1, 2 or 3")
	end
	local prevAttrIndex, prevAllocMode = spec.attributeIndex, spec.allocMode
	spec.allocMode = weaponSet
	local before = allocSnapshot()
	local usedBefore = pointsInfo().used
	local results, errors = { }, { }
	for _, ref in ipairs(refs) do
		local node, err, ambiguous, variantOpt = resolveNode(ref, true)
		local entry = { request = ref }
		if not node then
			entry.ok = false
			entry.error = err
		else
			entry.id = node.id
			entry.name = trim(node.dn)
			entry.type = nodeTypeLabel(node)
			if ambiguous then
				entry.note = string.format("%d nodes share this name; picked the closest unallocated one", ambiguous)
			end
			if args.variant and not variantOpt then
				local opt, verr = findVariant(node, args.variant)
				if verr then
					entry.ok = false
					entry.error = verr
				end
				variantOpt = opt
			end
			local attrIdx
			if args.attribute then
				-- applies to every attribute node on the path
				local probe = node.isAttribute and node or nil
				if not probe and node.path then
					for _, pathNode in ipairs(node.path) do
						if pathNode.isAttribute then
							probe = pathNode
							break
						end
					end
				end
				if probe then
					attrIdx = attributeIndex(probe, args.attribute)
					if not attrIdx then
						entry.ok = false
						entry.error = string.format("unknown attribute '%s' (use Strength, Dexterity or Intelligence)", tostring(args.attribute))
					end
				end
			end
			if entry.ok == nil then
				if node.alloc then
					local mode = node.allocMode or 0
					if mode ~= weaponSet then
						entry.ok = false
						entry.error = string.format("already allocated as %s; PoB keeps one allocation per node: dealloc_nodes it first",
							mode == 0 and "a normal passive" or ("a weapon set " .. mode .. " passive"))
					elseif variantOpt then
						local okSwitch = spec:SwitchVariantNode(node.id, variantOpt.effectId)
						spec:BuildAllDependsAndPaths()
						entry.ok = okSwitch and true or false
						if okSwitch then
							entry.note = "already allocated; variant switched to " .. tostring(variantOpt.dn)
							entry.variant = variantOpt.dn
						else
							entry.error = "PoB refused to switch the node variant"
						end
					elseif node.isAttribute and attrIdx then
						spec:SwitchAttributeNode(node.id, attrIdx)
						spec:BuildAllDependsAndPaths()
						entry.ok = true
						entry.note = "already allocated; attribute switched to " .. tostring(spec.nodes[node.id].dn)
					else
						entry.ok = true
						entry.note = "already allocated"
					end
				elseif not nodeUsable(node) then
					entry.ok = false
					entry.error = string.format("node belongs to ascendancy %s, current ascendancy is %s", tostring(node.ascendancyName), tostring(spec.curAscendClassName))
				elseif not node.path then
					entry.ok = false
					entry.error = "PoB has no path to this node from the allocated tree"
				else
					local pre = allocSnapshot()
					if attrIdx then
						spec.attributeIndex = attrIdx
					end
					local okCall, callErr = pcall(spec.AllocNode, spec, node)
					local now = spec.nodes[node.id]
					if not okCall then
						entry.ok = false
						entry.error = "PoB AllocNode raised: " .. tostring(callErr)
						spec:BuildAllDependsAndPaths()
					elseif not (now and now.alloc) then
						entry.ok = false
						entry.error = "PoB silently refused to allocate this node (no valid path for the current allocation mode)"
						if node.isFreeAllocate and node.ascendancyName and node.dn:match("^Weapon Mastery") and weaponSet == 0 then
							entry.error = entry.error .. "; a Weapon Mastery is chosen per weapon set: pass weapon_set"
						end
					else
						entry.ok = true
						if variantOpt then
							if spec:SwitchVariantNode(node.id, variantOpt.effectId) then
								spec:BuildAllDependsAndPaths()
								entry.variant = variantOpt.dn
							else
								entry.ok = false
								entry.error = "node was allocated but PoB refused to switch its variant to " .. tostring(variantOpt.dn)
							end
						elseif spec.tree.nodes[node.id] and spec.tree.nodes[node.id].isMultipleChoiceVariant then
							entry.variant = trim(spec.nodes[node.id].dn)
							entry.note = "choice node: PoB picked its first option; pass the option name (or variant=...) to choose another"
						end
						local added = { }
						for id, n in pairs(spec.allocNodes) do
							if not pre[id] then
								t_insert(added, { id = id, name = trim(n.dn), type = nodeTypeLabel(n), dist = n.pathDist })
							end
						end
						table.sort(added, function(a, b) return a.id < b.id end)
						local spent = 0
						for _, a in ipairs(added) do
							a.dist = nil
							spent = spent + (spec.nodes[a.id].isFreeAllocate and 0 or 1)
						end
						entry.pointsSpent = spent
						entry.path = added
					end
				end
			end
		end
		if entry.ok == false then
			t_insert(errors, string.format("%s: %s", tostring(ref), entry.error))
		end
		t_insert(results, entry)
	end
	spec.attributeIndex = prevAttrIndex
	spec.allocMode = prevAllocMode
	spec:AddUndoState()
	build.itemsTab:UpdateSockets()
	recalc("alloc_nodes")
	local newCount = 0
	for id in pairs(spec.allocNodes) do
		if not before[id] then
			newCount = newCount + 1
		end
	end
	local points = pointsInfo()
	return {
		ok = #errors == 0,
		errors = arr(errors),
		results = results,
		nodesAdded = newCount,
		pointsUsedBefore = usedBefore,
		points = points,
		summary = summary(),
		warnings = warnings(),
	}
end

function API.dealloc_nodes(args)
	ensureBuild()
	local spec = build.spec
	local before = allocSnapshot()
	local usedBefore = pointsInfo().used
	local results, errors = { }, { }
	if args.all then
		spec:ResetNodes()
		spec:BuildAllDependsAndPaths()
		t_insert(results, { request = "all", ok = true })
	else
		local refs = args.nodes
		if type(refs) ~= "table" or #refs == 0 then
			fail("nodes must be a non-empty list of node ids or names (or pass all=true)")
		end
		for _, ref in ipairs(refs) do
			local node, err = resolveNode(ref, false)
			local entry = { request = ref }
			if not node then
				entry.ok = false
				entry.error = err
			elseif not node.alloc then
				entry.ok = false
				entry.id = node.id
				entry.name = node.dn
				entry.error = "node is not allocated"
			else
				entry.id = node.id
				entry.name = node.dn
				local pre = allocSnapshot()
				spec:DeallocNode(node)
				local removed = { }
				for id in pairs(pre) do
					if not spec.allocNodes[id] then
						t_insert(removed, { id = id, name = spec.nodes[id] and spec.nodes[id].dn })
					end
				end
				table.sort(removed, function(a, b) return a.id < b.id end)
				if spec.nodes[node.id].alloc then
					entry.ok = false
					entry.error = "PoB did not deallocate the node"
				else
					entry.ok = true
					entry.removed = removed
				end
			end
			if entry.ok == false then
				t_insert(errors, string.format("%s: %s", tostring(ref), entry.error))
			end
			t_insert(results, entry)
		end
	end
	spec:AddUndoState()
	build.itemsTab:UpdateSockets()
	recalc("dealloc_nodes")
	local removedCount = 0
	for id in pairs(before) do
		if not spec.allocNodes[id] then
			removedCount = removedCount + 1
		end
	end
	return {
		ok = #errors == 0,
		errors = arr(errors),
		results = results,
		nodesRemoved = removedCount,
		pointsUsedBefore = usedBefore,
		points = pointsInfo(),
		summary = summary(),
		warnings = warnings(),
	}
end

function API.get_tree(args)
	ensureBuild()
	local spec = build.spec
	local keystones, notables, ascNodes, sockets, ids = { }, { }, { }, { }, { }
	local smallCount = 0
	local attrs = { }
	local withStats = args.stats ~= false
	for id, node in pairs(spec.allocNodes) do
		if node.type ~= "ClassStart" and node.type ~= "AscendClassStart" then
			t_insert(ids, id)
			if node.ascendancyName then
				t_insert(ascNodes, nodeBrief(node, withStats))
			elseif node.type == "Keystone" then
				t_insert(keystones, nodeBrief(node, withStats))
			elseif node.type == "Notable" then
				t_insert(notables, nodeBrief(node, withStats))
			elseif node.type == "Socket" then
				local _, jewel = build.itemsTab:GetSocketAndJewelForNodeID(id)
				t_insert(sockets, { id = id, slot = "Jewel " .. id, jewel = jewel and jewel.name or nil })
			else
				smallCount = smallCount + 1
				if node.isAttribute then
					attrs[node.dn] = (attrs[node.dn] or 0) + 1
				end
			end
		end
	end
	local byName = function(a, b)
		if a.name ~= b.name then return a.name < b.name end
		return a.id < b.id
	end
	table.sort(keystones, byName)
	table.sort(notables, byName)
	table.sort(ascNodes, byName)
	table.sort(sockets, function(a, b) return a.id < b.id end)
	table.sort(ids)
	local res = characterInfo()
	res.points = pointsInfo()
	res.pobPointDisplay = build.controls.pointDisplay and strip(build.controls.pointDisplay.str or "") or nil
	res.pobRequiredLevel = build.controls.pointDisplay and strip(build.controls.pointDisplay.req or "") or nil
	res.keystones = arr(keystones)
	res.notables = arr(notables)
	res.ascendancyNodes = arr(ascNodes)
	res.jewelSockets = arr(sockets)
	res.smallNodes = smallCount
	res.attributeNodes = obj(attrs)
	if args.ids then
		res.allocatedIds = arr(ids)
	end
	res.warnings = warnings()
	return res
end

-- ====================================================================== gems / skills
local skillTypeNames
local function skillTypeName(id)
	if not skillTypeNames then
		skillTypeNames = { }
		for name, value in pairs(SkillType) do
			skillTypeNames[value] = name
		end
	end
	return skillTypeNames[id] or tostring(id)
end

local function skillTypeList(types)
	local out = { }
	for id, on in pairs(types or { }) do
		if on then
			t_insert(out, skillTypeName(id))
		end
	end
	table.sort(out)
	return arr(out)
end

-- postfix type expression (as used by supports) -> readable string
local function typeExpression(expr)
	local stack = { }
	for _, t in ipairs(expr or { }) do
		if t == SkillType.OR then
			local b, a = table.remove(stack), table.remove(stack)
			t_insert(stack, "(" .. tostring(a) .. " OR " .. tostring(b) .. ")")
		elseif t == SkillType.AND then
			local b, a = table.remove(stack), table.remove(stack)
			t_insert(stack, "(" .. tostring(a) .. " AND " .. tostring(b) .. ")")
		elseif t == SkillType.NOT then
			local a = table.remove(stack)
			t_insert(stack, "NOT " .. tostring(a))
		else
			t_insert(stack, skillTypeName(t))
		end
	end
	return t_concat(stack, " OR ")
end

local function weaponTypeList(grantedEffect)
	local out = { }
	for name, on in pairs(grantedEffect.weaponTypes or { }) do
		if on then
			t_insert(out, name)
		end
	end
	table.sort(out)
	return out
end

local function findGemExact(name)
	local want = lower(name)
	local found
	for gemId, gemData in pairs(data.gems) do
		if lower(gemData.name) == want or lower(gemId) == want or lower(gemData.grantedEffectId) == want then
			if found and found ~= gemData then
				return nil, string.format("ambiguous gem name '%s'", tostring(name))
			end
			found = gemData
		end
	end
	return found
end

local function resolveGem(name)
	if type(name) ~= "string" or not name:match("%S") then
		return nil, "empty gem name"
	end
	local gemData, err = findGemExact(name)
	if gemData then
		return gemData
	end
	if err then
		return nil, err
	end
	-- "X Support" is how PoE1 names supports; PoB-PoE2 names them without the suffix
	local trimmed = name:gsub("%s+[Ss]upport$", "")
	if trimmed ~= name then
		gemData = findGemExact(trimmed)
		if gemData then
			return gemData
		end
	end
	local okFind, errMsg, found = pcall(build.skillsTab.FindSkillGem, build.skillsTab, name)
	if okFind and found then
		return found, nil, string.format("'%s' matched '%s' by PoB abbreviation rules", name, found.name)
	end
	return nil, (okFind and errMsg) or ("Unrecognised gem name '" .. name .. "'")
end

local function gemInstance(gemData, level, options)
	return {
		nameSpec = gemData.name,
		gemId = gemData.id,
		skillId = gemData.grantedEffectId,
		level = level,
		quality = tonumber(options.quality) or 0,
		enabled = options.enabled ~= false,
		count = tonumber(options.count) or 1,
		corrupted = false,
		corruptLevel = 0,
		enableGlobal1 = true,
		enableGlobal2 = true,
		statSet = { },
		statSetCalcs = { },
	}
end

local function supportCanSupport(supportEffect, activeEffect)
	if activeEffect.cannotBeSupported then
		return false
	end
	local types = activeEffect.skillTypes or { }
	if supportEffect.excludeSkillTypes and supportEffect.excludeSkillTypes[1]
		and calcLib.doesTypeExpressionMatch(supportEffect.excludeSkillTypes, types) then
		return false
	end
	return not (supportEffect.requireSkillTypes and supportEffect.requireSkillTypes[1])
		or calcLib.doesTypeExpressionMatch(supportEffect.requireSkillTypes, types)
end

local function gemBrief(gemData, detail)
	local ge = gemData.grantedEffect
	local out = {
		name = gemData.name,
		gemId = gemData.id,
		skillId = gemData.grantedEffectId,
		type = ge.support and "support" or "active",
		gemType = gemData.gemType,
		tags = gemData.tagString,
		tier = gemData.Tier,
		maxLevel = gemData.naturalMaxLevel,
	}
	if (gemData.reqStr or 0) + (gemData.reqDex or 0) + (gemData.reqInt or 0) > 0 then
		out.attrWeights = { str = gemData.reqStr, dex = gemData.reqDex, int = gemData.reqInt }
	end
	if gemData.weaponRequirements and gemData.weaponRequirements ~= "" then
		out.weaponRequirements = gemData.weaponRequirements
	end
	if ge.support then
		if gemData.gemFamily then
			out.family = gemData.gemFamily
		end
		if ge.isLineage then
			out.lineage = true
		end
	end
	if detail then
		out.description = ge.description
		if ge.support then
			out.requireSkillTypes = typeExpression(ge.requireSkillTypes)
			out.excludeSkillTypes = typeExpression(ge.excludeSkillTypes)
			out.addSkillTypes = skillTypeList((function()
				local s = { }
				for _, t in ipairs(ge.addSkillTypes or { }) do s[t] = true end
				return s
			end)())
		else
			out.skillTypes = skillTypeList(ge.skillTypes)
			out.weaponTypes = arr(weaponTypeList(ge))
			out.castTime = ge.castTime
			local lvl = ge.levels and ge.levels[gemData.naturalMaxLevel or 20]
			if lvl then
				out.levelRequirementAtMax = lvl.levelRequirement
			end
			if ge.statSets and ge.statSets[1] then
				out.statSets = { }
				for index, set in ipairs(ge.statSets) do
					local constant = { }
					for _, stat in ipairs(set.constantStats or { }) do
						constant[stat[1]] = stat[2]
					end
					t_insert(out.statSets, { index = index, label = set.label, constantStats = obj(constant) })
				end
			end
		end
	end
	return out
end

function API.search_gems(args)
	local words = splitWords(args.query or "")
	local kind = lower(args.type or "any")
	if kind ~= "any" and kind ~= "active" and kind ~= "support" then
		fail("type must be active, support or any")
	end
	local limit = tonumber(args.limit) or 30
	local compatGem
	if args.compatible_with then
		local gd, err = resolveGem(args.compatible_with)
		if not gd then
			fail("compatible_with: %s", err)
		end
		if gd.grantedEffect.support then
			fail("compatible_with must be an active skill gem, '%s' is a support", gd.name)
		end
		compatGem = gd
		if kind == "any" then
			kind = "support"
		end
	end
	local weapon = args.weapon and lower(args.weapon)
	local results = { }
	for gemId, gemData in pairs(data.gems) do
		local ge = gemData.grantedEffect
		local isSupport = ge.support and true or false
		if (kind == "any" or (kind == "support") == isSupport) and not ge.hidden then
			local hay = lower(gemData.name) .. "\n" .. lower(gemData.tagString) .. "\n" .. lower(gemData.gemType) .. "\n"
				.. lower(gemData.weaponRequirements) .. "\n" .. lower(gemData.grantedEffectId)
			if args.in_description then
				hay = hay .. "\n" .. lower(ge.description)
			end
			local okGem = matchWords(hay, words)
			if okGem and weapon then
				okGem = lower(gemData.weaponRequirements):find(weapon, 1, true) ~= nil
				if not okGem then
					for wt in pairs(ge.weaponTypes or { }) do
						if lower(wt):find(weapon, 1, true) then
							okGem = true
						end
					end
				end
			end
			if okGem and compatGem then
				okGem = isSupport and supportCanSupport(ge, compatGem.grantedEffect)
			end
			if okGem then
				t_insert(results, gemBrief(gemData, args.detail))
			end
		end
	end
	-- exact name match first, then names starting with the query, then the rest
	local q = lower(trim(args.query or ""))
	local function rank(g)
		local n = lower(g.name)
		if q ~= "" and n == q then return 0 end
		if q ~= "" and n:sub(1, #q) == q then return 1 end
		return 2
	end
	table.sort(results, function(a, b)
		local ra, rb = rank(a), rank(b)
		if ra ~= rb then return ra < rb end
		if a.type ~= b.type then return a.type < b.type end
		if a.name ~= b.name then return a.name < b.name end
		return a.gemId < b.gemId
	end)
	local total = #results
	for i = total, limit + 1, -1 do
		results[i] = nil
	end
	local res = { total = total, returned = #results, gems = arr(results) }
	if compatGem then
		res.compatibleWith = gemBrief(compatGem, true)
		res.note = "compatibility is a static check of the support's require/exclude skill types against the gem's base skill types"
	end
	return res
end

local function isGeneratedGroup(group)
	return group.source ~= nil or group.sourceItem ~= nil or group.sourceNode ~= nil
end

local function describeGroups()
	local st = build.skillsTab
	local out = { }
	for index, group in ipairs(st.socketGroupList) do
		local g = {
			index = index,
			label = group.label ~= "" and group.label or nil,
			enabled = group.enabled and true or false,
			main = index == build.mainSocketGroup,
			includeInFullDPS = group.includeInFullDPS and true or false,
			source = group.source,
			slot = group.slot,
			mainActiveSkill = group.mainActiveSkill,
		}
		local gems = { }
		for _, gi in ipairs(group.gemList) do
			local ge = gi.gemData and gi.gemData.grantedEffect or gi.grantedEffect
			t_insert(gems, {
				name = gi.nameSpec,
				level = gi.level,
				quality = gi.quality,
				enabled = gi.enabled and true or false,
				count = (gi.count or 1) ~= 1 and gi.count or nil,
				type = ge and (ge.support and "support" or "active") or "unknown",
				error = gi.errMsg and strip(gi.errMsg) or ((not ge) and "gem not recognised by PoB" or nil),
			})
		end
		g.gems = arr(gems)
		-- which supports PoB actually applied to each active skill
		local actives = { }
		for _, activeSkill in ipairs(group.displaySkillList or { }) do
			local effects = { }
			for _, eff in ipairs(activeSkill.effectList or { }) do
				if eff.grantedEffect and eff.grantedEffect.support then
					t_insert(effects, eff.grantedEffect.name)
				end
			end
			local ae = activeSkill.activeEffect
			t_insert(actives, {
				skill = ae and ae.grantedEffect and ae.grantedEffect.name,
				appliedSupports = arr(effects),
				disabled = (ae and ae.statSet and ae.statSet.skillFlags and ae.statSet.skillFlags.disable) and (strip(tostring(activeSkill.disableReason or "disabled"))) or nil,
			})
		end
		g.activeSkills = arr(actives)
		t_insert(out, g)
	end
	return arr(out)
end

local function skillWarnings(groups)
	local out = { }
	for _, g in ipairs(groups) do
		if g.enabled and not g.source then
			local applied = { }
			for _, a in ipairs(g.activeSkills) do
				for _, s in ipairs(a.appliedSupports) do
					applied[s] = true
				end
				if a.disabled then
					t_insert(out, string.format("group %d: %s is disabled: %s", g.index, tostring(a.skill), a.disabled))
				end
			end
			local hasActive = false
			for _, gem in ipairs(g.gems) do
				if gem.type == "active" then
					hasActive = true
				end
				if gem.error then
					t_insert(out, string.format("group %d: %s: %s", g.index, tostring(gem.name), gem.error))
				end
			end
			for _, gem in ipairs(g.gems) do
				if gem.type == "support" and gem.enabled and hasActive and not applied[gem.name] then
					t_insert(out, string.format("group %d: support '%s' is not applied to any active skill in the group (incompatible or duplicate)", g.index, gem.name))
				end
			end
		end
	end
	return out
end

function API.get_skills()
	ensureBuild()
	local groups = describeGroups()
	return { mainSocketGroup = build.mainSocketGroup, groups = groups, warnings = arr(skillWarnings(groups)), summary = summary() }
end

local GROUP_KEYS = { skill = true, level = true, quality = true, supports = true, gems = true, label = true, enabled = true, main = true,
	include_in_full_dps = true, main_active_skill = true }
local GEM_KEYS = { name = true, level = true, quality = true, enabled = true, count = true }

-- "a, b, c": the sorted keys of a set, for error messages
local function keyList(set)
	local keys = { }
	for key in pairs(set) do
		t_insert(keys, key)
	end
	table.sort(keys)
	return t_concat(keys, ", ")
end

function API.set_skills(args)
	ensureBuild()
	local st = build.skillsTab
	local specs = args.groups
	if type(specs) ~= "table" then
		fail("groups must be a list of socket groups")
	end
	-- 1. validate everything before touching the build
	local prepared, errors, notes = { }, { }, { }
	local mainRequested
	for gi, gspec in ipairs(specs) do
		for key in pairs(type(gspec) == "table" and gspec or { }) do
			if not GROUP_KEYS[key] then
				t_insert(errors, string.format("group %d: unknown key '%s' (use %s)", gi, tostring(key), keyList(GROUP_KEYS)))
			end
		end
		-- shorthand: {skill, level?, quality?, supports: [...]} == {gems: [skill, supports...]}
		if type(gspec) == "table" and gspec.gems == nil and type(gspec.skill) == "string" then
			local gems = { { name = gspec.skill, level = gspec.level, quality = gspec.quality } }
			for _, s in ipairs(type(gspec.supports) == "table" and gspec.supports or { }) do
				t_insert(gems, s)
			end
			gspec.gems = gems
		end
		if type(gspec) ~= "table" or type(gspec.gems) ~= "table" or #gspec.gems == 0 then
			t_insert(errors, string.format("group %d: needs 'gems' (non-empty list) or 'skill' (+ 'supports')", gi))
		else
			local group = {
				label = gspec.label or "",
				enabled = gspec.enabled ~= false,
				includeInFullDPS = gspec.include_in_full_dps and true or false,
				mainActiveSkill = tonumber(gspec.main_active_skill) or 1,
				mainActiveSkillCalcs = tonumber(gspec.main_active_skill) or 1,
				gemList = { },
			}
			for _, gem in ipairs(gspec.gems) do
				if type(gem) == "string" then
					gem = { name = gem }
				end
				for key in pairs(gem) do
					if not GEM_KEYS[key] then
						t_insert(errors, string.format("group %d: unknown gem key '%s' (use %s)", gi, tostring(key), keyList(GEM_KEYS)))
					end
				end
				local gemData, err, note = resolveGem(gem.name)
				if not gemData then
					t_insert(errors, string.format("group %d: %s", gi, tostring(err)))
				else
					if note then
						t_insert(notes, note)
					end
					local maxLevel = gemData.naturalMaxLevel or 20
					local level = tonumber(gem.level) or maxLevel
					local ge = gemData.grantedEffect
					if not ge.levels[level] then
						local top = 0
						for l in pairs(ge.levels) do
							top = m_max(top, l)
						end
						t_insert(errors, string.format("group %d: %s has no level %s (valid 1..%d)", gi, gemData.name, tostring(level), top))
					else
						t_insert(group.gemList, gemInstance(gemData, level, gem))
					end
				end
			end
			if gspec.main then
				mainRequested = #prepared + 1
			end
			t_insert(prepared, group)
		end
	end
	local mainGroup = tonumber(args.main_group)
	if args.main_group ~= nil and not (mainGroup and mainGroup >= 1 and mainGroup <= #specs and mainGroup == m_floor(mainGroup)) then
		t_insert(errors, string.format("main_group must be the index of one of the given groups, 1..%d", #specs))
	end
	if #errors > 0 then
		fail("set_skills rejected: %s", t_concat(errors, "; "))
	end
	-- 2. apply
	local replace = args.replace ~= false
	if replace then
		for i = #st.socketGroupList, 1, -1 do
			if not isGeneratedGroup(st.socketGroupList[i]) then
				table.remove(st.socketGroupList, i)
			end
		end
	end
	local firstNewIndex = #st.socketGroupList + 1
	for _, group in ipairs(prepared) do
		st:ProcessSocketGroup(group)
		t_insert(st.socketGroupList, group)
	end
	local mainIndex
	if mainGroup then
		mainIndex = firstNewIndex + mainGroup - 1
	elseif mainRequested then
		mainIndex = firstNewIndex + mainRequested - 1
	elseif replace and #prepared > 0 then
		mainIndex = firstNewIndex
	end
	if mainIndex then
		build.mainSocketGroup = mainIndex
	end
	if build.mainSocketGroup > #st.socketGroupList then
		build.mainSocketGroup = m_max(1, #st.socketGroupList)
	end
	if st.socketGroupList[1] then
		st:SetDisplayGroup(st.socketGroupList[build.mainSocketGroup] or st.socketGroupList[1])
	end
	st:AddUndoState()
	recalc("set_skills")
	-- 3. verify
	local groups = describeGroups()
	local warn = skillWarnings(groups)
	for _, w in ipairs(warnings()) do
		t_insert(warn, w)
	end
	return {
		ok = true,
		mainSocketGroup = build.mainSocketGroup,
		groups = groups,
		notes = arr(notes),
		warnings = arr(warn),
		summary = summary(),
	}
end

-- ====================================================================== items
local function itemBrief(item, withRaw)
	local out = {
		id = item.id,
		name = item.name,
		rarity = item.rarity,
		base = item.baseName,
		type = item.type,
	}
	if item.base and item.base.subType then
		out.subType = item.base.subType
	end
	if withRaw then
		out.raw = item:BuildRaw()
	end
	return out
end

local function modLines(item)
	local out = { }
	for _, list in ipairs({ item.enchantModLines or { }, item.runeModLines or { }, item.implicitModLines or { }, item.explicitModLines or { } }) do
		for _, ml in ipairs(list) do
			t_insert(out, ml.line)
		end
	end
	return out
end

local function unparsedMods(item)
	local out = { }
	for _, list in ipairs({ item.enchantModLines or { }, item.runeModLines or { }, item.implicitModLines or { }, item.explicitModLines or { } }) do
		for _, ml in ipairs(list) do
			if ml.extra or not ml.modList or (#ml.modList == 0 and not ml.modTags) then
				if ml.extra or not ml.modList then
					t_insert(out, ml.line)
				end
			end
		end
	end
	return out
end

function API.search_items(args)
	local words = splitWords(args.query or "")
	local kind = lower(args.kind or "any")
	if kind ~= "any" and kind ~= "unique" and kind ~= "base" then
		fail("kind must be unique, base or any")
	end
	local typeFilter = args.item_type and lower(args.item_type)
	local limit = tonumber(args.limit) or 20
	local uniques, bases = { }, { }
	local typeHasUniques = false
	local function matchType(itemType, subType)
		return not typeFilter or lower(itemType):find(typeFilter, 1, true) or lower(subType):find(typeFilter, 1, true)
	end
	if typeFilter then
		local types, known = { }, false
		for _, base in pairs(data.itemBases) do
			types[base.type] = true
			known = known or matchType(base.type, base.subType)
		end
		for _, item in pairs(main.uniqueDB.list) do
			typeHasUniques = typeHasUniques or matchType(item.type, item.base and item.base.subType)
		end
		if not known then
			local names = { }
			for name in pairs(types) do
				t_insert(names, name)
			end
			table.sort(names)
			fail("unknown item_type '%s' (use one of: %s)", args.item_type, t_concat(names, ", "))
		end
	end
	if kind ~= "base" then
		for name, item in pairs(main.uniqueDB.list) do
			local hay = lower(name) .. "\n" .. lower(item.baseName) .. "\n" .. lower(item.type)
			if args.in_mods then
				hay = hay .. "\n" .. lower(t_concat(modLines(item), "\n"))
			end
			if matchWords(hay, words) and matchType(item.type, item.base and item.base.subType) then
				local u = itemBrief(item, false)
				u.id = nil
				u.kind = "unique"
				u.mods = modLines(item)
				u.levelReq = item.requirements and item.requirements.level or nil
				if args.raw then
					u.raw = item:BuildRaw()
				end
				t_insert(uniques, u)
			end
		end
		table.sort(uniques, function(a, b) return a.name < b.name end)
	end
	if kind ~= "unique" then
		for baseId, base in pairs(data.itemBases) do
			local name = base.name or baseId
			local hay = lower(name) .. "\n" .. lower(base.type) .. "\n" .. lower(base.subType)
			if not base.hidden and matchWords(hay, words) and matchType(base.type, base.subType) then
				local b = { kind = "base", name = name, type = base.type, subType = base.subType }
				if base.weapon then
					b.weapon = jsonSafe(base.weapon)
				end
				if base.armour then
					b.armour = jsonSafe(base.armour)
				end
				if base.req then
					b.req = jsonSafe(base.req)
				end
				if base.implicit then
					b.implicit = base.implicit
				end
				if base.socketLimit then
					b.socketLimit = base.socketLimit
				end
				t_insert(bases, b)
			end
		end
		table.sort(bases, function(a, b)
			local la, lb = a.req and a.req.level or 0, b.req and b.req.level or 0
			if a.type ~= b.type then return a.type < b.type end
			if la ~= lb then return la > lb end
			return a.name < b.name
		end)
	end
	local total = #uniques + #bases
	local out = { }
	for _, u in ipairs(uniques) do
		if #out < limit then t_insert(out, u) end
	end
	for _, b in ipairs(bases) do
		if #out < limit then t_insert(out, b) end
	end
	return { total = total, returned = #out, uniques = #uniques, bases = #bases, items = arr(out),
		note = typeFilter and kind ~= "base" and not typeHasUniques and "PoB has no uniques of this type; equip them as item text" or nil }
end

local function slotList()
	local out = { }
	build.itemsTab:UpdateSockets()
	for _, slot in ipairs(build.itemsTab.orderedSlots) do
		local shown = slot:IsShown()
		local isJewelSocket = slot.nodeId ~= nil
		local active = shown
		if isJewelSocket then
			active = build.spec.allocNodes[slot.nodeId] ~= nil
		end
		t_insert(out, { slot = slot, name = slot.slotName, shown = shown, active = active, nodeId = slot.nodeId, weaponSet = slot.weaponSet })
	end
	return out
end

local function findSlot(name)
	local want = lower(name)
	local aliases = {
		["weapon"] = "weapon 1", ["main hand"] = "weapon 1", ["mainhand"] = "weapon 1",
		["off hand"] = "weapon 2", ["offhand"] = "weapon 2", ["shield"] = "weapon 2",
		["body"] = "body armour", ["chest"] = "body armour", ["helm"] = "helmet",
		["ring"] = "ring 1", ["charm"] = "charm 1", ["flask"] = "flask 1",
	}
	want = aliases[want] or want
	for slotName, slot in pairs(build.itemsTab.slots) do
		if lower(slotName) == want then
			return slot
		end
	end
	local names = { }
	for _, s in ipairs(slotList()) do
		if s.active then
			t_insert(names, s.name)
		end
	end
	fail("unknown slot '%s'; currently usable slots: %s", tostring(name), t_concat(names, ", "))
end

-- PoB's DeleteItem also empties the item's slots in the other item sets and its sockets in the other tree specs
local function itemReferenced(id)
	for _, set in pairs(build.itemsTab.itemSets) do
		for _, entry in pairs(set) do
			if type(entry) == "table" and entry.selItemId == id then
				return true
			end
		end
	end
	for _, spec in ipairs(build.treeTab.specList) do
		for _, jewelId in pairs(spec.jewels) do
			if jewelId == id then
				return true
			end
		end
	end
	return false
end

-- flasks and charms count only while active (the checkbox of their slot in PoB)
local function hasActiveFlag(slotName)
	return slotName:match("^Flask") ~= nil or slotName:match("^Charm") ~= nil
end
local function setSlotActive(slot, active)
	slot.active = active
	build.itemsTab.activeItemSet[slot.slotName].active = active
end

-- mods of the equipped rare and magic items that cannot exist
local function itemWarnings()
	local lines = { }
	for _, s in ipairs(slotList()) do
		local item = build.itemsTab.items[s.slot.selItemId or 0]
		for _, problem in ipairs(item and itemProblems(item) or { }) do
			t_insert(lines, s.name .. ": " .. problem)
		end
	end
	return lines
end

function API.list_items(args)
	ensureBuild()
	local itemsTab = build.itemsTab
	local slots = { }
	local equipped = { }
	for _, s in ipairs(slotList()) do
		local selId = s.slot.selItemId or 0
		local item = selId ~= 0 and itemsTab.items[selId] or nil
		if item then
			equipped[selId] = s.name
		end
		if item or (s.active and (args.empty ~= false)) then
			local entry = { slot = s.name }
			if item then
				entry.item = itemBrief(item, args.raw)
				entry.item.mods = modLines(item)
			end
			if s.weaponSet then
				entry.weaponSet = s.weaponSet
			end
			if s.nodeId then
				entry.nodeId = s.nodeId
			end
			if item and not s.active then
				entry.inactive = true
			end
			if item and hasActiveFlag(s.name) then
				entry.active = s.slot.active and true or false
			end
			t_insert(slots, entry)
		end
	end
	local unequipped = { }
	for _, id in ipairs(itemsTab.itemOrderList) do
		local item = itemsTab.items[id]
		if item and not equipped[id] then
			t_insert(unequipped, itemBrief(item, args.raw))
		end
	end
	local lines = warnings()
	for _, line in ipairs(itemWarnings()) do
		t_insert(lines, line)
	end
	return {
		activeItemSet = itemsTab.activeItemSetId,
		useSecondWeaponSet = itemsTab.activeItemSet and itemsTab.activeItemSet.useSecondWeaponSet or false,
		slots = arr(slots),
		unequipped = arr(unequipped),
		warnings = lines,
	}
end

function API.equip_item(args)
	ensureBuild()
	local itemsTab = build.itemsTab
	local slot = findSlot(args.slot or "")
	local slotName = slot.slotName
	if slot.nodeId and not build.spec.allocNodes[slot.nodeId] then
		fail("jewel socket node %d is not allocated; allocate it first", slot.nodeId)
	end
	local active = args.active
	if active ~= nil and (type(active) ~= "boolean" or not hasActiveFlag(slotName)) then
		fail("active must be true or false, and only for a Flask or Charm slot")
	end
	local previous = slot.selItemId ~= 0 and itemsTab.items[slot.selItemId] or nil
	local raw = args.item_text
	if args.unique then
		local want = lower(args.unique)
		local found
		local candidates = { }
		for name, item in pairs(main.uniqueDB.list) do
			if lower(name) == want then
				found = item
				break
			elseif lower(item.title) == want then
				t_insert(candidates, item)
			end
		end
		if not found and #candidates == 1 then
			found = candidates[1]
		elseif not found and #candidates > 1 then
			local names = { }
			for _, c in ipairs(candidates) do
				t_insert(names, c.name)
			end
			fail("unique name '%s' is ambiguous: %s", tostring(args.unique), t_concat(names, " | "))
		end
		if not found then
			fail("unique '%s' not found in PoB's unique database (use search_items)", tostring(args.unique))
		end
		raw = found:BuildRaw()
	end
	if active ~= nil and raw == nil then
		-- switch the equipped flask or charm on or off
		if not previous then
			fail("slot '%s' is empty", slotName)
		end
		setSlotActive(slot, active)
		itemsTab:AddUndoState()
		recalc("equip_item")
		return { ok = true, slot = slotName, item = itemBrief(previous, false), active = active, summary = summary(), warnings = warnings() }
	end
	if raw == nil or (type(raw) == "string" and (lower(raw) == "none" or not raw:match("%S"))) then
		-- unequip (and drop the item from the build unless asked to keep it)
		slot:SetSelItemId(0)
		if previous and args.keep_previous ~= true and not itemReferenced(previous.id) then
			pcall(itemsTab.DeleteItem, itemsTab, previous)
		end
		itemsTab:PopulateSlots()
		itemsTab:AddUndoState()
		recalc("equip_item")
		return { ok = true, slot = slotName, unequipped = previous and previous.name or nil, summary = summary(), warnings = warnings() }
	end
	raw = raw:gsub("\r\n", "\n")
	local okNew, item = pcall(function()
		return new("Item"):Item(raw)
	end)
	if not okNew then
		fail("PoB failed to parse the item text: %s", tostring(item))
	end
	if not item.base then
		fail("PoB did not recognise the item base type. The text must contain a valid base name line (e.g. 'Rarity: RARE' / name / base type). Parsed name='%s', baseName='%s'", tostring(item.name), tostring(item.baseName))
	end
	if not itemsTab:IsItemValidForSlot(item, slotName) then
		fail("item '%s' (type %s%s) cannot be equipped in slot '%s'", tostring(item.name), tostring(item.type),
			item.base.subType and (", " .. item.base.subType) or "", slotName)
	end
	itemsTab:AddItem(item, true)
	if not item.id or not itemsTab.items[item.id] then
		fail("PoB did not add the item to the build")
	end
	slot:SetSelItemId(item.id)
	itemsTab:PopulateSlots()
	itemsTab:AddUndoState()
	if slot.selItemId ~= item.id then
		fail("PoB refused to equip '%s' in '%s' (slot still holds item id %s)", tostring(item.name), slotName, tostring(slot.selItemId))
	end
	if previous and args.keep_previous ~= true and not itemReferenced(previous.id) then
		-- drop the replaced item so the build does not accumulate unused items
		pcall(itemsTab.DeleteItem, itemsTab, previous)
	end
	if active ~= nil then
		setSlotActive(slot, active)
	end
	recalc("equip_item")
	if slot.selItemId ~= item.id then
		fail("item '%s' was removed from '%s' during recalculation (PoB validation rejected it)", tostring(item.name), slotName)
	end
	local res = {
		ok = true,
		slot = slotName,
		item = itemBrief(item, false),
		mods = modLines(item),
		replaced = previous and previous.name or nil,
		summary = summary(),
		warnings = warnings(),
	}
	if hasActiveFlag(slotName) then
		res.active = slot.active and true or false
	end
	for _, problem in ipairs(itemProblems(item)) do
		t_insert(res.warnings, slotName .. ": " .. problem)
	end
	local unparsed = unparsedMods(item)
	if #unparsed > 0 then
		res.unsupportedMods = unparsed
		t_insert(res.warnings, string.format("%d mod line(s) were not understood by PoB and have no effect", #unparsed))
	end
	if item.weaponData and item.weaponData[1] then
		local wd = item.weaponData[1]
		res.weapon = {
			type = wd.type,
			physicalDPS = round(wd.PhysicalDPS, 1),
			elementalDPS = round(wd.ElementalDPS, 1),
			totalDPS = round(wd.TotalDPS, 1),
			attackRate = round(wd.AttackRate, 2),
			critChance = round(wd.CritChance, 2),
		}
	end
	if item.armourData then
		res.armour = { armour = item.armourData.Armour, evasion = item.armourData.Evasion, energyShield = item.armourData.EnergyShield }
	end
	if item.requirements then
		res.requirements = { level = item.requirements.level, str = item.requirements.strMod, dex = item.requirements.dexMod, int = item.requirements.intMod }
	end
	return res
end

-- ====================================================================== config
local configVars
local function loadConfigVars()
	if configVars then
		return configVars
	end
	-- the list ConfigTab really uses (require cache), which also holds the options added by data_patch.lua
	local list = type(package.loaded["Modules.ConfigOptions"]) == "table" and package.loaded["Modules.ConfigOptions"]
		or LoadModule("Modules/ConfigOptions")
	local out, byVar = { }, { }
	local section = "General"
	for _, varData in ipairs(list) do
		if varData.section then
			section = varData.section
		elseif varData.var then
			local entry = { var = varData.var, type = varData.type, label = strip(varData.label or ""), section = section, data = varData }
			if type(varData.tooltip) == "string" then
				entry.tooltip = strip(varData.tooltip)
			end
			for _, cond in ipairs({ "ifSkill", "ifCond", "ifFlag", "ifMult", "ifNode", "ifOption", "ifEnemyCond", "ifEnemyMult", "ifMinionCond", "ifEnemyStat", "ifStat", "ifMod", "ifSkillFlag", "ifSkillData" }) do
				if varData[cond] ~= nil then
					entry.shownIf = entry.shownIf or { }
					entry.shownIf[cond] = jsonSafe(varData[cond])
				end
			end
			if varData.type == "list" and type(varData.list) == "table" then
				entry.options = { }
				for _, opt in ipairs(varData.list) do
					t_insert(entry.options, { value = opt.val, label = strip(tostring(opt.label)) })
				end
			end
			t_insert(out, entry)
			byVar[varData.var] = entry
		end
	end
	configVars = { list = out, byVar = byVar }
	return configVars
end

local function configInput()
	local ct = build.configTab
	return ct.configSets and ct.configSets[ct.activeConfigSetId] and ct.configSets[ct.activeConfigSetId].input or ct.input
end

local function customModsText()
	local ct = build.configTab
	local configSet = ct.configSets and ct.configSets[ct.activeConfigSetId]
	local parts = { }
	for _, block in ipairs(configSet and configSet.customModsList or { }) do
		if block.enabled ~= false and block.text and block.text ~= "" then
			t_insert(parts, block.text)
		end
	end
	return t_concat(parts, "\n")
end

function API.list_config_options(args)
	ensureBuild()
	local vars = loadConfigVars()
	local words = splitWords(args.query or "")
	local limit = tonumber(args.limit) or 40
	local input = configInput()
	local out = { }
	local total = 0
	for _, entry in ipairs(vars.list) do
		local hay = lower(entry.var) .. "\n" .. lower(entry.label) .. "\n" .. lower(entry.section) .. "\n" .. lower(entry.tooltip)
		local current = input[entry.var]
		local changed = current ~= nil and current ~= build.configTab:GetDefaultState(entry.var, type(current))
		if matchWords(hay, words) and (not args.only_set or changed) then
			total = total + 1
			if #out < limit then
				local e = { var = entry.var, type = entry.type, label = entry.label, section = entry.section }
				if entry.options then
					e.options = entry.options
				end
				if entry.shownIf then
					e.shownIf = entry.shownIf
				end
				if args.tooltips and entry.tooltip then
					e.tooltip = entry.tooltip
				end
				if current ~= nil then
					e.value = current
				else
					local ph = build.configTab.configSets[build.configTab.activeConfigSetId].placeholder[entry.var]
					if ph ~= nil then
						e.placeholder = ph
					end
				end
				t_insert(out, e)
			end
		end
	end
	return { total = total, returned = #out, options = arr(out), customMods = customModsText() }
end

local function coerceConfig(entry, value)
	local t = entry.type
	if t == "check" then
		if type(value) == "boolean" then
			return value
		end
		if value == 1 or value == "true" or value == "1" then return true end
		if value == 0 or value == "false" or value == "0" then return false end
		return nil, "expects a boolean"
	elseif t == "count" or t == "integer" or t == "countAllowZero" or t == "float" then
		local n = tonumber(value)
		if not n then
			return nil, "expects a number"
		end
		return n
	elseif t == "list" then
		for _, opt in ipairs(entry.options or { }) do
			if opt.value == value or lower(tostring(opt.value)) == lower(tostring(value)) or lower(opt.label) == lower(tostring(value)) then
				return opt.value
			end
		end
		local vals = { }
		for _, opt in ipairs(entry.options or { }) do
			t_insert(vals, tostring(opt.value) .. " (" .. opt.label .. ")")
		end
		return nil, "expects one of: " .. t_concat(vals, ", ")
	elseif t == "text" then
		return tostring(value)
	end
	return nil, "unsupported option type " .. tostring(t)
end

function API.set_config(args)
	ensureBuild()
	local vars = loadConfigVars()
	local values = args.values or { }
	if type(values) ~= "table" then
		fail("values must be an object {var: value}")
	end
	-- custom modifiers ("Custom Modifiers" box of the Configuration tab): validate every line first
	local customLines, customReport
	if args.custom_mods ~= nil then
		if type(args.custom_mods) ~= "string" then
			fail("custom_mods must be a string with one modifier per line for the 'Default' block ('' empties it)")
		end
		customLines, customReport = { }, { }
		local bad = { }
		for line in args.custom_mods:gsub("\r", ""):gmatch("[^\n]+") do
			local text = line:match("^%s*(.-)%s*$")
			if text ~= "" then
				local mods, extra = modLib.parseMod(text)
				local okLine = mods ~= nil and not extra
				t_insert(customLines, text)
				t_insert(customReport, { line = text, parsed = okLine and true or false, unparsed = extra })
				if not okLine then
					t_insert(bad, text)
				end
			end
		end
		if #bad > 0 then
			fail("set_config rejected: PoB cannot parse custom modifier line(s): %s", t_concat(bad, " | "))
		end
	end
	local resetList = args.reset or { }
	local errors, staged = { }, { }
	for var, value in pairs(values) do
		local entry = vars.byVar[var]
		if not entry then
			-- suggestions
			local sugg = { }
			local w = lower(var)
			for _, e in ipairs(vars.list) do
				if (lower(e.var):find(w, 1, true) or lower(e.label):find(w, 1, true)) and #sugg < 6 then
					t_insert(sugg, e.var)
				end
			end
			t_insert(errors, string.format("unknown config option '%s'%s", tostring(var), #sugg > 0 and (" (did you mean: " .. t_concat(sugg, ", ") .. "?)") or " (use list_config_options)"))
		else
			local coerced, err = coerceConfig(entry, value)
			if coerced == nil then
				t_insert(errors, string.format("%s (%s): %s", var, entry.type, err))
			else
				staged[var] = coerced
			end
		end
	end
	for _, var in ipairs(resetList) do
		if not vars.byVar[var] then
			t_insert(errors, string.format("unknown config option '%s' in reset", tostring(var)))
		end
	end
	if #errors > 0 then
		fail("set_config rejected: %s", t_concat(errors, "; "))
	end
	local input = configInput()
	local before = summary()
	local applied = { }
	for var, value in pairs(staged) do
		input[var] = value
		applied[var] = value
	end
	for _, var in ipairs(resetList) do
		input[var] = nil
		applied[var] = dkjson.null
	end
	local ct = build.configTab
	if customLines then
		-- replace the text of the "Default" block (a new first block if there is none) and keep the other blocks
		local configSet = ct.configSets[ct.activeConfigSetId]
		configSet.customModsList = configSet.customModsList or { }
		local list = configSet.customModsList
		local target
		for _, block in ipairs(list) do
			if block.title == "Default" then
				target = block
				break
			end
		end
		if not target then
			target = { title = "Default" }
			t_insert(list, 1, target)
		end
		target.enabled, target.text = true, t_concat(customLines, "\n")
		input.customMods = nil
		if ct.UpdateCustomModsControls then
			pcall(ct.UpdateCustomModsControls, ct)
		end
	end
	if ct.UpdateControls then
		pcall(ct.UpdateControls, ct)
	end
	launch.promptMsg = nil
	ct:BuildModList()
	ct:AddUndoState()
	recalc("set_config")
	-- verify
	for var, value in pairs(staged) do
		if configInput()[var] ~= value then
			fail("PoB dropped config value %s (now %s)", var, tostring(configInput()[var]))
		end
	end
	local res = { ok = true, applied = obj(applied), before = before, summary = summary(), warnings = warnings() }
	if customReport then
		res.customMods = arr(customReport)
	end
	return res
end

-- ====================================================================== stats
local STAT_PRESETS = {
	offence = {
		"CombinedDPS", "FullDPS", "TotalDPS", "TotalDot", "TotalDotDPS", "WithDotDPS", "AverageDamage", "AverageHit", "AverageBurstDamage",
		"Speed", "HitSpeed", "HitChance", "AccuracyHitChance", "Accuracy", "CritChance", "CritMultiplier", "CritEffect",
		"BleedDPS", "IgniteDPS", "PoisonDPS", "WithBleedDPS", "WithIgniteDPS", "WithPoisonDPS", "CullingDPS", "ImpaleDPS",
		"ManaCost", "LifeCost", "SpiritCost", "RageCost", "AreaOfEffectRadiusMetres", "WeaponRange", "Cooldown", "Duration",
		"PhysicalMin", "PhysicalMax", "FireMin", "FireMax", "ColdMin", "ColdMax", "LightningMin", "LightningMax", "ChaosMin", "ChaosMax",
		"MainHand.TotalDPS", "MainHand.AverageDamage", "MainHand.Speed", "MainHand.CritChance", "MainHand.HitChance",
		"OffHand.TotalDPS", "OffHand.AverageDamage", "OffHand.Speed", "OffHand.CritChance",
		"EnemyStunThreshold", "StunBuildupPerHit", "ArmourBreakPerHit",
	},
	defence = {
		"Life", "LifeUnreserved", "LifeRegenRecovery", "LifeLeechGainRate", "LifeRecoup",
		"EnergyShield", "EnergyShieldRegenRecovery", "EnergyShieldRechargeDelay", "Mana", "ManaUnreserved", "ManaRegenRecovery",
		"Spirit", "SpiritUnreserved", "Rage", "MaximumRage",
		"Armour", "Evasion", "Ward", "PhysicalDamageReduction", "EvadeChance", "DeflectChance", "DeflectionRating",
		"BlockChance", "BlockChanceMax", "SpellBlockChance", "SuppressionChance", "DodgeChance",
		"FireResist", "ColdResist", "LightningResist", "ChaosResist",
		"FireResistOverCap", "ColdResistOverCap", "LightningResistOverCap", "ChaosResistOverCap",
		"FireResistMax", "ColdResistMax", "LightningResistMax", "ChaosResistMax",
		"TotalEHP", "SecondMinimalMaximumHitTaken",
		"PhysicalMaximumHitTaken", "FireMaximumHitTaken", "ColdMaximumHitTaken", "LightningMaximumHitTaken", "ChaosMaximumHitTaken",
		"EffectiveMovementSpeedMod", "MovementSpeedMod", "StunThreshold", "AilmentThreshold", "StunAvoidChance",
		"TotalNetRegen", "NetLifeRegen", "NetManaRegen",
	},
	attributes = {
		"Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt", "ExtraPoints",
	},
}
STAT_PRESETS.core = {
	"CombinedDPS", "FullDPS", "TotalDPS", "AverageDamage", "Speed", "HitChance", "CritChance", "CritMultiplier",
	"Life", "EnergyShield", "Mana", "Spirit", "SpiritUnreserved", "Armour", "Evasion", "BlockChance",
	"FireResist", "ColdResist", "LightningResist", "ChaosResist", "TotalEHP",
	"PhysicalMaximumHitTaken", "FireMaximumHitTaken", "ColdMaximumHitTaken", "LightningMaximumHitTaken", "ChaosMaximumHitTaken",
	"EffectiveMovementSpeedMod", "Str", "Dex", "Int",
}

local function getPath(o, key)
	local cur = o
	for part in tostring(key):gmatch("[^%.]+") do
		if type(cur) ~= "table" then
			return nil
		end
		cur = cur[part]
	end
	return cur
end

function API.get_stats(args)
	ensureBuild()
	if args.recalc ~= false then
		recalc("get_stats")
	end
	local o = build.calcsTab.mainOutput
	local stats = { }
	local missing = { }
	local function add(key)
		local v = getPath(o, key)
		if type(v) == "number" then
			stats[key] = round(v, 2)
		elseif type(v) == "boolean" or type(v) == "string" then
			stats[key] = v
		elseif v == nil then
			t_insert(missing, key)
		end
	end
	local preset = lower(args.preset or ((args.keys and #args.keys > 0) and "" or "core"))
	if preset == "all" then
		for k, v in pairs(o) do
			if type(v) == "number" then
				stats[k] = round(v, 2)
			elseif type(v) == "boolean" or type(v) == "string" then
				stats[k] = v
			end
		end
		for _, sub in ipairs({ "MainHand", "OffHand" }) do
			if type(o[sub]) == "table" then
				for k, v in pairs(o[sub]) do
					if type(v) == "number" then
						stats[sub .. "." .. k] = round(v, 2)
					end
				end
			end
		end
	elseif preset ~= "" then
		local names = { }
		for p in preset:gmatch("[^,%s+]+") do
			local list = STAT_PRESETS[p]
			if not list then
				fail("unknown preset '%s'; use core, offence, defence, attributes, all (comma separated allowed)", p)
			end
			for _, k in ipairs(list) do
				names[k] = true
				add(k)
			end
		end
		missing = { } -- presets are best-effort: absent keys are simply not calculated for this build
	end
	for _, key in ipairs(args.keys or { }) do
		add(key)
	end
	local res = characterInfo()
	res.stats = obj(stats)
	if #missing > 0 then
		res.missingKeys = missing
	end
	local env = build.calcsTab.mainEnv
	local mainSkill = env.player.mainSkill
	if mainSkill and mainSkill.activeEffect and mainSkill.activeEffect.grantedEffect then
		local supports = { }
		for _, eff in ipairs(mainSkill.effectList or { }) do
			if eff.grantedEffect and eff.grantedEffect.support then
				t_insert(supports, eff.grantedEffect.name)
			end
		end
		res.mainSkill = {
			name = mainSkill.activeEffect.grantedEffect.name,
			level = mainSkill.activeEffect.level,
			quality = mainSkill.activeEffect.quality,
			supports = arr(supports),
			socketGroup = build.mainSocketGroup,
			statSet = mainSkill.activeEffect.statSet and (mainSkill.activeEffect.statSet.label
				or (mainSkill.activeEffect.statSet.statSet and mainSkill.activeEffect.statSet.statSet.label)) or nil,
			infoMessage = mainSkill.infoMessage and strip(mainSkill.infoMessage) or nil,
		}
		if mainSkill.skillData and mainSkill.skillData.showAverage then
			res.mainSkill.showAverage = true
			res.mainSkill.dpsNote = "PoB flags this skill as 'show average': CombinedDPS/AverageDamage are damage per use, TotalDPS is hit DPS (per second)"
		end
	end
	if type(o.SkillDPS) == "table" and #o.SkillDPS > 0 then
		local list = { }
		for _, sd in ipairs(o.SkillDPS) do
			t_insert(list, { name = sd.name, dps = round(sd.dps, 1), count = sd.count, source = sd.source or sd.trigger, skillPart = sd.skillPart })
		end
		res.fullDpsSkills = list
	end
	if env.minion and type(o.Minion) == "table" then
		local m = { }
		for _, k in ipairs({ "CombinedDPS", "TotalDPS", "AverageDamage", "Speed", "Life", "EnergyShield" }) do
			if type(o.Minion[k]) == "number" then
				m[k] = round(o.Minion[k], 2)
			end
		end
		res.minion = m
	end
	res.points = pointsInfo()
	res.warnings = warnings()
	return res
end

-- ====================================================================== node power
function API.node_power(args)
	ensureBuild()
	recalc("node_power")
	local spec = build.spec
	local stat = args.stat or "CombinedDPS"
	local topN = tonumber(args.top_n) or 15
	local maxDist = tonumber(args.max_distance) or 6
	local typeName = lower(args.type or "any")
	local typeFn = NODE_TYPES[typeName]
	if not typeFn then
		fail("unknown node type '%s'", tostring(args.type))
	end
	local calcFunc, calcBase = build.calcsTab:GetMiscCalculator()
	if not calcFunc then
		fail("PoB misc calculator is not available")
	end
	local useFullDPS = stat == "FullDPS"
	local function statOf(output)
		local v = getPath(output, stat)
		if type(v) ~= "number" then
			return nil
		end
		return v
	end
	local base = statOf(calcBase)
	if base == nil then
		if useFullDPS then
			fail("FullDPS is not calculated: no socket group is included in Full DPS (set include_in_full_dps=true in set_skills)")
		end
		fail("stat '%s' is not a numeric key of PoB's output (see get_stats preset=all)", tostring(stat))
	end
	-- EHP estimation is the slow part of a what-if pass; only pay for it when the stat needs it
	local skipEHP = not (stat:find("EHP") or stat:find("MaximumHitTaken") or stat:find("SurvivalTime"))
	local rawCalc = calcFunc
	calcFunc = function(override, fullDPS)
		return rawCalc(override, fullDPS, nil, skipEHP)
	end
	-- other stats come from the EHP pass too (PhysicalDamageReduction, StunThreshold, FlaskEffect, ...)
	if skipEHP and statOf(calcFunc({ }, useFullDPS)) == nil then
		skipEHP = false
	end
	local lowerIsBetter = args.lower_is_better and true or false
	local candidates = { }
	local cache = { }
	local evaluated = 0
	for id, node in pairs(spec.nodes) do
		if not node.alloc and node.path and isSelectableNode(node) and nodeUsable(node) and typeFn(node)
			and node.modKey and node.modKey ~= "" and (node.pathDist or 1000) <= maxDist
			and not (build.calcsTab.mainEnv.grantedPassives and build.calcsTab.mainEnv.grantedPassives[id]) then
			local key = node.modKey .. "|" .. node.type .. "|" .. tostring(node.ascendancyName) .. "|" .. (node.isAttribute and "attr" or "")
			local single = cache[key]
			if single == nil then
				local out = calcFunc({ addNodes = { [node] = true } }, useFullDPS)
				single = (statOf(out) or base) - base
				cache[key] = single
				evaluated = evaluated + 1
			end
			t_insert(candidates, { node = node, single = single, dist = node.pathDist })
		end
	end
	local sign = lowerIsBetter and -1 or 1
	table.sort(candidates, function(a, b)
		if a.single ~= b.single then return a.single * sign > b.single * sign end
		if a.dist ~= b.dist then return a.dist < b.dist end
		return a.node.id < b.node.id
	end)
	-- whole-path evaluation for the most promising candidates
	local pathBudget = m_min(#candidates, tonumber(args.path_candidates) or m_max(topN * 4, 40))
	local results = { }
	for i = 1, pathBudget do
		local c = candidates[i]
		local node = c.node
		local pathDelta = c.single
		local pathNames = { }
		if c.dist > 1 then
			local addNodes = { }
			for _, pathNode in ipairs(node.path) do
				addNodes[pathNode] = true
			end
			local out = calcFunc({ addNodes = addNodes }, useFullDPS)
			pathDelta = (statOf(out) or base) - base
			evaluated = evaluated + 1
		end
		for _, pathNode in ipairs(node.path) do
			if pathNode ~= node then
				t_insert(pathNames, pathNode.dn)
			end
		end
		local r = nodeBrief(node, true)
		r.points = c.dist
		r.delta = round(c.single, 2)
		r.deltaPercent = base ~= 0 and round(c.single / base * 100, 2) or nil
		r.pathDelta = round(pathDelta, 2)
		r.pathDeltaPerPoint = round(pathDelta / c.dist, 2)
		r.pathDeltaPercent = base ~= 0 and round(pathDelta / base * 100, 2) or nil
		r._sort = pathDelta / c.dist
		if #pathNames > 0 then
			r.via = pathNames
		end
		t_insert(results, r)
	end
	local sortBy = lower(args.sort or "per_point")
	table.sort(results, function(a, b)
		local va, vb
		if sortBy == "total" then
			va, vb = a.pathDelta, b.pathDelta
		elseif sortBy == "single" then
			va, vb = a.delta, b.delta
		else
			va, vb = a._sort, b._sort
		end
		if va ~= vb then return va * sign > vb * sign end
		return a.id < b.id
	end)
	for i = #results, topN + 1, -1 do
		results[i] = nil
	end
	for _, r in ipairs(results) do
		r._sort = nil
	end
	return {
		stat = stat,
		base = round(base, 2),
		maxDistance = maxDist,
		candidates = #candidates,
		calculations = evaluated,
		sort = sortBy,
		nodes = arr(results),
		note = "delta = this node alone (PoB node power); pathDelta = node plus every unallocated node on PoB's shortest path to it; points = path length",
	}
end

-- ====================================================================== weapon sets
local function weaponSetSlots(set)
	-- returns { ["Weapon 1"] = slotControl, ["Weapon 2"] = slotControl } for weapon set `set`
	local out = { }
	for name, slot in pairs(build.itemsTab.slots) do
		-- weapon slots are "Weapon 1", "Weapon 1 Swap", "Weapon 1 Set 3" (jewel sockets of the weapon share the prefix)
		if slot.weaponSet == set and not slot.nodeId and not name:find("Jewel", 1, true) and not name:find("Abyssal", 1, true) then
			local hand = name:match("^(Weapon [12])$") or name:match("^(Weapon [12]) Swap$") or name:match("^(Weapon [12]) Set %d$")
			if hand then
				out[hand] = slot
			end
		end
	end
	return out
end

local function weaponSetState()
	local itemsTab = build.itemsTab
	local sets = { }
	local count = itemsTab:GetWeaponSetCount(build.calcsTab.mainEnv and build.calcsTab.mainEnv.modDB)
	for set = 1, 3 do
		local entry = { set = set, available = set <= count }
		for hand, slot in pairs(weaponSetSlots(set)) do
			local item = slot.selItemId ~= 0 and itemsTab.items[slot.selItemId] or nil
			local e = { slot = slot.slotName }
			if item then
				e.item = item.name
				e.type = item.type
				if item.weaponData and item.weaponData[1] then
					e.physicalDPS = round(item.weaponData[1].PhysicalDPS, 1)
					e.totalDPS = round(item.weaponData[1].TotalDPS, 1)
					e.attackRate = round(item.weaponData[1].AttackRate, 3)
				end
			end
			entry[hand == "Weapon 1" and "mainHand" or "offHand"] = e
		end
		t_insert(sets, entry)
	end
	local groups = { }
	for index, group in ipairs(build.skillsTab.socketGroupList) do
		local gemNames = { }
		for _, gi in ipairs(group.gemList) do
			t_insert(gemNames, gi.nameSpec)
		end
		local inSets = { }
		for set = 1, 3 do
			if group["set" .. set] ~= false then
				t_insert(inSets, set)
			end
		end
		t_insert(groups, { index = index, gems = arr(gemNames), sets = arr(inSets),
			label = build.skillsTab:GetSocketGroupWeaponSetLabel(group), usedWeaponSet = build.skillsTab:GetSocketGroupWeaponSet(group),
			main = index == build.mainSocketGroup })
	end
	local p = pointsInfo()
	return {
		activeSet = itemsTab.activeItemSet.weaponSet,
		calcWeaponSet = build.calcsTab.mainEnv and build.calcsTab.mainEnv.weaponSet,
		weaponSetCount = count,
		sets = sets,
		skillGroups = arr(groups),
		weaponSetPoints = { set1 = p.weaponSet1Used, set2 = p.weaponSet2Used, set3 = p.weaponSet3Used, maxPerSet = p.weaponSetMax },
		note = "PoB calculates the main skill with the weapon set its socket group is bound to (first allowed set if the active one is excluded). "
			.. "Weapon-set passives: alloc_nodes with weapon_set=1..3. Set 3 exists only with an 'additional weapon set' source (e.g. Master at Arms) or when set 3 is active.",
	}
end

local WEAPON_SET_KEYS = { items = { set = true, slot = true, item_text = true, unique = true, keep_previous = true },
	skill_groups = { group = true, sets = true } }

function API.weapon_sets(args)
	ensureBuild()
	local itemsTab = build.itemsTab
	local results = { }
	for field, allowed in pairs(WEAPON_SET_KEYS) do
		for i, spec in ipairs(args[field] or { }) do
			for key in pairs(spec) do
				if not allowed[key] then
					fail("%s[%d]: unknown key '%s' (use %s)", field, i, tostring(key), keyList(allowed))
				end
			end
		end
	end
	-- 1. items per set
	for _, spec in ipairs(args.items or { }) do
		local set = tonumber(spec.set)
		if not set or set < 1 or set > 3 then
			fail("items[].set must be 1, 2 or 3")
		end
		local hand = lower(spec.slot or "weapon 1")
		hand = (hand == "main" or hand == "main hand" or hand == "weapon 1" or hand == "mainhand") and "Weapon 1"
			or (hand == "off" or hand == "off hand" or hand == "weapon 2" or hand == "offhand") and "Weapon 2" or nil
		if not hand then
			fail("items[].slot must be 'Weapon 1' (main hand) or 'Weapon 2' (off hand)")
		end
		local slot = weaponSetSlots(set)[hand]
		if not slot then
			fail("PoB has no slot for %s in weapon set %d", hand, set)
		end
		local res = API.equip_item({ slot = slot.slotName, item_text = spec.item_text, unique = spec.unique, keep_previous = spec.keep_previous })
		t_insert(results, { set = set, slot = slot.slotName, item = res.item and res.item.name, unequipped = res.unequipped, weapon = res.weapon,
			unsupportedMods = res.unsupportedMods })
	end
	-- 2. skill group binding
	for _, spec in ipairs(args.skill_groups or { }) do
		local group = build.skillsTab.socketGroupList[tonumber(spec.group) or 0]
		if not group then
			fail("skill_groups[].group %s does not exist (1..%d)", tostring(spec.group), #build.skillsTab.socketGroupList)
		end
		local want = { }
		for _, s in ipairs(spec.sets or { }) do
			want[tonumber(s)] = true
		end
		if not next(want) then
			fail("skill_groups[].sets must list at least one weapon set (1-3)")
		end
		for set = 1, 3 do
			group["set" .. set] = want[set] and true or false
		end
	end
	-- 3. active set
	if args.active_set ~= nil then
		local set = tonumber(args.active_set)
		if not set or set < 1 or set > 3 then
			fail("active_set must be 1, 2 or 3")
		end
		itemsTab.activeItemSet.weaponSet = set
	end
	itemsTab:PopulateSlots()
	recalc("weapon_sets")
	local state = weaponSetState()
	state.ok = true
	if #results > 0 then
		state.equipped = results
	end
	state.summary = summary()
	state.warnings = warnings()
	return state
end

-- ====================================================================== rotation DPS (data-driven skill profiles)
-- PoB computes every stat set of the main skill; a profile (profiles/<name>.json or an inline object) says which
-- parts the skill has, how often each part hits and how long the boosted window lasts. No skill name is hard-coded here.
local function loadProfile(spec)
	if type(spec) == "table" then
		return spec, spec.name or "inline"
	end
	local name = tostring(spec)
	local text = POB_MCP.sources[name .. ".json"]
	if not text then
		fail("unknown skill profile '%s'; use 'cyclone' or pass a profile object", name)
	end
	local profile, _, err = dkjson.decode(text)
	if not profile then
		fail("skill profile '%s' is not valid JSON: %s", name, tostring(err))
	end
	return profile, name
end

local function mainGemOf(skillId)
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	for _, gi in ipairs(group and group.gemList or { }) do
		local ge = gi.gemData and gi.gemData.grantedEffect
		if ge and ge.id == skillId then
			return gi, ge
		end
	end
	local ge = data.skills[skillId]
	fail("the main socket group (%d) has no %s gem; make the group with that gem the main one", build.mainSocketGroup, ge and ge.name or tostring(skillId))
end

-- a profile number is either a literal or { stat = "<PoB stat id>", scale = x }, read from PoB's constant stats
local function profileNumber(v, statSet, what)
	local n = tonumber(v)
	if type(v) == "table" then
		for _, cs in ipairs(statSet.constantStats or { }) do
			if cs[1] == v.stat then
				n = cs[2] * (v.scale or 1)
			end
		end
		if not n then
			fail("profile %s: '%s' is not a constant stat of stat set '%s'", what, tostring(v.stat), tostring(statSet.label))
		end
	end
	if not n or n <= 0 then
		fail("profile %s must be a number above 0 or { stat, scale }", what)
	end
	return n
end

local function extraMultiplier(list, part)
	local mult = 1
	for _, e in ipairs(list) do
		local applies = not e.applies_to
		for _, a in ipairs(e.applies_to or { }) do
			applies = applies or a == part
		end
		if applies then
			mult = mult * (1 + e.more_pct / 100)
		end
	end
	return mult
end

-- merge profile, scenario and call arguments into the list of active parts; reject anything that would be ignored
local function resolveParts(profile, scenario, args, sets, extraMore)
	if type(profile.parts) ~= "table" or not profile.parts[1] then
		fail("profile needs a list 'parts'")
	end
	local known, knownModes, parts, modes = { }, { }, { }, nil
	for _, spec in ipairs(profile.parts) do
		if type(spec.name) ~= "string" or known[spec.name] then
			fail("profile: every part needs a unique 'name'")
		end
		local p = { }
		for _, src in ipairs({ spec, (scenario.parts or { })[spec.name] or { }, (args.parts or { })[spec.name] or { } }) do
			if type(src) ~= "table" then
				fail("parts.%s must be an object, e.g. { hits = 2 }", spec.name)
			end
			for k, v in pairs(src) do
				p[k] = v
			end
		end
		if not sets[p.stat_set] then
			fail("profile part '%s': the skill has no stat set %s (it has 1-%d)", p.name, tostring(p.stat_set), #sets)
		end
		if type(p.output) ~= "string" then
			fail("profile part '%s' needs an 'output'", p.name)
		end
		if p.applications then
			local from = known[p.applications.from]
			if not (from and from.interval_s and p.tail_output and p.applications.config) then
				fail("profile part '%s': applications needs 'config', an earlier part with interval_s as 'from', and the part needs tail_output", p.name)
			end
		end
		known[p.name] = p
		if p.mode then
			knownModes[p.mode] = true
		end
		t_insert(parts, p)
	end
	local function check(names, valid, what)
		for _, name in ipairs(names) do
			if not valid[name] then
				local list = { }
				for n in pairs(valid) do
					t_insert(list, n)
				end
				table.sort(list)
				fail("unknown %s '%s' (the profile has: %s)", what, tostring(name), t_concat(list, ", "))
			end
		end
	end
	for name in pairs(args.parts or { }) do
		check({ name }, known, "part")
	end
	for _, e in ipairs(extraMore) do
		check(e.applies_to or { }, known, "part in applies_to")
		if type(e.more_pct) ~= "number" then
			fail("extra_more entries need a number 'more_pct'")
		end
	end
	if args.modes then
		check(args.modes, knownModes, "mode")
		modes = { }
		for _, m in ipairs(args.modes) do
			modes[m] = true
		end
	end
	local active = { }
	for _, p in ipairs(parts) do
		if not p.mode or not modes or modes[p.mode] then
			t_insert(active, p)
		end
	end
	return active
end

-- One use of each listed skill: time from its attack speed, damage from its TotalDPS. A skill limited by its cooldown takes
-- the use time of the others (the cycle is longer than the cooldown). Returns nil when a skill is not in the build.
local function measureSetup(skills, pass)
	local uses, refTime = { }, nil
	for _, name in ipairs(skills) do
		for i, group in ipairs(build.skillsTab.socketGroupList) do
			local gem = group.gemList[1]
			if group.enabled and gem and gem.enabled and gem.nameSpec == name then
				local o = pass(i)
				if (o.Speed or 0) > 0 then
					local onCooldown = o.Cooldown and o.Time and math.abs(o.Time - o.Cooldown) < 0.01
					t_insert(uses, { name = name, time = not onCooldown and 1 / o.Speed or nil, damage = o.TotalDPS / o.Speed, lifeCost = o.LifeCost or 0, manaCost = o.ManaCost or 0 })
					refTime = not onCooldown and 1 / o.Speed or refTime
				end
				break
			end
		end
	end
	if #uses ~= #skills or not refTime then
		return nil
	end
	local total = { seconds = 0, damage = 0, lifeCost = 0, manaCost = 0, uses = uses }
	for _, u in ipairs(uses) do
		u.time = u.time or refTime
		total.seconds = total.seconds + u.time
		for _, k in ipairs({ "damage", "lifeCost", "manaCost" }) do
			total[k] = total[k] + u[k]
		end
	end
	total.dps = total.damage / total.seconds
	return total
end

local function constantStats(support)
	local stats = { }
	local set = support.grantedEffect.statSets and support.grantedEffect.statSets[1]
	for _, stat in ipairs(set and set.constantStats or { }) do
		stats[stat[1]] = stat[2]
	end
	return stats
end

local RAGE_ON_HIT = { ["hit"] = true, ["melee hit"] = true, ["attack hit"] = true, ["melee weapon hit"] = true, ["hit with attacks"] = true }

-- Rage per second from "Gain N Rage on Hit" lines and supports of the main skill;
-- each source works at most once per use and once per 0.5 s unless its text says otherwise
local function rageOnHit(env)
	local rate, usesPerS = 0, env.player.output.Speed or 0
	local function add(line)
		local amount, target = lower(line):gsub("^grants ", "gain "):match("^gain (%d+) rage on (.+)$")
		local limit
		if target and target:find(", no more than") then
			target, limit = target:match("^(.-), no more than once every ([%d%.]+) seconds?$")
		end
		if RAGE_ON_HIT[target or ""] then
			rate = rate + amount * m_min(1 / (tonumber(limit) or 0.5), usesPerS)
		end
	end
	for _, node in pairs(env.allocNodes) do
		for _, line in ipairs(node.sd or { }) do
			add(line)
		end
	end
	for _, item in pairs(env.player.itemList) do
		for _, list in ipairs({ item.enchantModLines, item.runeModLines, item.implicitModLines, item.explicitModLines }) do
			for _, ml in ipairs(list) do
				if item:CheckModLineVariant(ml) then
					add(ml.range and itemLib.applyRange(ml.line, ml.range) or ml.line)
				end
			end
		end
	end
	for _, support in ipairs(env.player.mainSkill.supportList) do
		add(string.format("Gain %d Rage on Hit", constantStats(support)["gain_x_rage_on_melee_hit"] or 0))
	end
	return rate
end

-- Config values for the average of the first `seconds` of a fight, from the calculated build
local function openingConfig(env, seconds)
	local config = { enemyMultiplierEnemyPresenceSeconds = seconds / 2 }
	local maxRage, ragePerS = env.player.output.MaximumRage, nil
	if maxRage then
		ragePerS = rageOnHit(env)
		local rampS = ragePerS > 0 and maxRage / ragePerS or m_huge
		config.multiplierRage = rampS < seconds and maxRage * (1 - rampS / 2 / seconds) or ragePerS * seconds / 2
	end
	for _, support in ipairs(env.player.mainSkill.supportList) do
		local stats = constantStats(support)
		if stats["support_channelling_damage_cap"] then
			config.multiplierChannelling = m_ceil(stats["support_channelling_damage_cap"] / stats["support_chanelling_damage_+%_final_per_second_channelling"])
		elseif stats["support_momentum_distance_travelled_to_gain_momentum"] and env.player.output.MovementSpeedWhileUsingSkill then
			config.momentumDamage = true
		end
	end
	return config, ragePerS
end

-- Multipliers for supports that ramp up in every window; only where `config` counts the support in full
local function rampUps(player, config, windowS)
	local more = { }
	for _, support in ipairs(player.mainSkill.effectList) do -- without the supports PoB rejected
		local stats = constantStats(support)
		local full, average
		if stats["support_channelling_damage_cap"] then -- Burgeon: grows with every full second
			local perS, sum = stats["support_chanelling_damage_+%_final_per_second_channelling"], 0
			local cap = stats["support_channelling_damage_cap"]
			if perS * (config.multiplierChannelling or 0) >= cap then -- a lower value is the user's own average
				for s = 0, windowS do
					sum = sum + m_min(perS * s, cap) * m_min(1, windowS - s)
				end
				full, average = cap, sum / windowS
			end
		elseif config.momentumDamage and stats["support_momentum_distance_travelled_to_gain_momentum"] and player.output.MovementSpeedWhileUsingSkill then -- Momentum: starts after a distance
			local rampS = stats["support_momentum_distance_travelled_to_gain_momentum"] / (data.characterConstants.base_speed * player.output.MovementSpeedWhileUsingSkill)
			full = stats["support_momnetum_damage_+%_final_with_momentum"]
			average = full * m_max(0, 1 - rampS / windowS)
		end
		if full then
			t_insert(more, { name = support.grantedEffect.name .. " ramp-up", support = lower(support.grantedEffect.name):match("^%a+"), more_pct = round(((100 + average) / (100 + full) - 1) * 100, 2) })
		end
	end
	return more
end

-- Checks the arguments of rotation_dps and returns an object with
--   run(withSurface, nodes): one measurement; `nodes` is an optional change of the passive tree { addNodes, removeNodes }
--   quick(nodes): PoB output of the first part alone, always with the config of the first run
--   restore(): restores the config and the gem; call it at the end in any case
local function openRotation(args)
	local profile, profileName = loadProfile(args.profile)
	local scenario = { }
	if args.scenario then
		scenario = profile.scenarios and profile.scenarios[args.scenario]
		if not scenario then
			local names = { }
			for n in pairs(profile.scenarios or { }) do
				t_insert(names, n)
			end
			table.sort(names)
			fail("profile '%s' has no scenario '%s' (has: %s)", profileName, tostring(args.scenario), t_concat(names, ", "))
		end
	end
	if not profile.skill_id then
		fail("profile needs a 'skill_id' (skillId in search_gems)")
	end
	local gem, ge = mainGemOf(profile.skill_id)
	local sets = ge.statSets
	local surface = args.surface or scenario.surface -- nil: keep the ground options of the build
	local surfaces = profile.surfaces or { }
	for name, values in pairs(surfaces) do
		if type(values) ~= "table" then
			fail("profile '%s': surface '%s' must be an object of config values, e.g. {\"cycloneElement\": \"Lightning\"}", profileName, tostring(name))
		end
	end
	if surface and surface ~= "none" and not surfaces[surface] then
		fail("profile '%s' has no surface '%s'", profileName, surface)
	end
	local chance = tonumber(args.surface_chance) or 100
	if chance < 0 or chance > 100 then
		fail("surface_chance must be a number from 0 to 100")
	end
	local givenMore = { }
	for _, list in ipairs({ scenario.extra_more or { }, args.extra_more or { } }) do
		for _, e in ipairs(list) do
			t_insert(givenMore, e)
		end
	end
	local parts = resolveParts(profile, scenario, args, sets, givenMore)

	local input = configInput()
	local savedSet = gem.statSet and gem.statSet[ge.id]
	gem.statSet = gem.statSet or { }
	local savedInput = { }
	local function setInput(var, value)
		local entry, err = loadConfigVars().byVar[var], nil
		if not entry then
			fail("unknown config option '%s' (use list_config_options)", tostring(var))
		end
		if value ~= nil then
			value, err = coerceConfig(entry, value)
			if value == nil then
				fail("config option %s: %s", var, err)
			end
		end
		if savedInput[var] == nil then
			savedInput[var] = { input[var] }
		end
		input[var] = value
	end
	local function restoreInput()
		for var, saved in pairs(savedInput) do
			input[var] = saved[1]
		end
	end
	-- a surface is a set of config values: { option = value }; "none" resets every option of the surfaces
	local function setSurface(which)
		for _, values in pairs(surfaces) do
			for var in pairs(values) do
				setInput(var, nil)
			end
		end
		for var, value in pairs(surfaces[which] or { }) do
			setInput(var, value)
		end
		build.configTab:BuildModList()
	end
	-- options that are on only part of the time: every on/off combination is measured and weighted
	local uptime, states = { }, { { weight = 1, off = { } } }
	for var, share in pairs(scenario.uptime or { }) do
		if (args.config or { })[var] == nil then -- an explicit config value wins
			uptime[var] = share
		end
	end
	for var, share in pairs(args.uptime or { }) do
		if (args.config or { })[var] ~= nil then
			fail("pass %s in config or in uptime, not in both", tostring(var))
		end
		uptime[var] = share
	end
	for var, share in pairs(uptime) do
		local entry = loadConfigVars().byVar[var]
		if not entry or entry.type ~= "check" then
			fail("uptime: '%s' is not an on/off config option", tostring(var))
		end
		if type(share) ~= "number" or share < 0 or share > 1 then
			fail("uptime of %s must be a number from 0 to 1", var)
		end
		local split = { }
		for _, state in ipairs(states) do
			if share > 0 then
				t_insert(split, { weight = state.weight * share, off = state.off })
			end
			if share < 1 then
				local off = copyTable(state.off)
				off[var] = true
				t_insert(split, { weight = state.weight * (1 - share), off = off })
			end
		end
		states = split
	end
	-- a surface chance below 100% is the share of the time spent on the surface
	local surfaceShare = surface and surface ~= "none" and chance < 100 and chance / 100
	if surfaceShare then
		local split = { }
		for _, state in ipairs(states) do
			if surfaceShare > 0 then
				t_insert(split, { weight = state.weight * surfaceShare, off = state.off })
			end
			local off = copyTable(state.off)
			off.surface = true
			t_insert(split, { weight = state.weight * (1 - surfaceShare), off = off })
		end
		states = split
	end
	local surfaceOff -- true while the result without the surface is measured

	local r = { profileName = profileName, skill = ge.name, scenario = scenario, sets = sets, parts = parts, surface = surface, chance = chance, uptime = uptime }

	local quickInput, quickReady

	local function setState(state)
		for var in pairs(uptime) do
			setInput(var, not state.off[var])
		end
		if surfaceShare then
			setSurface((surfaceOff or state.off.surface) and "none" or surface)
		end
		build.configTab:BuildModList()
	end

	function r.run(withSurface, nodes)
		local m = { extraMore = { unpack(givenMore) }, notes = { } }
		local env -- of the last pass
		local setupS, setupDps, boostedS, cycleS
		local function pass(group)
			local output
			output, env = calcPass({ addNodes = nodes and nodes.addNodes, removeNodes = nodes and nodes.removeNodes, mainSocketGroup = group })
			return output
		end
		-- PoB output of one stat set, plus the attack or cast speed modifiers of the build as speedFactor
		local function calcStatSet(index)
			gem.statSet[ge.id] = index
			local output = pass()
			local player = env.player
			local ms = player.mainSkill
			if not (ms and ms.activeEffect and ms.activeEffect.grantedEffect and ms.activeEffect.grantedEffect.id == ge.id) then
				fail("main skill is not %s after recalculation", ge.name)
			end
			if ms.activeEffect.statSet.skillFlags and ms.activeEffect.statSet.skillFlags.disable then
				fail("%s is disabled: %s", ge.name, strip(tostring(ms.disableReason or "?")))
			end
			m.weaponAPS = player.weaponData1 and player.weaponData1.AttackRate or 1
			m.skillBase = 1 + (ms.skillData.attackSpeedMultiplier or 0) / 100
			local baseTime = ms.skillData.castTimeOverride or ge.castTime or 1
			if ge.skillTypes[SkillType.Attack] and not ms.skillData.castTimeOverridesAttackTime then
				baseTime = (1 / m.weaponAPS + (ms.skillData.additionalAttackTime or 0)) / m.skillBase
			end
			-- PoB's AverageDamage is that of one weapon, also when both hit; TotalDPS counts both
			local flags = ms.activeEffect.statSet.skillFlags
			local weapons = flags and flags.bothWeaponAttack and ms.skillData.doubleHitsWhenDualWielding and 2 or 1
			return setmetatable({ speedFactor = (output.Speed or 0) * baseTime, weapons = weapons }, { __index = output })
		end
		local function measure()
			local cache, out = { }, { }
			for _, p in ipairs(parts) do
				local o, statSet = cache[p.stat_set] or calcStatSet(p.stat_set), sets[p.stat_set]
				cache[p.stat_set] = o
				local part = { }
				-- PoB derives the strongest of overlapping ailments from the uninterrupted hit rate of the stat set; give it the real number of applications
				local from = p.applications and out[p.applications.from]
				if from then
					part.applications = m_max(from.rate * from.hits * from.weapons * (getPath(o, p.tail_output) or 0) * boostedS / cycleS, 1)
					setInput(p.applications.config, part.applications)
					build.configTab:BuildModList()
					o = calcStatSet(p.stat_set)
					input[p.applications.config] = savedInput[p.applications.config][1]
					build.configTab:BuildModList()
				end
				local value = getPath(o, p.output)
				if type(value) ~= "number" then
					fail("profile part '%s': PoB has no number '%s' for this skill", p.name, p.output)
				end
				part.speedFactor, part.dps = o.speedFactor, value
				if p.interval_s then
					part.perHit = value
					part.interval = profileNumber(p.interval_s, statSet, p.name .. ".interval_s")
					part.rate = profileNumber(p.per_emission or 1, statSet, p.name .. ".per_emission") / part.interval * (p.rate_scales_with_speed and part.speedFactor or 1)
					part.hits = profileNumber(p.hits or 1, statSet, p.name .. ".hits")
					if p.max_hits then
						part.duration = getPath(o, p.max_hits.duration_output or "Duration") or 0
						part.maxHits = m_floor(part.duration / profileNumber(p.max_hits.every_s, statSet, p.name .. ".max_hits.every_s") + 1e-9)
						part.hits = m_min(part.hits, part.maxHits)
					end
					part.weapons = p.output == "AverageDamage" and o.weapons or 1
					part.dps = value * part.rate * part.hits * part.weapons
				end
				part.dps = part.dps * extraMultiplier(m.extraMore, p.name)
				part.tail = p.tail_output and getPath(o, p.tail_output)
				out[p.name] = part
			end
			return out
		end

		local function averageSetup(skills)
			local out
			for _, state in ipairs(states) do
				setState(state)
				local use = measureSetup(skills, pass)
				if use then
					out = out or { seconds = 0, damage = 0, lifeCost = 0, manaCost = 0, uses = use.uses }
					for _, k in ipairs({ "seconds", "damage", "lifeCost", "manaCost" }) do
						out[k] = out[k] + state.weight * use[k]
					end
				end
			end
			if out then
				out.dps = out.damage / out.seconds
			end
			return out
		end
		-- details come from the first state (options on), dps is the weighted average
		local function measureStates()
			local out
			for _, state in ipairs(states) do
				setState(state)
				local measured = measure()
				out = out or measured
				for name, part in pairs(measured) do
					out[name].average = (out[name].average or 0) + state.weight * part.dps
				end
			end
			for _, part in pairs(out) do
				part.dps = part.average
			end
			return out
		end

		restoreInput()
		for _, config in ipairs({ scenario.config or { }, args.config or { } }) do
			for var, value in pairs(config) do
				setInput(var, value)
			end
		end
		if surface then
			setSurface(surface)
		end
		build.configTab:BuildModList()
		local windowS = tonumber(args.window_s) or profile.window_s and profileNumber(profile.window_s, sets[1], "window_s")
		if scenario.opening_s then
			calcStatSet(1)
			local config, ragePerS = openingConfig(env, scenario.opening_s)
			m.opening = { seconds = scenario.opening_s, ragePerSecond = ragePerS, config = { } }
			for var, value in pairs(config) do
				if (args.config or { })[var] == nil and (scenario.config or { })[var] == nil and uptime[var] == nil then
					setInput(var, value)
					m.opening.config[var] = value
				end
			end
			if m.opening.config.multiplierRage == 0 then
				t_insert(m.notes, "Rage counts as 0: no Rage on Hit line recognised; pass multiplierRage in config")
			end
			build.configTab:BuildModList()
		end
		if not args.setup_s and profile.setup and profile.setup.skills then
			m.setup = averageSetup(profile.setup.skills)
		end
		setupS = tonumber(args.setup_s) or m.setup and m.setup.seconds or profile.setup and profile.setup.fallback_s or 0
		setupDps = tonumber(args.setup_dps) or m.setup and m.setup.dps or 0
		if scenario.overhead and not args.setup_s then -- time in every cycle without damage
			-- seconds of one use of the skill, weighted like the setup: an option such as a banner can change the speed
			local useS = 0
			for _, state in ipairs(states) do
				setState(state)
				useS = useS + state.weight / calcStatSet(1).Speed
			end
			m.overhead = { }
			local used = skillsUsed(env)
			local damage = setupDps * setupS
			for _, e in ipairs(scenario.overhead) do
				if not e.skill or used[e.skill] then
					local s = e.seconds or profileNumber(e.use_times, sets[1], "overhead.use_times") * useS
					m.overhead[e.name] = round(s, 3)
					setupS = setupS + s
				end
			end
			setupDps = setupS > 0 and damage / setupS or 0
		end
		cycleS = tonumber(args.cycle_s) or (setupS + (windowS or 0))
		if setupS < 0 or cycleS <= setupS then
			fail("the cycle (%g s) must be longer than the setup (%g s); pass window_s or cycle_s", cycleS, setupS)
		end
		boostedS = m_min(windowS or cycleS, cycleS - setupS)
		setState(states[1]) -- the setup may have left the last state
		calcStatSet(1) -- and another skill in env
		local ramping = { multiplierChannelling = input.multiplierChannelling, momentumDamage = uptime.momentumDamage == nil and input.momentumDamage }
		local ramps = { }
		for _, e in ipairs(rampUps(env.player, ramping, boostedS)) do
			-- a ramp-up entered by hand replaces the calculated one on its parts
			local manual, rest = { }, { }
			for _, g in ipairs(givenMore) do
				if g.more_pct < 0 and lower(tostring(g.name or "")):find(e.support, 1, true) then
					t_insert(manual, g)
					t_insert(m.notes, string.format("extra_more '%s' (%g%%) replaces the calculated %s (%g%%): remove it to use the calculated one", g.name, g.more_pct, e.name, e.more_pct))
				end
			end
			for _, p in ipairs(parts) do
				if extraMultiplier(manual, p.name) == 1 then
					t_insert(rest, p.name)
				end
			end
			if #rest > 0 then
				t_insert(ramps, { name = e.name, more_pct = e.more_pct, applies_to = #rest < #parts and rest or nil })
				t_insert(m.extraMore, ramps[#ramps])
			end
		end
		if not quickInput then
			quickInput = { }
			for var in pairs(savedInput) do
				quickInput[var] = { input[var] }
			end
			for var in pairs(uptime) do
				quickInput[var] = { not states[1].off[var] }
			end
		end
		m.cur = measureStates()
		setState(states[1])
		quickReady = false
		-- options that PoB hides because the build has no source for them, e.g. Rage without "Gain Rage on Hit"
		local used = skillsUsed(env)
		for var in pairs(savedInput) do
			local option = loadConfigVars().byVar[var].data
			local value = uptime[var] or input[var]
			if value and value ~= 0 then
				local flag, skills = option.ifPlayerFlag, option.ifSkill
				local idle = flag and not env.player.modDB:Flag(nil, flag)
				if skills then
					idle = true
					for _, name in ipairs(type(skills) == "table" and skills or { skills }) do
						idle = idle and not used[name]
					end
				end
				if idle then
					t_insert(m.notes, string.format("%s has no effect: the build has no source for it", var))
				end
			end
		end
		table.sort(m.notes)

		local plainS = cycleS - setupS - boostedS
		local total = setupDps * setupS
		for _, p in ipairs(parts) do
			local part = m.cur[p.name]
			local active = boostedS
			if p.outside_window then -- the supports stay ramped up in the plain phase
				active = active + plainS / extraMultiplier(ramps, p.name)
			end
			if part.tail and part.dps > 0 then -- damage over time keeps ticking after the last hit of the window
				part.tailS = m_min(part.tail, cycleS - active)
				active = active + part.tailS
			end
			total = total + part.dps * active
		end
		m.setupS, m.setupDps, m.boostedS, m.plainS, m.cycleS = setupS, setupDps, boostedS, plainS, cycleS
		m.average = total / cycleS
		if withSurface and surface and surface ~= "none" then
			setSurface("none")
			surfaceOff = true
			m.base = measureStates()
			surfaceOff = nil
		end
		return m
	end

	function r.quick(nodes)
		if not quickReady then
			for var, saved in pairs(quickInput) do
				input[var] = saved[1]
			end
			build.configTab:BuildModList()
			gem.statSet[ge.id] = parts[1].stat_set
			quickReady = true
		end
		return (calcPass(nodes))
	end

	function r.restore()
		gem.statSet[ge.id] = savedSet
		restoreInput()
		build.configTab:BuildModList()
		quickReady = false
	end
	return r
end

-- one measurement with the warnings of the build; withSurface adds the result without the elemental ground
local function measureRotation(args, withSurface)
	local r = openRotation(args)
	local ok, m = pcall(r.run, withSurface)
	r.restore()
	if not ok then
		error(m, 0)
	end
	for _, line in ipairs(warnings()) do
		t_insert(m.notes, line)
	end
	return m, r
end

function API.rotation_dps(args)
	ensureBuild()
	if evalRunning or build.buildFlag then
		recalc("rotation_dps") -- summary and warnings come from the last full recalculation
	end
	local m, r = measureRotation(args, true)
	local base, surface = m.base, r.surface

	local peak = 0
	local out = { }
	for _, p in ipairs(r.parts) do
		local part = m.cur[p.name]
		peak = peak + part.dps
		out[p.name] = {
			dps = round(part.dps, 1), statSet = r.sets[p.stat_set].label, source = part.perHit and "PoB hit x profile rate" or "PoB",
			perHit = part.perHit and round(part.perHit, 1), perSecond = part.rate and round(part.rate, 3), hitsPerTarget = part.hits, maxHitsPerTarget = part.maxHits, weapons = part.weapons == 2 and 2 or nil,
			intervalS = part.interval, durationS = part.duration and round(part.duration, 3), speedFactor = round(part.speedFactor, 4),
			tailS = part.tailS and round(part.tailS, 2), applications = part.applications and round(part.applications, 1), fromSurface = base and round(part.dps - base[p.name].dps, 1) or nil,
		}
	end
	local res = {
		ok = true, profile = r.profileName, skill = r.skill, scenario = args.scenario, parts = out,
		peakWindowDps = round(peak, 1), rotationAverageDps = round(m.average, 1),
		rotation = { cycleS = m.cycleS, setupS = m.setupS, setupDps = m.setupDps, windowS = m.boostedS, plainS = m.plainS, setup = m.setup, overhead = m.overhead,
			formula = "sum(part dps x its active time) + setupDps x setupS, divided by cycleS" },
		assumptions = { surface = surface or "as configured", surfaceChancePercent = base and r.chance or nil, modes = args.modes, extraMore = arr(m.extraMore), uptime = next(r.uptime) and r.uptime or nil, opening = m.opening,
			config = r.scenario.config, configOverrides = args.config },
		attackSpeed = { weaponAPS = m.weaponAPS and round(m.weaponAPS, 3), skillBaseMultiplier = m.skillBase },
		summary = summary(), warnings = arr(m.notes),
	}
	if base then
		local without = 0
		for _, p in ipairs(r.parts) do
			without = without + base[p.name].dps
		end
		res.surface = { name = surface, total = round(peak - without, 1), peakWithoutSurface = round(without, 1) }
	end
	return res
end

-- rotation_dps with the "cyclone" profile and Cyclone-specific argument and result names
function API.cyclone_dps(args)
	local stance = lower(args.stance or "both")
	local modes = ({ none = { }, blood = { "blood" }, sand = { "sand" }, both = { "blood", "sand" } })[stance]
	if not modes then
		fail("stance must be none, blood, sand or both")
	end
	local r = API.rotation_dps({
		profile = "cyclone", modes = modes, surface = args.ground, surface_chance = args.ground_chance, window_s = args.window_s,
		setup_s = args.setup_s or 1.5, setup_dps = args.setup_dps or 0, cycle_s = args.cycle_s, extra_more = args.extra_more,
		parts = {
			wave = { hits = args.wave_hits_per_target, rate_scales_with_speed = args.wave_rate_scales_with_attack_speed },
			disk = { hits = args.disk_hits_per_target, rate_scales_with_speed = args.disk_rate_scales_with_attack_speed },
		},
	})
	local none = { dps = 0, note = "not active in this stance" }
	local p = r.parts
	local rot = r.rotation
	return {
		ok = true,
		breakdown = { spin = p.spin, wave = p.wave or none, disk = p.disk or none, bleeding = p.bleed or none },
		peakWindowDps = r.peakWindowDps, rotationAverageDps = r.rotationAverageDps,
		rotation = { cycleS = rot.cycleS, setupS = rot.setupS, setupDps = rot.setupDps, enhancedChannelS = rot.windowS, plainChannelS = rot.plainS,
			bleedTailS = p.bleed and p.bleed.tailS or 0, formula = rot.formula },
		surface = r.surface, attackSpeed = r.attackSpeed, assumptions = r.assumptions, summary = r.summary, warnings = r.warnings,
	}
end

-- ====================================================================== snapshot and restore
-- Everything the mutating tools change, from PoB's own undo states. The spec and config states cover only the active
-- tree spec and config set, which are the only ones the tools change.
local function snapshotBuild()
	local s = { spec = build.spec:CreateUndoState(), items = build.itemsTab:CreateUndoState(), skills = build.skillsTab:CreateUndoState(),
		config = build.configTab:CreateUndoState(), level = build.characterLevel, auto = build.characterLevelAutoMode, active = { },
		gemCounts = copyTable(GlobalGemAssignments) } -- PoB's "too many gem groups" warning; not recounted on every recalculation
	for name, slot in pairs(build.itemsTab.slots) do
		s.active[name] = slot.active
	end
	return s
end

-- the caller recalculates; keepTree skips the slow tree restore when the passives did not change
local function restoreBuild(s, keepTree)
	if not keepTree then
		build.spec:RestoreUndoState(s.spec)
	end
	build.characterLevel, build.characterLevelAutoMode = s.level, s.auto
	build.itemsTab:RestoreUndoState(s.items)
	build.skillsTab:RestoreUndoState(s.skills)
	build.configTab:RestoreUndoState(s.config) -- also rebuilds the config mods, which depend on the level
	for name, slot in pairs(build.itemsTab.slots) do
		slot.active = s.active[name]
	end
	build.itemsTab:UpdateSockets()
	wipeTable(GlobalGemAssignments)
	for name, count in pairs(s.gemCounts) do
		GlobalGemAssignments[name] = count
	end
end

-- ====================================================================== trials
-- Calls fn(try) and restores the build afterwards. try(change, measure) applies a change with the normal tools,
-- returns the result of measure() and undoes the change, also after an error. Say with treeChanged if the change touches passives:
-- another choice on a node leaves the list of allocated nodes as it was.
local function runTrials(fn)
	recalc("trials")
	local xml = build:SaveDB("code")
	local function try(change, measure, treeChanged)
		local snap, allocated = snapshotBuild(), allocSnapshot()
		local ok, res = pcall(function()
			change()
			return measure()
		end)
		launch.promptMsg = nil
		local sameTree = true
		for id in pairs(build.spec.allocNodes) do
			sameTree = sameTree and allocated[id]
			allocated[id] = nil
		end
		restoreBuild(snap, not (treeChanged or not sameTree or next(allocated)))
		return ok, res
	end
	trialRunning = true
	local ok, res = pcall(fn, try)
	trialRunning = false
	recalc("trials restore")
	-- the order of some XML lists depends on the order of changes, so compare the parts
	local function parts(text)
		local list = { }
		for part in text:gmatch("[^\n,]+") do
			t_insert(list, part)
		end
		table.sort(list)
		return t_concat(list, "\n")
	end
	if parts(build:SaveDB("code")) ~= parts(xml) then
		API.load_build_xml({ xml = xml })
	end
	if not ok then
		error(res, 0)
	end
	return res
end

-- ====================================================================== dispatcher
-- tools that change the build: an error puts it back as it was before the call
local MUTATING = { set_character = true, alloc_nodes = true, dealloc_nodes = true, set_skills = true, equip_item = true,
	set_config = true, weapon_sets = true }

function __pob_dispatch(reqJson)
	local req, _, derr = dkjson.decode(reqJson)
	if not req then
		return dkjson.encode({ ok = false, error = "bad json: " .. tostring(derr) })
	end
	local fn = API[req.fn]
	if type(fn) ~= "function" then
		return dkjson.encode({ ok = false, error = "unknown engine function: " .. tostring(req.fn) })
	end
	evalRunning = req.fn == "eval_lua"
	local snap = MUTATING[req.fn] and main.mode == "BUILD" and build.spec and build.calcsTab and build.calcsTab.mainOutput and snapshotBuild() or nil
	local ok, res = xpcall(function()
		return fn(req.args or { })
	end, function(e)
		if type(e) == "table" then
			return e
		end
		return { msg = tostring(e), trace = debug.traceback("", 2) }
	end)
	-- an error swallowed by PoB's PCall wrappers must not leak into the next call
	if launch.promptMsg then
		local prompt = cleanPrompt(launch.promptMsg)
		launch.promptMsg = nil
		if ok then
			ok, res = false, { msg = "PoB error: " .. prompt }
		end
	end
	if not ok and snap then
		local restored, err = pcall(function()
			restoreBuild(snap)
			recalc("restore")
		end)
		launch.promptMsg = nil
		res = { msg = tostring(res.msg or res) .. (restored and "; the build was not changed"
			or ("; restoring the build failed (" .. tostring(type(err) == "table" and err.msg or err) .. "): reload it with load_build")), trace = res.trace }
	end
	local resp
	if ok then
		resp = { ok = true, result = res }
	else
		resp = { ok = false, error = res.msg or tostring(res), trace = res.trace }
	end
	local log = __pob_take_log()
	if req.log and #log > 0 then
		resp.log = log
	end
	local okEnc, encoded = pcall(dkjson.encode, resp)
	if not okEnc then
		return dkjson.encode({ ok = false, error = "cannot encode result: " .. tostring(encoded) })
	end
	return encoded
end

-- for the other files of this directory
return {
	fail = fail, arr = arr, obj = obj, lower = lower, round = round, ensureBuild = ensureBuild, warnings = warnings, getPath = getPath, trim = trim,
	nodeBrief = nodeBrief, resolveNode = resolveNode, pointsInfo = pointsInfo, summary = summary, calcPass = calcPass, passes = function() return passCount end,
	resolveGem = resolveGem, gemInstance = gemInstance, isGeneratedGroup = isGeneratedGroup, describeGroups = describeGroups, skillWarnings = skillWarnings,
	recalc = recalc, itemWarnings = itemWarnings, openRotation = openRotation, measureRotation = measureRotation, runTrials = runTrials,
}

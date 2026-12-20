-- pob_mcp data patch: fills gaps in PoB's PoE2 1.0 data (checked on v0.26.0).
-- Runs inside the engine after PoB has loaded its data. It only edits PoB's tables in memory; no PoB file is changed.
-- Every step first looks at the native data and does nothing when PoB already covers the case, so a newer PoB
-- simply makes the step disappear from the report (POB_MCP_PATCH, shown by engine_info as dataPatch).

local t_insert = table.insert
local report = { added = { }, changed = { }, skipped = { } }
POB_MCP_PATCH = report

local function skillMod(name, modType, value, flags, keywordFlags, ...)
	return { name = name, type = modType, value = value, flags = flags or 0, keywordFlags = keywordFlags or 0, ... }
end

local function has(statSet, name)
	for _, s in ipairs(statSet.stats or { }) do
		if s == name then
			return true
		end
	end
	for _, s in ipairs(statSet.constantStats or { }) do
		if s[1] == name then
			return true
		end
	end
	return false
end

-- ---------------------------------------------------------------- empty baseFlags of attack skills
-- The 1.0 export leaves baseFlags empty. PoB falls back to the skill type for "hit" and "attack" only
-- (CalcActiveSkill.createActiveSkill), so "increased Melee Damage" and "increased Area Damage" do nothing for these
-- skills. Rebuild melee / area / projectile / duration from the skill types and the stats of each stat set.
do
	local count = 0
	for _, ge in pairs(data.skills) do
		local types = ge.skillTypes
		if types and types[SkillType.Attack] and not ge.support and ge.statSets and ge.statSets[1] then
			local empty = true
			for _, statSet in ipairs(ge.statSets) do
				if next(statSet.baseFlags or { }) then
					empty = false
				end
			end
			if empty then
				for _, statSet in ipairs(ge.statSets) do
					local flags = { attack = true }
					if has(statSet, "base_is_projectile") then
						flags.projectile = true
					elseif types[SkillType.Melee] then
						flags.melee = true
					end
					if has(statSet, "is_area_damage") then
						flags.area = true
					end
					if has(statSet, "base_skill_effect_duration") then
						flags.duration = true
					end
					statSet.baseFlags = flags
				end
				count = count + 1
			end
		end
	end
	if count > 0 then
		t_insert(report.changed, string.format("baseFlags estimated for %d attack skills (Melee/Area modifiers now apply)", count))
	else
		t_insert(report.skipped, "baseFlags: every attack skill has native flags")
	end
end

-- ---------------------------------------------------------------- stat maps
-- "hits with both weapons": 1.0 uses a display stat that PoB does not map; without it a dual-wield hit counts one hand
do
	local stat = "display_skill_hits_with_both_weapons_when_dual_wielding"
	if not data.skillStatMap[stat] then
		data.skillStatMap[stat] = { { name = "SkillData", type = "LIST", value = { key = "doubleHitsWhenDualWielding", value = true }, flags = 0, keywordFlags = 0 } }
		t_insert(report.added, "stat map " .. stat .. " -> both hands hit")
	else
		t_insert(report.skipped, stat .. " is native")
	end
end

-- PoB's map of the dual-wield damage penalty also makes both weapons hit. In the game text both weapons hit only with one
-- of the display stats below; without them (Haemorrhage Explosion, Perforate Drill) the stat is only "less damage".
do
	local stat = "active_skill_damage_+%_final_while_dual_wielding"
	local function doubles(m)
		return m.name == "SkillData" and type(m.value) == "table" and m.value.key == "doubleHitsWhenDualWielding"
	end
	local map = copyTable(data.skillStatMap[stat] or { })
	for i = #map, 1, -1 do
		if doubles(map[i]) then
			table.remove(map, i)
		end
	end
	local changed = { }
	if data.skillStatMap[stat] and #map < #data.skillStatMap[stat] then
		for _, ge in pairs(data.skills) do
			for _, statSet in ipairs(ge.statSets or { }) do
				if has(statSet, stat) and not rawget(statSet.statMap, stat) and not has(statSet, "display_skill_hits_with_both_weapons_when_dual_wielding")
					and not has(statSet, "display_attack_X_hits_with_both_weapons_while_dual_wielding")
					and not has(statSet, "display_hits_X_additional_times_while_dual_wielding") then
					local own = copyTable(map)
					for _, m in ipairs(own) do
						m.source = ge.modSource
					end
					statSet.statMap[stat] = own
					t_insert(changed, ge.name .. " " .. tostring(statSet.label))
				end
			end
		end
	end
	if #changed > 0 then
		table.sort(changed)
		t_insert(report.changed, string.format("stat map %s: no double hits in %d stat sets that do not hit with both weapons (%s)",
			stat, #changed, table.concat(changed, ", ")))
	else
		t_insert(report.skipped, stat .. ": PoB does not double the hits of a stat set without a both-weapons display stat")
	end
end

-- Cyclone gains 50% of damage as the element of the ground surface it overlaps. Stat map and config options follow
-- PoB pull request #2763; the percentage itself (50) is native skill data.
do
	local stat = "twister_gain_%_elemental_damage_of_corresponding_type"
	if not data.skillStatMap[stat] then
		data.skillStatMap[stat] = {
			skillMod("DamageGainAsCold", "BASE", nil, 0, 0, { type = "Multiplier", var = "ChilledGroundBoostChance", limit = 100 }),
			skillMod("DamageGainAsFire", "BASE", nil, 0, 0, { type = "Multiplier", var = "IgnitedGroundBoostChance", limit = 100 }),
			skillMod("DamageGainAsLightning", "BASE", nil, 0, 0, { type = "Multiplier", var = "ShockedGroundBoostChance", limit = 100 }),
			div = 100,
		}
		t_insert(report.added, "stat map " .. stat .. " [PR2763]")
	else
		t_insert(report.skipped, stat .. " is native")
	end
end

-- Herald of Blood 1.0: "increased Magnitude of Bleeding you inflict" while active. PoB has the stat values, not the map.
do
	local herald = data.skills.HeraldOfBloodPlayer
	local statSet = herald and herald.statSets[1]
	local stat = "herald_of_blood_bleeding_effect_granted_+%"
	if statSet and not statSet.statMap[stat] then
		local m = skillMod("AilmentMagnitude", "INC", nil, 0, KeywordFlag.Bleed, { type = "GlobalEffect", effectType = "Buff", effectName = "Herald of Blood" })
		m.source = herald.modSource
		statSet.statMap[stat] = { m }
		t_insert(report.added, "stat map " .. stat .. " -> increased Magnitude of Bleeding")
	else
		t_insert(report.skipped, stat .. " is native or the skill is absent")
	end
end

-- ---------------------------------------------------------------- passive tree links drawn across other nodes
-- PoB paths along every link in the tree export. A link whose line (straight or arc, as PassiveTree:BuildConnector
-- draws it) runs across other nodes is a shortcut the game does not have when those nodes connect its two ends by
-- themselves (1_0: 37084-58815 across 57292, 30636, 29997). Such links are removed; other crossing links are kept
-- and listed in tree.pobMcpCrossings, so that a build using one gets a warning.
do
	local m_abs, m_sqrt, m_atan2, m_min, m_pi = math.abs, math.sqrt, math.atan2, math.min, math.pi

	local function hyp(x, y)
		return m_sqrt(x * x + y * y)
	end

	-- distance from a point to the drawn line of a link, and the line's bounding box
	local function linePath(tree, a, b, connection)
		local orbit = connection.orbit or 0
		local r, cx, cy
		if orbit ~= 0 and tree.orbitRadii[m_abs(orbit) + 1] then
			local radius = tree.orbitRadii[m_abs(orbit) + 1] * tree.scaleImage
			local dx, dy = b.x - a.x, b.y - a.y
			local dist = hyp(dx, dy)
			if dist < radius * 2 then
				local perp = m_sqrt(radius * radius - dist * dist / 4) * (orbit > 0 and 1 or -1)
				r, cx, cy = radius, a.x + dx / 2 + perp * (dy / dist), a.y + dy / 2 - perp * (dx / dist)
			end
		elseif orbit == 0 and a.g == b.g and a.o == b.o and a.o ~= 0 then
			r = tree.orbitRadii[a.o + 1] * tree.scaleImage
			cx, cy = a.group.x * tree.scaleImage, a.group.y * tree.scaleImage
		end
		if r then
			-- the shorter arc, as PoB draws it
			local start = m_atan2(a.y - cy, a.x - cx)
			local span = (m_atan2(b.y - cy, b.x - cx) - start) % (2 * m_pi)
			if span > m_pi then
				start, span = start + span, 2 * m_pi - span
			end
			return function(x, y)
				if (m_atan2(y - cy, x - cx) - start) % (2 * m_pi) <= span then
					return m_abs(hyp(x - cx, y - cy) - r)
				end
				return m_min(hyp(x - a.x, y - a.y), hyp(x - b.x, y - b.y))
			end, cx - r, cy - r, cx + r, cy + r
		end
		local vx, vy = b.x - a.x, b.y - a.y
		local len2 = vx * vx + vy * vy
		return function(x, y)
			local t = len2 > 0 and ((x - a.x) * vx + (y - a.y) * vy) / len2 or 0
			t = t < 0 and 0 or (t > 1 and 1 or t)
			return hyp(x - a.x - t * vx, y - a.y - t * vy)
		end, m_min(a.x, b.x), m_min(a.y, b.y), math.max(a.x, b.x), math.max(a.y, b.y)
	end

	local function radius(node)
		return (node.size or (node.targetSize and node.targetSize.width) or 0) / 2
	end

	local function onTree(node)
		return node.x and node.group and not node.isProxy and not node.group.isProxy and node.type ~= "OnlyImage"
			and node.type ~= "ClassStart" and not node.isFreeAllocate
	end

	local function unlink(tree, a, b)
		for _, pair in ipairs({ { a, b }, { b, a } }) do
			local node, other = pair[1], pair[2]
			for i = #(node.connections or { }), 1, -1 do
				if node.connections[i].id == other.id then
					table.remove(node.connections, i)
				end
			end
			for i = #node.linkedId, 1, -1 do
				if node.linkedId[i] == other.id then
					table.remove(node.linkedId, i)
				end
			end
		end
		for i = #tree.connectors, 1, -1 do
			local c = tree.connectors[i]
			if (c.nodeId1 == a.id and c.nodeId2 == b.id) or (c.nodeId1 == b.id and c.nodeId2 == a.id) then
				table.remove(tree.connectors, i)
			end
		end
	end

	-- true when the crossed nodes alone lead from a to b
	local function detour(tree, a, b, crossed)
		local allowed = { [b.id] = true }
		for _, id in ipairs(crossed) do
			allowed[id] = true
		end
		local seen, queue = { [a.id] = true }, { a.id }
		while #queue > 0 do
			local id = table.remove(queue)
			for _, other in ipairs(tree.nodes[id].linkedId) do
				if not (id == a.id and other == b.id) and allowed[other] and not seen[other] then
					if other == b.id then
						return true
					end
					seen[other] = true
					t_insert(queue, other)
				end
			end
		end
		return false
	end

	local function names(tree, ids)
		local out = { }
		for _, id in ipairs(ids) do
			t_insert(out, string.format("%d %s", id, tree.nodes[id].dn))
		end
		return table.concat(out, ", ")
	end

	local function fixTree(tree, version)
		-- nodes by grid cell, to test only those near a line
		local cell, grid, maxR = 500, { }, 0
		for _, node in pairs(tree.nodes) do
			if onTree(node) then
				local key = math.floor(node.x / cell) .. ":" .. math.floor(node.y / cell)
				grid[key] = grid[key] or { }
				t_insert(grid[key], node)
				maxR = math.max(maxR, radius(node))
			end
		end
		local found, pairsSeen = { }, { }
		for _, a in pairs(tree.nodes) do
			for _, connection in ipairs(a.connections or { }) do
				local b = tree.nodes[connection.id]
				local key = b and (a.id < b.id and a.id .. "-" .. b.id or b.id .. "-" .. a.id)
				if b and b ~= a and not pairsSeen[key] and onTree(a) and onTree(b) and a.ascendancyName == b.ascendancyName then
					pairsSeen[key] = true
					local dist, x1, y1, x2, y2 = linePath(tree, a, b, connection)
					local crossed = { }
					for cx = math.floor((x1 - maxR) / cell), math.floor((x2 + maxR) / cell) do
						for cy = math.floor((y1 - maxR) / cell), math.floor((y2 + maxR) / cell) do
							for _, n in ipairs(grid[cx .. ":" .. cy] or { }) do
								local rn = radius(n)
								if n ~= a and n ~= b and n.ascendancyName == a.ascendancyName and dist(n.x, n.y) < rn
									and hyp(n.x - a.x, n.y - a.y) > rn + radius(a) and hyp(n.x - b.x, n.y - b.y) > rn + radius(b) then
									t_insert(crossed, n.id)
								end
							end
						end
					end
					if #crossed > 0 then
						table.sort(crossed)
						t_insert(found, { a = a, b = b, crossed = crossed })
					end
				end
			end
		end
		local removed = { }
		tree.pobMcpCrossings = { }
		for _, f in ipairs(found) do
			local line = string.format("tree %s: link %d %s - %d %s crosses %s", version, f.a.id, f.a.dn, f.b.id, f.b.dn, names(tree, f.crossed))
			if detour(tree, f.a, f.b, f.crossed) then
				unlink(tree, f.a, f.b)
				t_insert(removed, f)
				t_insert(report.changed, line .. ", which connect its ends by themselves: link removed")
			else
				t_insert(tree.pobMcpCrossings, { a = f.a.id, b = f.b.id, crossed = f.crossed })
				t_insert(report.skipped, line .. ", which do not connect its ends: link kept, builds using it get a warning")
			end
		end
		if #found == 0 then
			t_insert(report.skipped, string.format("tree %s: no link crosses another node", version))
		end
		return removed
	end

	for version, tree in pairs(main.tree) do
		-- a spec made before the patch holds its own copy of the links
		for _, f in ipairs(fixTree(tree, version)) do
			for _, spec in ipairs(build and build.treeTab and build.treeTab.specList or { }) do
				local a, b = spec.nodes[f.a.id], spec.nodes[f.b.id]
				for _, pair in ipairs(spec.tree == tree and a and b and { { a, b }, { b, a } } or { }) do
					for i = #pair[1].linked, 1, -1 do
						if pair[1].linked[i] == pair[2] then
							table.remove(pair[1].linked, i)
						end
					end
				end
			end
		end
	end
	if not main.pobMcpLoadTree then
		main.pobMcpLoadTree = main.LoadTree
	end
	main.LoadTree = function(self, version)
		local fresh = not self.tree[version]
		local tree = main.pobMcpLoadTree(self, version)
		if fresh and tree then
			fixTree(tree, version)
		end
		return tree
	end
end

-- ---------------------------------------------------------------- config options
do
	local varList = package.loaded["Modules.ConfigOptions"]
	if type(varList) ~= "table" then
		t_insert(report.skipped, "Modules.ConfigOptions not loaded: config options not checked")
		return report
	end
	local insertAt, nativeGround
	for i, v in ipairs(varList) do
		if v.var == "channellingCycloneCheck" then
			insertAt = i + 1
		elseif v.var == "cycloneIgnitedGround" then
			nativeGround = true
		end
	end
	if nativeGround then
		t_insert(report.skipped, "Cyclone ground options are native")
	elseif insertAt then
		for _, o in ipairs({ { "Chilled", "Cold" }, { "Shocked", "Lightning" }, { "Ignited", "Fire" } }) do
			local ground, element = o[1], o[2]
			table.insert(varList, insertAt, { var = "cyclone" .. ground .. "Ground", type = "count",
				label = "Cyclone: % chance boosted by " .. ground .. " Ground:", ifSkill = "Cyclone",
				tooltip = "Cyclone gains 50% of damage as " .. element .. " while over " .. ground .. " Ground.\n100 = standing on the ground or Berek's Grip; 25-50 = The Taming.",
				apply = function(val, modList)
					modList:NewMod("Multiplier:" .. ground .. "GroundBoostChance", "BASE", val, "Config")
				end })
		end
		t_insert(report.added, "config options cycloneIgnitedGround / cycloneShockedGround / cycloneChilledGround (0-100, % chance) [PR2763]")
	end
	-- Stoicism I and II gain damage per second "up to 30%" (stat name); PoB caps the config option at 20
	for _, v in ipairs(varList) do
		if v.var == "stoicismSeconds" then
			local cap = 0
			pcall(v.apply, 100, { NewMod = function(_, name, _, value)
				if name == "Multiplier:StoicismCap" then
					cap = value
				end
			end }, { NewMod = function() end })
			if cap > 0 and cap < 30 then
				v.apply = function(val, modList)
					modList:NewMod("Condition:UsingStoicism", "FLAG", true, "Config")
					modList:NewMod("Multiplier:StoicismSeconds", "BASE", math.min(math.max(val, 0), 30), "Config")
					modList:NewMod("Multiplier:StoicismCap", "BASE", 30, "Config")
				end
				t_insert(report.changed, string.format("config stoicismSeconds: cap %d%% -> 30%% (1.0 stat 'up to 30%%')", cap))
			else
				t_insert(report.skipped, "Stoicism cap is native")
			end
		end
	end
end

return report

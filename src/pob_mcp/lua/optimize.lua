-- pob_mcp API: optimize_tree. A tree is a table node id -> choice (1-3 = Strength, Dexterity, Intelligence for attribute nodes,
-- 0 for everything else and for an attribute node left as it is). Trees are measured as overrides of the loaded
-- build, which changes only with apply = true.
local lib = ...
local fail, arr, obj, round = lib.fail, lib.arr, lib.obj, lib.round
local t_insert, t_sort = table.insert, table.sort
local m_min, m_max, m_floor, m_exp, m_log = math.min, math.max, math.floor, math.exp, math.log

local MAX_PATH = 8 -- farthest new notable, in points
local MAX_BRANCH = 9 -- largest branch removed at once
local DEFAULT_WEIGHTS = { damage = 1, Life = 0.3, TotalEHP = 0.3 }
local REPORT = { "Life", "TotalEHP", "FireResist", "ColdResist", "LightningResist", "ChaosResist", "PhysicalMaximumHitTaken", "EffectiveMovementSpeedMod" }

-- own generator, so that a seed gives the same tree everywhere
local function randomGenerator(seed)
	local state = seed % 2147483646 + 1
	return function()
		state = (state * 48271) % 2147483647
		return state / 2147483647
	end
end

local function sortedKeys(t)
	local keys = { }
	for key in pairs(t) do
		t_insert(keys, key)
	end
	t_sort(keys)
	return keys
end

local function count(t)
	local n = 0
	for _ in pairs(t) do
		n = n + 1
	end
	return n
end

local function without(tree, ids)
	local out = { }
	for id, choice in pairs(tree) do
		out[id] = choice
	end
	for _, id in ipairs(ids or { }) do
		out[id] = nil
	end
	return out
end

-- The part of the passive tree that may change: normal passives without ascendancy, weapon set, granted and choice nodes,
-- and without jewel sockets that the build does not use.
local function treeModel(forbidden)
	local spec = build.spec
	local granted = build.calcsTab.mainEnv.grantedPassives or { }
	local free, current, fixed = { }, { }, { } -- fixed: allocated nodes that must stay connected; value = weapon set
	for id, node in pairs(spec.nodes) do
		local usable = (node.type == "Normal" or node.type == "Notable" or node.type == "Keystone" or node.type == "Socket" and node.alloc)
			and not node.ascendancyName and not node.isProxy and not node.isMultipleChoice and not node.isMultipleChoiceOption
			and not node.isMultipleChoiceVariant and not node.containJewelSocket and not node.isFreeAllocate and not node.expansionJewel
		for _, unlock in ipairs(node.unlockConstraint and node.unlockConstraint.nodes or { }) do
			usable = usable and spec.nodes[unlock].alloc
		end
		if usable and not (node.alloc and (node.allocMode or 0) > 0) then
			free[id] = node
			if node.alloc then
				current[id] = 0
			end
		elseif node.alloc and not node.ascendancyName and node.type ~= "ClassStart" and not node.isFreeAllocate then
			fixed[id] = node.allocMode or 0
		end
	end
	local links, starts = { }, { }
	for id, node in pairs(spec.nodes) do
		if free[id] or fixed[id] then
			links[id] = { }
			for _, other in ipairs(node.linked) do
				if free[other.id] or fixed[other.id] then
					t_insert(links[id], other.id)
				elseif other.type == "ClassStart" and other.alloc then
					starts[id] = true
				end
			end
			t_sort(links[id])
		end
	end
	local model = { free = free, current = current, fixed = fixed, links = links, starts = sortedKeys(starts), attributes = { }, targets = { } }

	-- nodes of the tree, with the fixed ones, that the class start reaches without `removed`; weapon set nodes lead only to their own set
	function model.reached(tree, removed)
		local seen, queue = { }, { }
		for _, id in ipairs(model.starts) do
			if id ~= removed and (tree[id] or fixed[id]) then
				seen[id] = true
				t_insert(queue, id)
			end
		end
		local i = 1
		while queue[i] do
			local id = queue[i]
			local set = fixed[id] or 0
			for _, other in ipairs(links[id]) do
				if not seen[other] and other ~= removed and (tree[other] or fixed[other]) and (set == 0 or fixed[other] == set) then
					seen[other] = true
					t_insert(queue, other)
				end
			end
			i = i + 1
		end
		return seen
	end

	-- passives that a jewel allocates without a connection stay as they are
	local reached = model.reached(current)
	for id in pairs(current) do
		if not reached[id] then
			current[id], free[id] = nil, nil
		end
	end
	for id in pairs(fixed) do
		if not reached[id] then
			fixed[id] = nil
		end
	end

	for _, id in ipairs(sortedKeys(free)) do
		local node, treeNode = free[id], spec.tree.nodes[id]
		if treeNode and treeNode.isAttribute then
			-- PoB creates the three versions of an attribute node through hashOverrides
			local saved = spec.hashOverrides[id]
			model.attributes[id] = { }
			for choice = 1, 3 do
				spec:SwitchAttributeNode(id, choice)
				local version = setmetatable(copyTable(spec.hashOverrides[id], true), getmetatable(spec.hashOverrides[id]))
				version.id, version.alloc, version.allocMode = id, true, 0
				model.attributes[id][choice] = version
				if current[id] == 0 and version.dn == node.dn then
					current[id] = choice
				end
			end
			spec.hashOverrides[id] = saved
		elseif node.modKey and node.modKey ~= "" and not granted[id] and not forbidden[id] then
			t_insert(model.targets, id)
		end
	end

	-- what depends on `id`, including itself; nil if a fixed node or one of `keep` does
	function model.branch(tree, id, keep)
		local reachable, out = model.reached(tree, id), { }
		for other in pairs(fixed) do
			if not reachable[other] then
				return nil
			end
		end
		for other in pairs(tree) do
			if not reachable[other] then
				if keep[other] then
					return nil
				end
				t_insert(out, other)
			end
		end
		t_sort(out)
		return out
	end

	-- distance in points of every unallocated node, and the previous node on the way
	function model.paths(tree, maxDistance)
		local distance, previous, frontier = { }, { }, { }
		local reachable = model.reached(tree)
		for _, id in ipairs(sortedKeys(reachable)) do
			if (fixed[id] or 0) == 0 then
				distance[id] = 0
				t_insert(frontier, id)
			end
		end
		for d = 1, maxDistance do
			local new = { }
			local function visit(id, from)
				if not distance[id] and free[id] and not forbidden[id] then
					distance[id], previous[id] = d, from
					t_insert(new, id)
				end
			end
			if d == 1 then
				for _, id in ipairs(model.starts) do
					visit(id)
				end
			end
			for _, from in ipairs(frontier) do
				for _, id in ipairs(links[from]) do
					visit(id, from)
				end
			end
			frontier = new
		end
		return distance, previous
	end

	-- adds the path to `id`; new attribute nodes get the attribute of `choice`
	function model.add(tree, id, previous, choice)
		while id and not tree[id] and not fixed[id] do
			tree[id] = model.attributes[id] and choice or 0
			id = previous[id]
		end
	end

	-- the tree as an override of PoB's calculator
	function model.override(tree)
		local add, remove = { }, { }
		for id, choice in pairs(current) do
			if tree[id] ~= choice then
				remove[spec.nodes[id]] = true
			end
		end
		for id, choice in pairs(tree) do
			if current[id] ~= choice then
				add[model.attributes[id] and model.attributes[id][choice] or free[id]] = true
			end
		end
		return { addNodes = add, removeNodes = remove }
	end
	return model
end

local function applyTree(model, tree)
	local spec = build.spec
	local before = spec:CreateUndoState()
	local state = spec:CreateUndoState()
	state.hashList = { }
	for id, node in pairs(spec.allocNodes) do -- passives granted by items come back with the recalculation
		if not model.current[id] and not (node.isGrantedPassive and node.isFreeAllocate) then
			t_insert(state.hashList, id)
		end
	end
	for id in pairs(model.current) do
		if model.attributes[id] and not tree[id] then
			state.hashOverrides[id] = nil
		end
	end
	for id in pairs(tree) do
		t_insert(state.hashList, id)
	end
	spec:RestoreUndoState(state)
	for id, choice in pairs(tree) do
		if model.attributes[id] and choice > 0 and choice ~= model.current[id] then
			spec:SwitchAttributeNode(id, choice)
		end
	end
	spec:BuildAllDependsAndPaths()
	for id in pairs(tree) do
		if not spec.allocNodes[id] then
			spec:RestoreUndoState(before)
			lib.recalc("optimize_tree")
			fail("PoB did not accept the tree (node %d); nothing was changed", id)
		end
	end
	spec:AddUndoState()
	build.itemsTab:UpdateSockets()
	lib.recalc("optimize_tree")
end

function API.optimize_tree(args)
	lib.ensureBuild()
	lib.recalc("optimize_tree")
	local evaluations = tonumber(args.evaluations) or 12000
	if evaluations < 3000 or evaluations > 30000 then
		fail("evaluations must be from 3000 to 30000")
	end
	local random = randomGenerator(tonumber(args.seed) or 1)
	local weights = args.weights or DEFAULT_WEIGHTS
	local current = lib.calcPass() -- the search has no full recalculation, so FullDPS and the like are missing
	for key, weight in pairs(weights) do
		if type(weight) ~= "number" or weight < 0 then
			fail("weights.%s must be a number, 0 or more", tostring(key))
		end
		if key ~= "damage" and type(lib.getPath(current, key)) ~= "number" then
			fail("weights: '%s' is neither 'damage' nor a PoB output value that the search can calculate (FullDPS is not)", tostring(key))
		end
	end
	local stat = args.stat or "TotalDPS"
	if not args.profile and type(lib.getPath(current, stat)) ~= "number" then
		fail("stat '%s' is not a PoB output value that the search can calculate (FullDPS is not)", tostring(stat))
	end

	local function resolve(refs, what)
		local out = { }
		for _, ref in ipairs(refs or { }) do
			local node, err, shared = lib.resolveNode(ref, true)
			if not node then
				fail("%s: %s", what, err)
			end
			if shared then
				fail("%s: %d passives are named '%s'; use ids", what, shared, ref)
			end
			out[node.id] = true
		end
		return out
	end
	local required, forbidden = resolve(args.required, "required"), resolve(args.forbidden, "forbidden")
	local model = treeModel(forbidden)
	local points = lib.pointsInfo()
	local budget = tonumber(args.points) or points.availableAtLevel
	local limit = count(model.current) + budget - points.used
	if limit < 0 then
		fail("the budget of %d points (%s) is less than the %d points in weapon sets and other passives that the search keeps", budget,
			args.points and "points" or "availableAtLevel", points.used - count(model.current))
	end

	-- ------------------------------------------------------------ objective
	local floors = { }
	for _, key in ipairs({ "FireResist", "ColdResist", "LightningResist", "ChaosResist" }) do
		floors[key] = current[key]
	end
	for key, value in pairs(args.floors or { }) do
		if type(value) ~= "number" or type(lib.getPath(current, key)) ~= "number" then
			fail("floors: '%s' must be a PoB output value that the search can calculate (FullDPS is not), and its minimum a number", tostring(key))
		end
		floors[key] = value
	end
	-- relative size of all violated constraints
	local function shortfall(output)
		local sum = m_max(0, -(output.SpiritUnreserved or 0)) / 100
		for _, attribute in ipairs({ "Str", "Dex", "Int" }) do
			local need = output["Req" .. attribute] or 0
			sum = sum + m_max(0, need - (output[attribute] or 0)) / m_max(need, 1)
		end
		for key, floor in pairs(floors) do
			sum = sum + m_max(0, floor - lib.getPath(output, key)) / m_max(math.abs(floor), 10)
		end
		return sum
	end
	-- Rounded, because PoB adds modifiers in an order that differs between processes and the last digits with it.
	local function score(logDamage, output, strict)
		local sum = weights.damage and weights.damage * logDamage or 0
		for key, weight in pairs(weights) do
			if key ~= "damage" then
				sum = sum + weight * m_log(m_max(lib.getPath(output, key) or 0, 1))
			end
		end
		local short = shortfall(output)
		if short > 1e-9 then
			sum = sum - (strict and 1 + 10 * short or 0.03 + 3 * short)
		end
		return m_floor(sum * 1e7 + 0.5) / 1e7
	end

	local rotation
	if args.profile then
		local rotationArgs = { profile = args.profile, scenario = args.scenario, surface = args.surface }
		for key, value in pairs(args.rotation_args or { }) do
			rotationArgs[key] = value
		end
		rotation = lib.openRotation(rotationArgs)
	end
	-- the numbers of rotation_dps and get_stats
	local function exact(tree)
		local damage
		if rotation then
			rotation.restore()
		end
		local output = lib.calcPass(model.override(tree))
		if rotation then
			local ok, m = pcall(rotation.run, false, model.override(tree))
			damage = ok and m.average or 0 -- e.g. a tree without the passive that allows the weapons
		else
			damage = lib.getPath(output, stat) or 0
		end
		return { score = score(m_log(m_max(damage, 1)), output, true), damage = damage, output = output }
	end
	-- one pass instead of a whole rotation: attack speed and damage per hit with the share that the calibration found
	local speedShare
	local function quickParts(tree)
		local output = rotation.quick(model.override(tree))
		return m_log(m_max(output.TotalDPS or 0, 1)), m_log(m_max(output.AverageDamage or 0, 1)), output
	end
	local function quick(tree)
		if not speedShare then
			local res = exact(tree)
			return score(m_log(m_max(res.damage, 1)), res.output), res.score
		end
		local total, hit, output = quickParts(tree)
		local damage = speedShare * total + (1 - speedShare) * hit
		return score(damage, output), score(damage, output, true)
	end

	-- ------------------------------------------------------------ moves
	local firstPass = lib.passes()
	local function used()
		return lib.passes() - firstPass
	end
	local attributeChoice = 1 -- for new travel nodes: the attribute that is closest to its requirement
	local function pruned(tree, size)
		while count(tree) > size do
			local before, best = quick(tree), nil
			for _, id in ipairs(sortedKeys(tree)) do
				local branch = model.branch(tree, id, required)
				if branch and #branch <= m_min(count(tree) - size, MAX_BRANCH) then
					local loss = (before - quick(without(tree, branch))) / #branch
					if not best or loss < best.loss then
						best = { loss = loss, branch = branch }
					end
				end
			end
			if not best then
				fail("the required passives and the fixed ones do not fit into the points")
			end
			tree = without(tree, best.branch)
		end
		return tree
	end
	local function wanted(id, distance)
		return distance and distance > 0 and (distance <= 3 or model.free[id].type ~= "Normal")
	end
	-- gain of every target with its path
	local function allGains(tree)
		local distance, previous = model.paths(tree, MAX_PATH)
		local before, gains = quick(tree), { }
		for _, id in ipairs(model.targets) do
			if wanted(id, distance[id]) then
				local new = without(tree)
				model.add(new, id, previous, attributeChoice)
				gains[id] = quick(new) - before
			end
		end
		return gains
	end
	-- adds the best target per point until the points are spent; old gains only set the order, the best one is always measured again
	local function filled(tree, gains)
		tree = without(tree)
		gains = setmetatable({ }, { __index = gains })
		local before = quick(tree)
		while count(tree) < limit do
			local distance, previous = model.paths(tree, m_min(MAX_PATH, limit - count(tree)))
			local fresh, best = { }, nil
			while true do
				best = nil
				for _, id in ipairs(model.targets) do
					if wanted(id, distance[id]) and (gains[id] or 0) > 1e-5 then
						local rate = gains[id] / distance[id]
						if not best or rate > best.rate then
							best = { id = id, rate = rate }
						end
					end
				end
				if not best or fresh[best.id] then
					break
				end
				local new = without(tree)
				model.add(new, best.id, previous, attributeChoice)
				gains[best.id], fresh[best.id] = quick(new) - before, true
			end
			if not best then
				break
			end
			model.add(tree, best.id, previous, attributeChoice)
			before = quick(tree)
		end
		return tree
	end
	-- replaces the weakest branches one by one; keeps a change only if the exact score is better
	local function polished(tree, result, passLimit)
		local improved = true
		while improved and used() < passLimit do
			improved = false
			local gains, before, moves = allGains(tree), quick(tree), { }
			for _, id in ipairs(sortedKeys(tree)) do
				local branch = model.branch(tree, id, required)
				if branch and #branch <= MAX_BRANCH then
					local new = without(tree, branch)
					t_insert(moves, { loss = (before - quick(new)) / #branch, id = id, tree = new })
				end
			end
			t_sort(moves, function(a, b)
				if a.loss ~= b.loss then return a.loss < b.loss end
				return a.id < b.id
			end)
			local candidates = count(tree) < limit and { filled(tree, gains) } or { }
			for from = 1, 3 do
				for to = 1, 3 do
					for _, id in ipairs(from ~= to and sortedKeys(tree) or { }) do
						if model.attributes[id] and tree[id] == from then
							local new = without(tree)
							new[id] = to
							if quick(new) > before then
								t_insert(candidates, new)
							end
							break
						end
					end
				end
			end
			for i = 1, #candidates + 12 do
				local move = moves[i - #candidates]
				local new = candidates[i] or move and filled(move.tree, gains)
				if not new or used() >= passLimit then
					break
				end
				local res = exact(new)
				if res.score > result.score + 1e-6 then
					tree, result, improved = new, res, true
					break
				end
			end
		end
		return tree, result
	end
	local function annealed(tree, passLimit)
		local firstUsed = used()
		local current, bestScore = quick(tree)
		local bestTree = tree
		local gains, nextRefresh = nil, 0
		while used() < passLimit do
			if used() >= nextRefresh then
				gains, nextRefresh = allGains(tree), used() + 3000
			end
			local temperature = 0.01 * 0.05 ^ ((used() - firstUsed) / (passLimit - firstUsed))
			local new = without(tree)
			local ids, kind = sortedKeys(new), random()
			if kind < 0.06 then -- another attribute
				local id = ids[1 + m_floor(random() * #ids)]
				if model.attributes[id] then
					new[id] = 1 + (new[id] + m_floor(random() * 2)) % 3
				end
			else
				for _ = 1, kind < 0.6 and 1 or kind < 0.88 and 2 or 3 do
					for _ = 1, 12 do
						local id = ids[1 + m_floor(random() * #ids)]
						local branch = new[id] and model.branch(new, id, required)
						if branch and #branch <= MAX_BRANCH then
							new = without(new, branch)
							break
						end
					end
				end
				for _ = 1, 6 do
					local room = limit - count(new)
					if room <= 0 then
						break
					end
					local distance, previous = model.paths(new, m_min(MAX_PATH, room))
					local options, total = { }, 0
					for _, id in ipairs(model.targets) do
						if wanted(id, distance[id]) and (gains[id] or 0) > 0 then
							local chance = m_exp(m_min(gains[id] / distance[id] / 0.004, 6))
							total = total + chance
							t_insert(options, { id = id, chance = chance })
						end
					end
					if not options[1] then
						break
					end
					local pick = random() * total
					for i, option in ipairs(options) do
						pick = pick - option.chance
						if pick <= 0 or i == #options then
							model.add(new, option.id, previous, attributeChoice)
							break
						end
					end
				end
			end
			local value, strict = quick(new)
			if value >= current or random() < m_exp((value - current) / temperature) then
				tree, current = new, value
				if strict > bestScore then
					bestTree, bestScore = new, strict
				end
			end
		end
		return bestTree
	end
	-- share of the rotation that grows with attack speed, fitted to the exact results of small changes
	local function calibrate(tree)
		local before = exact(tree)
		local total, hit = quickParts(tree)
		if total == 0 or hit == 0 or before.damage <= 1 then
			return nil
		end
		local distance, previous = model.paths(tree, 3)
		local near = { }
		for _, id in ipairs(model.targets) do
			if wanted(id, distance[id]) then
				t_insert(near, id)
			end
		end
		local xy, xx = 0, 0
		for i = 1, m_min(#near, 24) do
			local new = without(tree)
			model.add(new, near[1 + m_floor((i - 1) * #near / m_min(#near, 24))], previous, attributeChoice)
			local damage = exact(new).damage
			local newTotal, newHit = quickParts(new)
			local x = (newTotal - total) - (newHit - hit)
			xy, xx = xy + x * (m_log(m_max(damage, 1)) - m_log(before.damage) - (newHit - hit)), xx + x * x
		end
		return xx > 1e-8 and m_max(0, m_min(1, xy / xx)) or 0.5
	end

	-- ------------------------------------------------------------ search
	local start, startResult, best, result, before, after, branches
	local ok, err = pcall(function()
		before = exact(model.current)
		if before.damage <= 0 then
			if rotation then
				rotation.run(false) -- raises the reason
			end
			fail("the build deals no damage (%s = 0)", stat)
		end
		local lowest
		for i, attribute in ipairs({ "Str", "Dex", "Int" }) do
			local need = before.output["Req" .. attribute] or 0
			local spare = need > 0 and (before.output[attribute] - need) / need or math.huge
			if not lowest or spare < lowest then
				attributeChoice, lowest = i, spare
			end
		end
		start = without(model.current)
		for _, id in ipairs(sortedKeys(forbidden)) do
			if start[id] then
				local branch = model.branch(start, id, required)
				if not branch then
					fail("forbidden: a required, weapon set or choice passive depends on node %d", id)
				end
				start = without(start, branch)
			elseif model.fixed[id] then
				fail("forbidden: node %d belongs to a weapon set or is a choice node, which the search does not change", id)
			end
		end
		for _, id in ipairs(sortedKeys(required)) do
			if not start[id] and not model.fixed[id] then
				local distance, previous = model.paths(start, 60)
				if not distance[id] then
					fail("required: node %d cannot be allocated by this search (ascendancy, unused jewel socket or no path)", id)
				end
				model.add(start, id, previous, attributeChoice)
			end
		end
		if rotation then
			speedShare = calibrate(start)
		end
		start = pruned(start, limit)
		startResult = exact(start)
		firstPass = lib.passes() -- the limit is for the search alone
		best, result = polished(start, startResult, evaluations * 0.35)
		local other = annealed(best, evaluations * 0.75)
		local otherResult = exact(other)
		-- both ends are worth a polish: annealing often leaves a better region with loose ends
		if otherResult.score > result.score then
			best, result = other, otherResult
		end
		best, result = polished(best, result, evaluations)

		-- gain of each connected group of new or dropped passives: the final tree against the final tree without that change
		branches = { }
		for _, kind in ipairs({ { best, model.current, "added" }, { model.current, best, "removed" } }) do
			local seen = { }
			for _, first in ipairs(sortedKeys(kind[1])) do
				if not kind[2][first] and not seen[first] then
					local group = { first }
					seen[first] = true
					for _, id in ipairs(group) do -- grows while it is read
						for _, other in ipairs(model.links[id]) do
							if kind[1][other] and not kind[2][other] and not seen[other] then
								seen[other] = true
								t_insert(group, other)
							end
						end
					end
					local variant = kind[3] == "added" and without(best, group) or without(best)
					if kind[3] == "removed" then
						for _, id in ipairs(group) do
							variant[id] = model.current[id]
						end
					end
					local res = exact(variant)
					local nodes = { }
					for _, id in ipairs(group) do
						t_insert(nodes, lib.nodeBrief(model.attributes[id] and kind[1][id] > 0 and model.attributes[id][kind[1][id]] or model.free[id], false))
					end
					local sign = kind[3] == "added" and 1 or -1
					t_insert(branches, { change = kind[3], points = #group, nodes = nodes,
						damagePercent = round(sign * (result.damage / m_max(res.damage, 1) - 1) * 100, 2), Life = round(sign * (result.output.Life - res.output.Life), 1),
						TotalEHP = round(sign * (result.output.TotalEHP - res.output.TotalEHP), 0) })
				end
			end
		end
	end)
	if rotation then
		rotation.restore()
	end
	if not ok then
		error(err, 0)
	end

	local function report(res, tree)
		local out = { damage = round(res.damage, 1), score = round(res.score, 4), points = points.used + count(tree) - count(model.current) }
		for _, key in ipairs(REPORT) do
			out[key] = round(res.output[key], 2)
		end
		for key in pairs(weights) do
			if key ~= "damage" then
				out[key] = round(lib.getPath(res.output, key), 2)
			end
		end
		return out
	end
	local attributes, unmet = { }, { }
	for _, id in ipairs(sortedKeys(best)) do
		if model.attributes[id] and model.current[id] and best[id] ~= model.current[id] then
			t_insert(attributes, { id = id, from = lib.trim(build.spec.nodes[id].dn), to = lib.trim(model.attributes[id][best[id]].dn) })
		end
	end
	for _, attribute in ipairs({ "Str", "Dex", "Int" }) do
		if (result.output["Req" .. attribute] or 0) > result.output[attribute] then
			t_insert(unmet, string.format("%s: have %d, need %d", attribute, result.output[attribute], result.output["Req" .. attribute]))
		end
	end
	for key, floor in pairs(floors) do
		local value = lib.getPath(result.output, key)
		if value < floor - 1e-6 then
			t_insert(unmet, string.format("%s: have %g, floor %g", key, value, floor))
		end
	end
	if (result.output.SpiritUnreserved or 0) < 0 then
		t_insert(unmet, string.format("Spirit: %g more reserved than available", -result.output.SpiritUnreserved))
	end
	local res = {
		damageIs = args.profile and "rotationAverageDps" or stat, before = report(before, model.current), after = report(result, best),
		branches = arr(branches), attributesChanged = arr(attributes), unmet = arr(unmet),
		evaluations = used(), applied = args.apply and true or false,
	}
	if count(start) ~= count(model.current) then
		res.start = report(startResult, start) -- after pruning to the points and adding or removing the demanded passives
	end
	if args.apply then
		applyTree(model, best)
		res.summary, res.warnings = lib.summary(), lib.warnings()
	end
	return res
end

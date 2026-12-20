-- For pob-cli eval_lua, after loading a stage's code. Fails on a passive tree warning (PoB drops nodes that are
-- not connected to the class start and the server names them) or if ordinary or weapon set points exceed what the
-- stage's level gives.
-- To check the order too, prepend "local route = { ... }" with ordinary node IDs in the player's order;
-- for a campaign finished early, "local budget = N" with the ordinary points earned. See progression.md.
local seen, expected = {}, {}
for id, node in pairs(build.spec.allocNodes) do
	if node.type == "ClassStart" then
		seen[id] = true
	elseif node.type ~= "AscendClassStart" and not node.ascendancyName
		and (node.allocMode or 0) == 0 and not node.isFreeAllocate then
		expected[id] = node
	end
end

local attributes, run, longest = 0, 0, 0
for step, id in ipairs(route or {}) do
	local node = expected[id]
	if not node then
		error(("Step %d: unexpected or repeated node %s"):format(step, tostring(id)), 0)
	end
	local connected = false
	for _, other in ipairs(node.linked) do
		if seen[other.id] then
			connected = true
			break
		end
	end
	if not connected then
		error(("Step %d: node %d has no earlier neighbor"):format(step, id), 0)
	end
	seen[id], expected[id] = true, nil
	if node.isAttribute then
		attributes, run = attributes + 1, run + 1
		longest = math.max(longest, run)
	else
		run = 0
	end
end
local missing = route and next(expected)
if missing then
	error(("Route omits allocated node %d"):format(missing), 0)
end

local tree = API.get_tree({ stats = false })
for _, line in ipairs(tree.warnings) do
	if line:find("^Passive tree") then
		error(line, 0)
	end
end
local p = tree.points
local limit = budget or p.availableAtLevel
if p.used > limit then
	error(("%d ordinary points used, %d available at level %d"):format(p.used, limit, p.level), 0)
end
for set = 1, 3 do
	if p["weaponSet" .. set .. "Used"] > p.weaponSetMax then
		error(("Weapon set %d uses %d points, level %d gives %d"):format(set, p["weaponSet" .. set .. "Used"], p.level, p.weaponSetMax), 0)
	end
end
return { steps = route and #route, attributes = attributes, longestAttributeRun = longest, level = p.level, points = p.used,
	pointsAtLevel = limit, weaponSetPoints = { p.weaponSet1Used, p.weaponSet2Used, p.weaponSet3Used },
	weaponSetPointsAtLevel = p.weaponSetMax }

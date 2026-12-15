-- For pob-cli eval_lua. Prepend "local route = { ... }" with ordinary node IDs
-- in the player's order. Load the matching checkpoint first. See progression.md.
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
for step, id in ipairs(route) do
	local node = expected[id]
	if not node then
		error(("Step %d: unexpected or repeated node %s"):format(step, tostring(id)))
	end
	local connected = false
	for _, other in ipairs(node.linked) do
		if seen[other.id] then
			connected = true
			break
		end
	end
	if not connected then
		error(("Step %d: node %d has no earlier neighbour"):format(step, id))
	end
	seen[id], expected[id] = true, nil
	if node.isAttribute then
		attributes, run = attributes + 1, run + 1
		longest = math.max(longest, run)
	else
		run = 0
	end
end
local missing = next(expected)
if missing then
	error(("Route omits allocated node %d"):format(missing))
end
return { steps = #route, attributes = attributes, longestAttributeRun = longest }

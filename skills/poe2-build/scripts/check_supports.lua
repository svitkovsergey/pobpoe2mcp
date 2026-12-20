-- For pob-cli eval_lua, after loading a build. Fails if an enabled skill that can be supported (ascendancy, Spirit
-- and triggered skills included) has fewer supports than `sockets` and no reason for the empty sockets.
-- Prepend `reasons` (keyed by skill name), and `sockets` if it is not 5. See calculation.md, Support order:
--   local reasons = { ["Blood of the Arena"] = "the ladder leaves it empty" }
-- Every active gem of a group is checked against the group's supports. Weapon default attacks are skipped.
local want = sockets or 5
local given = reasons or {}
local missing, skills = {}, {}
for _, group in ipairs(build.skillsTab.socketGroupList) do
	if group.enabled and not group.noSupports and group.source ~= "Default Attack" then
		local actives, count, unknown = {}, 0, nil
		for _, gem in ipairs(group.gemList) do
			local effect = gem.enabled ~= false and gem.gemData and gem.gemData.grantedEffect
			if effect and effect.support then
				count = count + 1
			elseif effect then
				actives[#actives + 1] = gem.gemData.name
			elseif gem.enabled ~= false then
				unknown = gem.nameSpec
			end
		end
		if unknown then
			missing[#missing + 1] = ("unknown gem %s"):format(tostring(unknown))
		end
		for _, active in ipairs(actives) do
			local reason = given[active]
			reason = type(reason) == "string" and reason:find("%S") and reason or nil
			skills[#skills + 1] = { skill = active, supports = count, reason = reason }
			if count < want and not reason then
				missing[#missing + 1] = ("%s %d/%d"):format(active, count, want)
			end
		end
	end
end
if missing[1] then
	error("Supports missing without a reason: " .. table.concat(missing, ", "), 0)
end
return { sockets = want, skills = skills }

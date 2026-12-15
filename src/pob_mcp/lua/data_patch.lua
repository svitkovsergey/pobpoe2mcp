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

-- Compares the explicit mods of rare and magic items with PoB's mod data. Loaded before api.lua; returns the check.
-- It reports only what is certain: lines that PoB's data does not know, and lines that could be the sum of several mods, are skipped.
local t_insert, t_concat = table.insert, table.concat
local m_min, m_max = math.min, math.max

-- "+(44-50)% of Armour" -> "+#% of armour", { { 44, 50 } }
local function parseLine(line)
	local out, ranges, pos = { }, { }, 1
	line = line:lower()
	while pos <= #line do
		local low, high, stop = line:match("^%((%-?[%d%.]+)%-(%-?[%d%.]+)%)()", pos)
		if not low then
			low, stop = line:match("^(%d+%.?%d*)()", pos)
			high = low
		end
		if low then
			t_insert(ranges, { m_min(tonumber(low), tonumber(high)), m_max(tonumber(low), tonumber(high)) })
			t_insert(out, "#")
			pos = stop
		else
			t_insert(out, line:sub(pos, pos))
			pos = pos + 1
		end
	end
	return t_concat(out), ranges
end

local index -- template -> list of { mod, line, ranges }, by the mod table of an item type
local baseTags, craftedIds
local function buildIndex()
	index, baseTags, craftedIds = { }, { }, { }
	for _, base in pairs(data.itemBases) do
		for tag in pairs(base.tags or { }) do
			baseTags[tag] = true
		end
	end
	for _, source in ipairs({ data.essences, data.emotions }) do
		for _, craft in pairs(source) do
			for itemType, mods in pairs(craft.mods) do
				craftedIds[itemType] = craftedIds[itemType] or { }
				for _, id in pairs(type(mods) == "table" and mods or { mods }) do
					craftedIds[itemType][id] = true
				end
			end
		end
	end
	for _, list in ipairs({ data.itemMods.Item, data.itemMods.Jewel, data.itemMods.Flask, data.itemMods.Charm, data.itemMods.Desecrated }) do
		index[list] = { }
		for id, mod in pairs(list) do
			if mod.type == "Prefix" or mod.type == "Suffix" then
				local entry = { id = id, mod = mod, templates = { }, ranges = { } }
				for line in t_concat(mod, "\n"):gmatch("[^\n]+") do
					local i = #entry.templates + 1
					entry.templates[i], entry.ranges[i] = parseLine(line:match("^%s*(.-)%s*$"))
					index[list][entry.templates[i]] = index[list][entry.templates[i]] or { }
					t_insert(index[list][entry.templates[i]], entry)
				end
			end
		end
	end
end

local SHIELDS = { "Buckler", "Targe", "CrestShield", "TowerShield" }
local function isCrafted(item, id)
	for _, itemType in ipairs(item.type == "Shield" and SHIELDS or { item.type, item.baseName }) do
		if craftedIds[itemType] and craftedIds[itemType][id] then
			return true
		end
	end
end

-- mods that need a tag no base has come from special crafting; PoB does not say on which bases
local function isSpecial(item, entry)
	if entry.id:find("^HandWraps") then
		return item.type == "Gloves"
	end
	local onlyDefault = true
	for i, tag in ipairs(entry.mod.weightKey) do
		if tag ~= "default" then
			onlyDefault = false
			if not baseTags[tag] and entry.mod.weightVal[i] > 0 then
				return true
			end
		end
	end
	return onlyDefault
end

return function(item)
	local problems = { }
	if (item.rarity ~= "RARE" and item.rarity ~= "MAGIC") or item.corrupted or item.sanctified or not item.affixes then
		return problems
	end
	if not index then
		buildIndex()
	end
	if not index[item.affixes] then
		return problems
	end
	local lines, onItem = { }, { }
	for _, modLine in ipairs(item.explicitModLines) do
		if item:CheckModLineVariant(modLine) then
			local text = StripEscapes(itemLib.applyRange(modLine.line, modLine.range or 0.5))
			local template, values = parseLine(text)
			for i, value in ipairs(values) do
				values[i] = item.catalyst and 0 or value[1] -- a catalyst raises the values above their tiers
			end
			t_insert(lines, { text = text, template = template, values = values })
			onItem[template] = true
		end
	end

	local level = item.itemLevel or build.characterLevel
	local each = item.rarity == "MAGIC" and 1 or item.type == "Jewel" and 2 or 3
	local limits = { }
	for kind, list in pairs({ Prefix = item.prefixes, Suffix = item.suffixes }) do
		limits[kind] = item.crafted and list.limit or each + (list.limit or 0)
	end
	for _, line in ipairs(lines) do
		line.mods = { } -- mods that can give exactly this kind of line
		local elsewhere, special = false, false
		for _, list in ipairs({ item.affixes, data.itemMods.Desecrated }) do
			for _, entry in ipairs(index[list] and index[list][line.template] or { }) do
				local complete = true -- a hybrid mod needs all its lines on the item
				for _, template in ipairs(entry.templates) do
					complete = complete and onItem[template]
				end
				local crafted = isSpecial(item, entry)
				if item:GetModSpawnWeight(entry.mod) > 0 or isCrafted(item, entry.id) or crafted then
					if complete then
						for i, template in ipairs(entry.templates) do
							if template == line.template then
								local top = { }
								for n, range in ipairs(entry.ranges[i]) do
									top[n] = range[2]
								end
								t_insert(line.mods, { entry = entry, top = top, low = entry.ranges[i][1] and entry.ranges[i][1][1] })
								break
							end
						end
						special = special or crafted
					end
				else
					elsewhere = true
				end
			end
		end
		local function fits(top)
			for i, value in ipairs(line.values) do
				if value > top[i] + 1e-6 then
					return false
				end
			end
			return true
		end
		-- the line may be a sum, such as a plain mod and two hybrids; one mod per group
		local function isSum(maxLevel)
			local total = { }
			for i = 1, #line.values do
				total[i] = 0
				for kind, limit in pairs(limits) do
					local groups, tops = { }, { }
					for _, candidate in ipairs(line.mods) do
						local mod = candidate.entry.mod
						if mod.type == kind and mod.level <= maxLevel then
							groups[mod.group] = m_max(groups[mod.group] or 0, candidate.top[i])
						end
					end
					for _, top in pairs(groups) do
						t_insert(tops, top)
					end
					table.sort(tops, function(a, b) return a > b end)
					for n = 1, m_min(limit, #tops) do
						total[i] = total[i] + tops[n]
					end
				end
			end
			return fits(total)
		end
		local lowest, smallest, highest = nil, nil, nil
		for _, candidate in ipairs(line.mods) do
			local mod = candidate.entry.mod
			if fits(candidate.top) and (not lowest or mod.level < lowest.level) then
				lowest = mod
			end
			local top = candidate.top[1] or 0
			if not highest or top > highest.top or top == highest.top and mod.level > highest.mod.level then
				highest = { mod = mod, top = top }
			end
			if line.values[1] then
				smallest = m_min(smallest or candidate.low, candidate.low)
			end
		end
		line.open = line.mods[1] and isSum(math.huge)
		if not line.mods[1] then
			if elsewhere then
				t_insert(problems, string.format("'%s' cannot roll on %s", line.text, item.baseName))
			end
		elseif not line.open then
			t_insert(problems, string.format("'%s' is above the highest tier, %s", line.text, t_concat(highest.mod, " / ")))
		elseif line.values[1] and line.values[1] < smallest - 1e-6 and not item.catalyst then
			t_insert(problems, string.format("'%s' is below the lowest tier, which starts at %g", line.text, smallest))
		elseif lowest and lowest.level > level and not special and not isSum(level) then
			t_insert(problems, string.format("'%s' needs item level %d (tier %s); %s %d", line.text, lowest.level, t_concat(lowest, " / "),
				item.itemLevel and "the item has" or "the text has no 'Item Level:' line, so the character level counts:", level))
		end
	end

	-- fewest prefixes and suffixes that explain the lines: a hybrid mod covers several lines at once
	local best
	local function assign(sums, used, groups)
		local excess = m_max(0, used.Prefix - limits.Prefix) + m_max(0, used.Suffix - limits.Suffix)
		if best and excess >= best.excess then
			return
		end
		local function explained(number)
			for i, value in ipairs(lines[number].values) do
				if sums[number] and value > sums[number][i] + 1e-6 then
					return false
				end
			end
			return sums[number] ~= nil
		end
		local number = 1
		while lines[number] and (not lines[number].open or explained(number)) do
			number = number + 1
		end
		if not lines[number] then
			best = { excess = excess, Prefix = used.Prefix, Suffix = used.Suffix }
			return
		end
		for _, choice in pairs(lines[number].choices) do
			if not groups[choice.group] then
				local new = setmetatable({ }, { __index = sums })
				for template, top in pairs(choice.tops) do
					local target = template == lines[number].template and number
					for other, line in ipairs(lines) do
						if not target and line.template == template and not explained(other) then
							target = other
						end
					end
					if target then
						new[target] = { }
						for i, value in ipairs(top) do
							new[target][i] = value + (sums[target] and sums[target][i] or 0)
						end
					end
				end
				assign(new, { Prefix = used.Prefix + (choice.kind == "Prefix" and 1 or 0), Suffix = used.Suffix + (choice.kind == "Suffix" and 1 or 0) },
					setmetatable({ [choice.group] = true }, { __index = groups }))
			end
		end
	end
	for _, line in ipairs(lines) do
		line.choices = { } -- the tiers of a mod as one, with its highest values
		for _, candidate in ipairs(line.mods) do
			local entry = candidate.entry
			local key = entry.mod.type .. entry.mod.group .. t_concat(entry.templates, "\n")
			local choice = line.choices[key] or { kind = entry.mod.type, group = entry.mod.group, tops = { } }
			line.choices[key] = choice
			for i, template in ipairs(entry.templates) do
				local top = choice.tops[template] or { }
				choice.tops[template] = top
				for n, range in ipairs(entry.ranges[i]) do
					top[n] = m_max(top[n] or 0, range[2])
				end
			end
		end
	end
	assign({ }, { Prefix = 0, Suffix = 0 }, { })
	for _, kind in ipairs({ "Prefix", "Suffix" }) do
		if best and best[kind] > limits[kind] then
			t_insert(problems, string.format("%d %ses, but the limit is %d", best[kind], kind:lower(), limits[kind]))
		end
	end
	return problems
end

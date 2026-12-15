-- pob_mcp API: compare_variants.
local lib = ...
local fail, arr, obj, lower, round = lib.fail, lib.arr, lib.obj, lib.lower, lib.round
local t_insert = table.insert

local DEFAULT_STATS = { "Life", "TotalEHP", "FireResist", "ColdResist", "LightningResist", "ChaosResist" }
local VARIANT_KEYS = { name = true, supports = true, items = true, config = true, nodes = true }

-- replaces, adds (no `replace`) or removes (no `with`) one gem of a socket group
local function changeGem(spec)
	local st = build.skillsTab
	local index = tonumber(spec.group) or build.mainSocketGroup
	local group = st.socketGroupList[index]
	if not group then
		fail("supports: there is no socket group %s (see get_skills)", tostring(spec.group))
	end
	local position = #group.gemList + 1
	if spec.replace then
		for i, gem in ipairs(group.gemList) do
			if lower(gem.nameSpec) == lower(spec.replace) then
				position = i
			end
		end
		if not group.gemList[position] then
			fail("supports: group %d has no gem '%s'", index, tostring(spec.replace))
		end
	elseif not spec.with then
		fail("supports: give 'replace', 'with' or both")
	end
	if spec.with then
		local gemData, err = lib.resolveGem(spec.with)
		if not gemData then
			fail("supports: %s", err)
		end
		group.gemList[position] = lib.gemInstance(gemData, gemData.naturalMaxLevel or 20, { })
	else
		table.remove(group.gemList, position)
	end
	st:ProcessSocketGroup(group)
end

-- applies a variant with the normal tools; returns the mod lines that PoB does not understand
local function applyVariant(variant)
	local unsupported = { }
	for key in pairs(variant) do
		if not VARIANT_KEYS[key] then
			fail("unknown key '%s' (use name, supports, items, config, nodes)", tostring(key))
		end
	end
	if variant.nodes then
		local shapeOk = type(variant.nodes) == "table"
		for key in pairs(shapeOk and variant.nodes or { }) do
			shapeOk = shapeOk and (key == "add" or key == "remove")
		end
		if not shapeOk then
			fail("nodes must be { add: [...], remove: [...] }")
		end
		for _, change in ipairs({ { "remove", API.dealloc_nodes }, { "add", API.alloc_nodes } }) do
			local nodes = variant.nodes[change[1]]
			if nodes and nodes[1] then
				local res = change[2]({ nodes = nodes })
				if not res.ok then
					fail("nodes: %s", table.concat(res.errors, "; "))
				end
			end
		end
	end
	local slots = { }
	for slot in pairs(variant.items or { }) do
		t_insert(slots, slot)
	end
	table.sort(slots) -- main hand before off hand
	for _, slot in ipairs(slots) do
		local item = variant.items[slot]
		local isText = item:find("\n") or lower(item) == "none"
		local res = API.equip_item({ slot = slot, item_text = isText and item or nil, unique = not isText and item or nil, keep_previous = true })
		for _, line in ipairs(res.unsupportedMods or { }) do
			t_insert(unsupported, line)
		end
	end
	if variant.supports then
		for _, spec in ipairs(variant.supports) do
			changeGem(spec)
		end
	end
	API.set_config({ values = variant.config or { } }) -- recalculates, also when the variant changes nothing
	return unsupported
end

function API.compare_variants(args)
	lib.ensureBuild()
	local variants, stats = args.variants, args.stats or DEFAULT_STATS
	if type(variants) ~= "table" or not variants[1] then
		fail("variants must be a non-empty list of { name, supports?, items?, config?, nodes? }")
	end
	if args.scenarios and not args.profile then
		fail("scenarios need a profile")
	end
	local scenarios = args.scenarios or { }
	local main = args.profile and (scenarios[1] or "rotation") or args.rank_stat or "TotalDPS"

	local function measure(config)
		local row = { values = { }, stats = { } }
		local output = build.calcsTab.mainOutput
		for _, key in ipairs(stats) do
			local value = lib.getPath(output, key)
			if value == nil then
				fail("stat '%s' is not a key of PoB's output (see get_stats preset=all)", tostring(key))
			end
			row.stats[key] = round(value, 2)
		end
		local warnings = lib.skillWarnings(lib.describeGroups())
		if args.profile then
			local rotation = { profile = args.profile, surface = args.surface }
			for key, value in pairs(args.rotation_args or { }) do
				rotation[key] = value
			end
			-- an option under test wins over the scenario and the uptime
			rotation.config, rotation.uptime = { }, { }
			for _, source in ipairs({ (args.rotation_args or { }).config or { }, config or { } }) do
				for var, value in pairs(source) do
					rotation.config[var] = value
				end
			end
			for var, share in pairs((args.rotation_args or { }).uptime or { }) do
				if (config or { })[var] == nil then
					rotation.uptime[var] = share
				end
			end
			for i = 1, math.max(#scenarios, 1) do
				rotation.scenario = scenarios[i]
				local res = lib.measureRotation(rotation)
				row.values[scenarios[i] or main] = round(res.average, 1)
				for _, line in ipairs(res.notes) do
					t_insert(warnings, line)
				end
			end
		else
			local value = lib.getPath(output, main)
			if type(value) ~= "number" then
				fail("rank_stat '%s' is not a number in PoB's output (see get_stats preset=all)", tostring(main))
			end
			row.values[main] = round(value, 1)
			for _, line in ipairs(lib.warnings()) do
				t_insert(warnings, line)
			end
		end
		for _, line in ipairs(lib.itemWarnings()) do
			t_insert(warnings, line)
		end
		row.warnings = warnings
		return row
	end

	return lib.runTrials(function(try)
		local base = measure()
		local known = { }
		local function newWarnings(row)
			local out = { }
			for _, line in ipairs(row.warnings) do
				if not known[line] then
					known[line] = true
					t_insert(out, line)
				end
			end
			return arr(out)
		end
		base.warnings = newWarnings(base)
		local baseLines = known

		local rows, failed = { }, { }
		for i, variant in ipairs(variants) do
			local name = type(variant) == "table" and variant.name or "variant " .. i
			local unsupported
			local ok, row = try(function()
				if type(variant) ~= "table" then
					fail("a variant must be an object")
				end
				unsupported = applyVariant(variant)
			end, function()
				return measure(variant.config)
			end, type(variant) == "table" and variant.nodes)
			if ok then
				known = setmetatable({ }, { __index = baseLines })
				row.name, row.warnings, row.changePercent = name, newWarnings(row), { }
				if unsupported[1] then
					row.unsupportedMods = unsupported
				end
				for key, value in pairs(row.values) do
					row.changePercent[key] = base.values[key] ~= 0 and round((value / base.values[key] - 1) * 100, 2) or nil
				end
				t_insert(rows, row)
			else
				t_insert(failed, { name = name, error = type(row) == "table" and row.msg or tostring(row) })
			end
		end
		table.sort(rows, function(a, b)
			if a.values[main] ~= b.values[main] then return a.values[main] > b.values[main] end
			return a.name < b.name
		end)
		return { base = base, variants = arr(rows), failed = arr(failed), rankedBy = main }
	end)
end

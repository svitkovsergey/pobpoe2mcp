-- pob_mcp bootstrap: runs inside the engine child process with cwd = PoB directory.
-- Loads the stock HeadlessWrapper.lua (unmodified) but patches the SimpleGraphic
-- stubs right after they are defined, so PoB never blocks on stdin, never prints
-- to stdout and never writes into its own directory.
--
-- Globals provided by the host before this chunk runs:
--   POB_MCP = { pobDir = "...", userDir = "...", sources = { ["api.lua"] = "<text>", ["cyclone.json"] = "<text>", ... } }

local cfg = POB_MCP
arg = arg or { }

-- ---------------------------------------------------------------- logging
local logLines = { }
local function log(s)
	logLines[#logLines + 1] = tostring(s)
	if #logLines > 400 then
		table.remove(logLines, 1)
	end
end
function __pob_take_log()
	local out = logLines
	logLines = { }
	return out
end
print = function(...)
	local t = { }
	for i = 1, select("#", ...) do
		t[i] = tostring((select(i, ...)))
	end
	log(table.concat(t, "\t"))
end

-- HeadlessWrapper calls io.read("*l") when startup fails; turn that into an error.
local realRead = io.read
io.read = function()
	local msg = __mainObject__ and __mainObject__.promptMsg or "io.read() called in headless mode"
	error("PoB startup prompt: " .. tostring(msg), 0)
end

-- ---------------------------------------------------------------- stub patches
local function patchStubs()
	local clock = os.clock
	function GetTime()
		return math.floor(clock() * 1000)
	end
	function GetScriptPath()
		return cfg.pobDir
	end
	function GetRuntimePath()
		return cfg.pobDir
	end
	function GetUserPath()
		return cfg.userDir
	end
	function GetWorkDir()
		return cfg.pobDir
	end
	function ConPrintf(fmt, ...)
		local ok, s = pcall(string.format, fmt, ...)
		log(ok and s or tostring(fmt))
	end
	function ConPrintTable() end
	-- never spawn sub-scripts (update check, downloads, OAuth) in headless mode
	function LaunchSubScript() return nil end
	function SpawnProcess() end
	function OpenURL() end
	function Restart() end
	function Exit() end
	function MakeDir() return true end
	function RemoveDir() end
	function Copy() end
	function Paste() return nil end
end

local realDofile = dofile
dofile = function(name)
	local res = { realDofile(name) }
	if name == "_SimpleGraphic.def.lua" then
		patchStubs()
	end
	return unpack(res)
end

realDofile("HeadlessWrapper.lua")

dofile = realDofile
io.read = realRead

local launch = __mainObject__
if not launch or not launch.main then
	error("PoB main object missing after HeadlessWrapper")
end
if launch.promptMsg then
	error("PoB startup error: " .. tostring(launch.promptMsg), 0)
end
if not build then
	error("PoB build mode missing after HeadlessWrapper")
end

-- keep any accidental save outside of the PoB directory
main.userPath = cfg.userDir .. "/"
main.defaultBuildPath = cfg.userDir .. "/Builds/"
main.buildPath = main.defaultBuildPath
-- never let Shutdown/Options write Settings.xml
main.SaveSettings = function() end

-- finish the background item DB coroutine (uniques/rares) so searches work
local guard = 0
while main.onFrameFuncs and main.onFrameFuncs["LoadItems"] and guard < 100000 do
	runCallback("OnFrame")
	guard = guard + 1
end
if launch.promptMsg then
	error("PoB error while loading item DBs: " .. tostring(launch.promptMsg), 0)
end

local function runOwn(name, ...)
	local chunk, err = loadstring(cfg.sources[name], "@pob_mcp/" .. name)
	if not chunk then
		error("cannot load " .. name .. ": " .. tostring(err), 0)
	end
	return chunk(...)
end

-- fills gaps of PoB's data in memory only; each step checks the native data first
if os.getenv("POB_MCP_NO_PATCH") ~= "1" then
	runOwn("data_patch.lua")
end

local lib = runOwn("api.lua", runOwn("item_check.lua"))
runOwn("compare.lua", lib)
runOwn("optimize.lua", lib)
return "ok"

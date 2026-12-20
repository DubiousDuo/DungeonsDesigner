-- LoadProbe: a test mod. Between the moment a mission is started (TryStartMissionSelection) and the moment it ends
-- (MulticastMissionFinished) or the player logs out, it writes down the FIRST call of every function it hooks, in order,
-- to loads.txt beside enabled.txt: its place in the order, the seconds since the start, and the object it ran on.
-- It hooks every function of the game's own native module (/Script/Dungeons.*) and of the Blueprints whose path says
-- they deal with game modes, missions, levels, ambience, music, rewards, chests, cinematics or lighting. Functions that
-- run every frame are skipped by name. Nothing in the game is changed.
-- Hooks only: no key binds, no loops, no timers. Needs about 10 seconds longer to start the game.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")
local out = io.open(folder .. "loads.txt", "a")

local active, started, order, MAX_LINES = false, 0, 0, 20000
local seen = {}

local function write(text)
    if out then out:write(text, "\n"); out:flush() end
end

local SKIP_NAME = { "Tick", "Paint", "OnPaint", "NativePaint", "GetCursor", "OnMouseMove", "Receive.*Tick", "UpdateWidget",
                    "^Get[A-Z]", "^Is[A-Z]", "^Has[A-Z]", "^K2_Get", "^BP_Get", "^ExecuteUbergraph" }
local function skipName(name)
    for _, pattern in ipairs(SKIP_NAME) do
        if name:find(pattern) then return true end
    end
    return false
end

local KEEP_BLUEPRINT = { "/GameModes/", "[Mm]ission", "[Ll]evel", "[Ll]ovika", "[Aa]mbience", "[Mm]usic", "[Rr]eward", "[Cc]hest",
                         "[Cc]inematic", "[Ii]ntro", "[Ll]ight", "[Ss]ky", "[Aa]udioManager", "[Ll]oot" }
local function keepBlueprint(path)
    for _, pattern in ipairs(KEEP_BLUEPRINT) do
        if path:find(pattern) then return true end
    end
    return false
end

local function run(path)
    if not active then return end
    if seen[path] then return end
    seen[path] = true
    order = order + 1
    if order > MAX_LINES then return end
    write(string.format("%5d  %6.2f  %s", order, os.clock() - started, path))
end

local hooked, tried = 0, 0
ForEachUObject(function(object)
    local ok = pcall(function()
        if not object:IsA("/Script/CoreUObject.Function") then return end
        local full = object:GetFullName()
        local path = full:match("^Function (.+)$")
        if not path or path:find("Default__", 1, true) then return end
        local class, name = path:match("^(.-):(.+)$")
        if not name or skipName(name) then return end
        local wanted = path:find("^/Script/Dungeons%.") or (path:find("^/Game/") and keepBlueprint(path))
        if not wanted then return end
        tried = tried + 1
        local registered = pcall(RegisterHook, path, function() run(path) end)
        if registered then hooked = hooked + 1 end
    end)
end)

local function begin()
    if active then return end
    active, started, order, seen = true, os.clock(), 0, {}
    write("---- a mission is being started " .. os.date("%H:%M:%S") .. " ----")
end
local function finish(why)
    if not active then return end
    active = false
    write("---- " .. why .. ": " .. order .. " different functions ran ----")
end
RegisterHook("/Script/Dungeons.MissionSelectorComponent:TryStartMissionSelection", function() begin() end)
RegisterHook("/Script/Dungeons.MissionProgressHandler:MulticastMissionFinished", function() finish("the mission ended") end)
RegisterHook("/Script/Dungeons.MissionSelectorComponent:HandleLogout", function() finish("the player left") end)
write("LoadProbe ready " .. os.date("%H:%M:%S") .. ": " .. hooked .. " of " .. tried .. " functions hooked")

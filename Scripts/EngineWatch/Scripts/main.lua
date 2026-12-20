-- EngineWatch: a test mod. It writes down when the game's own engine objects come into being (the engine, the
-- viewport, the game instance, each world, the game mode, the player controller, the local player), so we can see
-- how early UE4SS can be loaded and still find them. It also writes down when the game's own tick first runs this mod.
-- Hooks only: no key binds, no loops, no timers. Nothing in the game is changed.
--
-- Each launch adds a block to timeline.txt beside enabled.txt. Every line starts with the clock time (the same clock
-- as loader.log), then the seconds since this mod started.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local started = os.time()

local function say(text)
    local now = os.time()
    local line = string.format("%s  +%3ds  %s", os.date("%H:%M:%S", now), now - started, text)
    print("[EngineWatch] " .. line .. "\n")
    local file = io.open(folder .. "timeline.txt", "a")
    if file then
        file:write(line, "\n")
        file:close()
    end
end

-- class path, what to call it, how many sightings to write down
local WATCH = {
    { "/Script/Engine.GameEngine", "game engine", 1 },
    { "/Script/Engine.GameViewportClient", "viewport", 1 },
    { "/Script/Engine.GameInstance", "game instance", 1 },
    { "/Script/Engine.World", "world", 12 },
    { "/Script/Engine.GameModeBase", "game mode", 3 },
    { "/Script/Engine.PlayerController", "player controller", 2 },
    { "/Script/Engine.LocalPlayer", "local player", 1 },
}

local function nameOf(object)
    local ok, text = pcall(function() return object:GetFullName() end)
    return ok and tostring(text) or "?"
end

local function isDefault(name)
    return name:find("Default__", 1, true) ~= nil
end

local file = io.open(folder .. "timeline.txt", "a")
if file then
    file:write("\n=== launch ", os.date("%Y-%m-%d %H:%M:%S", started), "\n")
    file:close()
end
say("this mod started")

-- what is already there when the mod starts
for _, watched in ipairs(WATCH) do
    local short = watched[1]:match("%.([^.]+)$")
    local ok, found = pcall(FindFirstOf, short)
    if ok and found and found.IsValid and found:IsValid() and not isDefault(nameOf(found)) then
        say("already there when the mod started: " .. watched[2] .. " (" .. nameOf(found) .. ")")
    else
        say("not there yet when the mod started: " .. watched[2])
    end
end

-- the first time the game's own tick runs something for this mod
ExecuteInGameThread(function()
    say("the game's tick ran this mod for the first time")
end)

-- each one coming into being from now on
for _, watched in ipairs(WATCH) do
    local seen = 0
    local ok, problem = pcall(NotifyOnNewObject, watched[1], function(object)
        local name = nameOf(object)
        if isDefault(name) then return end
        seen = seen + 1
        if seen <= watched[3] then
            say("new " .. watched[2] .. " #" .. seen .. ": " .. name)
        end
    end)
    if not ok then say("could not watch " .. watched[2] .. ": " .. tostring(problem)) end
end

-- a character being placed in the world
local restarts = 0
local ok, problem = pcall(RegisterHook, "/Script/Engine.PlayerController:ClientRestart", function()
    restarts = restarts + 1
    if restarts <= 3 then say("player controller restart #" .. restarts .. " (a character is placed)") end
end)
if not ok then say("could not hook ClientRestart: " .. tostring(problem)) end

say("watching")

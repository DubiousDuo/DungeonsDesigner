-- FailProbe: a test mod. When a mission is started (TryStartMissionSelection) it writes down, in order, every call of
-- the game's mission, level-building and travel functions it hooks, to calls.txt beside enabled.txt, so we can see
-- the last step before the game sends the player back to camp. Nothing in the game is changed.
-- Hooks only: no key binds, no loops, no timers. Getters and per-frame functions are skipped.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")
local out = io.open(folder .. "calls.txt", "a")
local active, written, LIMIT = false, 0, 1500

local function write(text)
    if not out then return end
    out:write(os.date("%H:%M:%S "), text, "\n")
    out:flush()
end

local CLASSES = {
    "MissionSelectorComponent", "MissionProgressHandler", "DungeonsGameInstance", "LovikaLevelActor",
    "LovikaGeneratorBuilder", "LovikaBaseBuilder", "LovikaObjectgroupBuilder", "LovikaObjectgroupLevelActor",
    "DungeonsLevelStreamingDynamic", "DungeonsLevelScriptActor", "LovikaLobbyActor", "CinematicSequence",
    "LevelSettingsUtil", "MissionQuery",
}
local SKIP = { "^Get", "^Is", "^Has", "^Can", "^Tick", "^Update", "^Receive", "^K2_", "^Set", "^On[A-Z].*Changed" }

local seen = {}
local function skipped(name)
    for _, pattern in ipairs(SKIP) do
        if name:find(pattern) then return true end
    end
    return false
end

local hooked, failed = 0, 0
for _, class in ipairs(CLASSES) do
    local path = "/Script/Dungeons." .. class
    local ok, object = pcall(StaticFindObject, path)
    if ok and object and object:IsValid() then
        local fine = pcall(function()
            object:ForEachFunction(function(fn)
                local name = fn:GetFName():ToString()
                if skipped(name) then return end
                local full = path .. ":" .. name
                local registered = pcall(RegisterHook, full, function(context, ...)
                    if name == "TryStartMissionSelection" then
                        active = true
                        write("---- a mission is being started ----")
                    end
                    if not active or written >= LIMIT then return end
                    seen[full] = (seen[full] or 0) + 1
                    if seen[full] <= 4 then
                        written = written + 1
                        write(class .. ":" .. name .. (seen[full] > 1 and (" (#" .. seen[full] .. ")") or ""))
                    end
                end)
                if registered then hooked = hooked + 1 else failed = failed + 1 end
            end)
        end)
        if not fine then write("could not list the functions of " .. class) end
    else
        write("class not found: " .. class)
    end
end
-- which worlds the game makes after a mission starts (a dungeon level, or the camp again), and the players' controllers
for _, class in ipairs({ "/Script/Engine.World", "/Script/Engine.GameModeBase", "/Script/Engine.PlayerController" }) do
    pcall(NotifyOnNewObject, class, function(object)
        if not active or written >= LIMIT then return end
        local ok, name = pcall(function() return object:GetFullName() end)
        if ok and not tostring(name):find("Default__", 1, true) then
            written = written + 1
            write("new object: " .. tostring(name))
        end
    end)
end
-- Lovika level actors: their getters too (these are few)
for _, class in ipairs({ "LovikaLevelActor", "LovikaLobbyActor" }) do
    local path = "/Script/Dungeons." .. class
    local ok, object = pcall(StaticFindObject, path)
    if ok and object and object:IsValid() then
        pcall(function()
            object:ForEachFunction(function(fn)
                local name = fn:GetFName():ToString()
                if name:find("^Get") and not seen[path .. ":" .. name] then
                    seen[path .. ":" .. name] = 0
                    pcall(RegisterHook, path .. ":" .. name, function()
                        if not active or written >= LIMIT then return end
                        seen[path .. ":" .. name] = seen[path .. ":" .. name] + 1
                        if seen[path .. ":" .. name] <= 3 then written = written + 1; write(class .. ":" .. name) end
                    end)
                end
            end)
        end)
    end
end
write("FailProbe ready: " .. hooked .. " functions hooked, " .. failed .. " could not be")

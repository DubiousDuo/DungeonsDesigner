-- LevelProbe: a test mod. It logs each step of starting a mission to UE4SS.log, and can swap one mission for
-- another. swap.txt (beside enabled.txt) holds "from=to" as mission numbers (the game's ELevelNames), for example
-- 2=3 starts Pumpkin Pastures when Creeper Woods is picked. With no swap.txt it only logs.
-- Hooks only: no key binds, no loops.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function say(text) print("[LevelProbe] " .. text .. "\n") end

local function swap()
    local file = io.open(folder .. "swap.txt", "r")
    if not file then return nil end
    local text = file:read("*a")
    file:close()
    local from, to = text:match("^%s*(%d+)%s*=%s*(%d+)")
    return tonumber(from), tonumber(to)
end

local function change(step, struct, field)
    local from, to = swap()
    if from and struct[field] == from then
        struct[field] = to
        say(step .. ": changed mission " .. from .. " to " .. tostring(struct[field]))
    end
end

local function missionState(state)
    local d = state.MissionDifficulty
    return string.format("mission %s, difficulty %s, threat %s, seed %s",
        tostring(d.mission), tostring(d.difficulty), tostring(d.threatLevel), tostring(state.Seed))
end

local function levelSettings(step, param)
    local settings = param:get()
    say(step .. ": file '" .. settings.levelFilename:ToString() .. "', " .. missionState(settings.MissionState))
end

local function hook(name, work)
    local step = name:match(":(.+)$")
    local ok, problem = pcall(RegisterHook, name, function(_, ...)
        local fine, trouble = pcall(work, step, ...)
        if not fine then say(step .. " failed: " .. tostring(trouble)) end
    end)
    say((ok and "watching " or "could not watch ") .. step .. (ok and "" or ": " .. tostring(problem)))
end

local selector = "/Script/Dungeons.MissionSelectorComponent:"

hook(selector .. "TryStartMissionSelection", function(step, _, selection)
    local s = selection:get()
    say(string.format("%s: mission %s, difficulty %s, threat %s",
        step, tostring(s.levelName), tostring(s.difficulty), tostring(s.threatLevel)))
    change(step, s, "levelName")
end)
hook(selector .. "ServerRequestLevel", function(step, _, request)
    local state = request:get().State
    say(step .. ": " .. missionState(state))
    change(step, state.MissionDifficulty, "mission")
end)
hook(selector .. "ClientLevelRequested", function(step, request) say(step .. ": " .. missionState(request:get().State)) end)
hook(selector .. "TravelToMission", function(step) say(step) end)
hook(selector .. "ClientLevelStarting", levelSettings)
hook("/Script/Dungeons.DungeonsGameInstance:BeginLoadingScreenWithTravel", levelSettings)

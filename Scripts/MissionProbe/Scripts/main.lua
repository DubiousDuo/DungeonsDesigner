-- MissionProbe: a test mod. When Creeper Woods is picked, its name in the game's mission list is changed to
-- "designer_realm" just long enough for the game to ask for a level file of that name, then put back. The mission
-- number never changes, so everything else should still be Creeper Woods.
-- Hooks only: no key binds, no loops.

local NUMBER, REAL_NAME, OWN_NAME = 2, "creeperwoods", "designer_realm"

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function say(text)
    print("[MissionProbe] " .. text .. "\n")
    local file = io.open(folder .. "results.txt", "a")
    if file then
        file:write(text, "\n")
        file:close()
    end
end

local renamed = false

local function rename(name)
    local list = StaticFindObject("/Script/Dungeons.ELevelNames")
    local index, at = 0, nil
    list:ForEachName(function(_, value)
        if value == NUMBER then at = index end
        index = index + 1
    end)
    if not at then return say("mission " .. NUMBER .. " is not in the list") end
    list:EditNameAt(at, "ELevelNames::" .. name)
    renamed = name ~= REAL_NAME
    say("mission " .. NUMBER .. " is now '" .. list:GetNameByValue(NUMBER):ToString() .. "'")
end

local function hook(name, work)
    local ok, problem = pcall(RegisterHook, name, function(_, ...)
        local fine, trouble = pcall(work, ...)
        if not fine then say(name .. " failed: " .. tostring(trouble)) end
    end)
    if not ok then say("could not hook " .. name .. ": " .. tostring(problem)) end
end

hook("/Script/Dungeons.MissionSelectorComponent:TryStartMissionSelection", function(_, selection)
    local picked = selection:get().levelName
    say("picked mission " .. tostring(picked))
    if picked == NUMBER then
        rename(OWN_NAME)
    elseif renamed then
        rename(REAL_NAME)
    end
end)

hook("/Script/Dungeons.MissionSelectorComponent:ClientLevelStarting", function(settings)
    local loading = settings:get()
    say("loading: file '" .. loading.levelFilename:ToString() .. "', mission "
        .. tostring(loading.MissionState.MissionDifficulty.mission))
    if renamed then rename(REAL_NAME) end
end)

hook("/Script/Dungeons.MissionProgressHandler:MulticastMissionFinished", function(summary)
    if renamed then rename(REAL_NAME) end
    say("finished: mission " .. tostring(summary:get().LevelSettings.MissionState.MissionDifficulty.mission))
end)

say("ready")

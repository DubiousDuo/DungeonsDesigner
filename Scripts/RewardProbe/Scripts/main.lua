-- RewardProbe: a test mod. When Creeper Woods is picked, one of the daily trial definitions the game is holding is
-- lent to it and rewritten: every reward becomes a unique melee weapon, and player speed, if the trial sets it,
-- becomes 1.5. Only the copy in memory changes. What it did is written to results.txt beside enabled.txt.
-- Hooks only: no key binds, no loops.

local MISSION = 2

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function say(text)
    print("[RewardProbe] " .. text .. "\n")
    local file = io.open(folder .. "results.txt", "a")
    if file then
        file:write(text, "\n")
        file:close()
    end
end

local function eachPair(map, work)
    map.pairs:ForEach(function(_, entry) work(entry:get()) end)
end

local function described(trial)
    local parts = {}
    trial.rewards:ForEach(function(_, reward)
        eachPair(reward:get(), function(pair) parts[#parts + 1] = pair.Key:ToString() .. "=" .. pair.Value:ToString() end)
    end)
    eachPair(trial.Modifiers, function(pair) parts[#parts + 1] = pair.Key:ToString() .. "=" .. pair.Value:ToString() end)
    return table.concat(parts, ", ")
end

local function rewrite(trial)
    trial.Level = MISSION
    local wanted = { rarity = "UNIQUE", type = "MELEE" }
    trial.rewards:ForEach(function(_, reward)
        eachPair(reward:get(), function(pair)
            local new = wanted[pair.Key:ToString()]
            if new then pair.Value = new end
        end)
    end)
    eachPair(trial.Modifiers, function(pair)
        if pair.Key:ToString() == "PlayerSpeed" then pair.Value = "1.5" end
    end)
end

-- The trial that already belongs to our mission, else one that sets player speed (so it can be seen), else the first.
local function choose(pack)
    local best, score = nil, 0
    pack.trialDefs:ForEach(function(_, entry)
        local trial = entry:get()
        local value = trial.Level == MISSION and 3 or 1
        if value == 1 then
            eachPair(trial.Modifiers, function(pair)
                if pair.Key:ToString() == "PlayerSpeed" then value = 2 end
            end)
        end
        if value > score then best, score = trial, value end
    end)
    return best
end

local function lend()
    -- the Designer's own script sets the reward and modifiers when it has settings for the map: leave it to that
    local designer = io.open(folder .. "../DesignerMaps/trial.txt", "r")
    if designer then
        designer:close()
        return say("DesignerMaps has settings for the map: not lending")
    end
    for _, holder in ipairs({ { "GameBP", "mTrialDefs" }, { "TrialsProvider", "CachedTrialDefs" } }) do
        local fine, trouble = pcall(function()
            local found = FindFirstOf(holder[1])
            if not (found and found:IsValid()) then return say(holder[1] .. ": not found") end
            local trial = choose(found[holder[2]])
            if not trial then return say(holder[1] .. ": the game holds no trials") end
            say(holder[1] .. " before: " .. described(trial))
            rewrite(trial)
            say(holder[1] .. " after: mission " .. tostring(trial.Level) .. ", " .. described(trial))
        end)
        if not fine then say(holder[1] .. " failed: " .. tostring(trouble)) end
    end
end

local function hook(name, work)
    local ok, problem = pcall(RegisterHook, name, function(_, ...)
        local fine, trouble = pcall(work, ...)
        if not fine then say(name .. " failed: " .. tostring(trouble)) end
    end)
    if not ok then say("could not hook " .. name .. ": " .. tostring(problem)) end
end

hook("/Script/Dungeons.MissionSelectorComponent:TryStartMissionSelection", function(_, selection)
    if selection:get().levelName == MISSION then lend() end
end)

hook("/Script/Dungeons.MissionSelectorComponent:ClientLevelStarting", function() say("level starting") end)

hook("/Script/Dungeons.MissionProgressHandler:MulticastMissionFinished", function(summary)
    local finished = summary:get()
    say("finished: trial '" .. finished.trialIdOrBlank:ToString() .. "'")
end)

say("ready")

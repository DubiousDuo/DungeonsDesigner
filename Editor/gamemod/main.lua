-- DesignerMaps: installed by Dungeons Designer. swap.txt (beside enabled.txt) holds "number=name": a mission's number
-- in the game's list, and the name your own level is packed under. When that mission is picked, its name in the list
-- is changed to yours for as long as the game takes to ask for the level file, then put back. The number never
-- changes, so the mission's rewards, cinematic and speech stay, and its level file is left alone.
-- trial.txt (optional, same place) holds "key=value" lines that set the map's reward and modifiers by lending the game
-- one of its daily trial definitions (in memory only): rarity, type, and the modifiers in MODIFIER_KEYS below.
-- What happens is written to log.txt beside it. Hooks only: no key binds, no loops.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function say(text)
    print("[DesignerMaps] " .. text .. "\n")
    local file = io.open(folder .. "log.txt", "a")
    if file then
        file:write(os.date("%H:%M:%S "), text, "\n")
        file:close()
    end
end

local function wanted()
    local file = io.open(folder .. "swap.txt", "r")
    if not file then return nil end
    local text = file:read("*a")
    file:close()
    local number, name = text:match("^%s*(%d+)%s*=%s*([%w_]+)")
    return tonumber(number), name
end

local function rename(number, name)
    local list = StaticFindObject("/Script/Dungeons.ELevelNames")
    local index, at = 0, nil
    list:ForEachName(function(_, value)
        if value == number then at = index end
        index = index + 1
    end)
    if not at and number >= 200 then                 -- a number of our own: the list gets it once
        list:InsertIntoNames("ELevelNames::designer_slot_" .. number, number, index, false)
        at = index
    end
    if not at then error("mission " .. number .. " is not in the game's list") end
    local before = list:GetNameByValue(number):ToString()
    list:EditNameAt(at, name)
    return before
end

-- ---- the map's reward and modifiers ------------------------------------------------------------------------
-- The game holds its daily trials as definitions with a reward and modifiers. One is lent to the mission, and the
-- values asked for are written over the ones it has. A value the chosen trial does not have cannot be added.
local REWARD_KEYS = { rarity = "rarity", type = "type" }
local MODIFIER_KEYS = {
    speed = "PlayerSpeed", damage = "PlayerDamage", health = "PlayerHealth", mob_speed = "MobSpeed",
    emerald_health = "EmeraldHealthAdd", lives = "StartupLives",
    player_enchant = "PlayerEnchantment", mob_enchant = "MobEnchantment",
    replace_melee = "ReplaceMeleeMobs", replace_ranged = "ReplaceRangedMobs",
}

local function trialWanted()
    local file = io.open(folder .. "trial.txt", "r")
    if not file then return nil end
    local list, any = {}, false
    for line in file:lines() do
        local key, value = line:match("^%s*([%w_]+)%s*=%s*(.-)%s*$")
        if key and value ~= "" and (REWARD_KEYS[key] or MODIFIER_KEYS[key]) then list[key], any = value, true end
    end
    file:close()
    return any and list or nil
end

local function eachPair(map, work)
    map.pairs:ForEach(function(_, entry) work(entry:get()) end)
end

local function keysOf(trial)
    local have = {}
    trial.rewards:ForEach(function(_, reward)
        eachPair(reward:get(), function(pair) have[pair.Key:ToString()] = true end)
    end)
    eachPair(trial.Modifiers, function(pair) have[pair.Key:ToString()] = true end)
    return have
end

local function choose(pack, number, list)
    local best, score = nil, -1
    pack.trialDefs:ForEach(function(_, entry)
        local trial, have = entry:get(), keysOf(entry:get())
        local value = trial.Level == number and 1 or 0
        for key in pairs(list) do
            if have[REWARD_KEYS[key] or MODIFIER_KEYS[key]] then value = value + 10 end
        end
        if value > score then best, score = trial, value end
    end)
    return best
end

local function rewrite(trial, number, list)
    trial.Level = number
    local wrote = {}
    trial.rewards:ForEach(function(_, reward)
        eachPair(reward:get(), function(pair)
            for key, name in pairs(REWARD_KEYS) do
                if pair.Key:ToString() == name and list[key] then pair.Value = list[key]; wrote[key] = true end
            end
        end)
    end)
    eachPair(trial.Modifiers, function(pair)
        for key, name in pairs(MODIFIER_KEYS) do
            if pair.Key:ToString() == name and list[key] then pair.Value = list[key]; wrote[key] = true end
        end
    end)
    for key, value in pairs(list) do
        say(key .. " = " .. value .. (wrote[key] and "" or "  (NOT SET: the lent trial has no such entry)"))
    end
end

local function lend(number)
    local list = trialWanted()
    if not list then return end
    for _, holder in ipairs({ { "GameBP", "mTrialDefs" }, { "TrialsProvider", "CachedTrialDefs" } }) do
        local fine, trouble = pcall(function()
            local found = FindFirstOf(holder[1])
            if not (found and found:IsValid()) then return say(holder[1] .. ": not found") end
            local trial = choose(found[holder[2]], number, list)
            if not trial then return say(holder[1] .. ": the game holds no trials") end
            rewrite(trial, number, list)
        end)
        if not fine then say(holder[1] .. " failed: " .. tostring(trouble)) end
    end
end

local renamed = nil     -- {number, the mission's real name} while it carries ours

local function restore()
    if not renamed then return end
    rename(renamed.number, renamed.name)
    renamed = nil
end

local function hook(name, work)
    local ok, problem = pcall(RegisterHook, name, function(_, ...)
        local fine, trouble = pcall(work, ...)
        if not fine then say(name .. " failed: " .. tostring(trouble)) end
    end)
    if not ok then say("could not hook " .. name .. ": " .. tostring(problem)) end
    return ok
end

local ready = hook("/Script/Dungeons.MissionSelectorComponent:TryStartMissionSelection", function(_, selection)
    restore()
    local number, name = wanted()
    if number and selection:get().levelName == number then
        renamed = { number = number, name = rename(number, "ELevelNames::" .. name) }
        say("starting your map (" .. name .. " as mission " .. number .. ")")
        lend(number)
    end
end)

-- ---- audio probe (test, writes to log.txt only) ------------------------------------------------------------
-- A level with no id has no music: the game looks music up per level name. This logs which name the level asks
-- for and what the game's table of level music holds, so a missing entry can be added later.
local ours = false          -- true from the start of one of our maps until the next level starts

local function audioProbe(when)
    local utils = StaticFindObject("/Script/Dungeons.Default__DungeonsAudioUtils")
    local context = FindFirstOf("GameBP")
    if not (utils and utils:IsValid()) then return say("audio " .. when .. ": DungeonsAudioUtils not found") end
    if not (context and context:IsValid()) then return say("audio " .. when .. ": no GameBP yet") end
    local fine, level = pcall(function() return utils:GetLevelName(context) end)
    say("audio " .. when .. ": GetLevelName -> " .. (fine and tostring(level) or ("error " .. tostring(level))))
    local components = FindAllOf("AudioCollectionComponent") or {}
    say("audio " .. when .. ": " .. #components .. " AudioCollectionComponent(s)")
    for index, component in ipairs(components) do
        if component:IsValid() then
            local keys, count = {}, 0
            local ok, why = pcall(function()
                component.LevelAudioTable:ForEach(function(key)
                    count = count + 1
                    if count <= 200 then keys[#keys + 1] = tostring(key:get()) end
                end)
            end)
            say("audio " .. when .. ": component " .. index .. " LevelAudioTable " ..
                (ok and (count .. " entries, keys " .. table.concat(keys, ",")) or ("not readable: " .. tostring(why))))
            if fine then
                local found, entry = pcall(function() return component.LevelAudioTable:Find(level) end)
                say("audio " .. when .. ": table entry for " .. tostring(level) .. ": " ..
                    (found and (entry ~= nil and "present" or "MISSING") or ("error " .. tostring(entry))))
            end
        end
    end
end

hook("/Script/Dungeons.MissionSelectorComponent:ClientLevelStarting", function(settings)
    ours = renamed ~= nil
    say("level starting: the game asked for '" .. settings:get().levelFilename:ToString() .. "'" ..
        (renamed and " (you picked your map)" or ""))
    restore()
    if ours then audioProbe("at start") end
end)

-- ---- the map's music (test) --------------------------------------------------------------------------------
-- music.txt (beside swap.txt) holds "music=<a real level's name>", for example  music=lowertemple.  The level's own
-- background music is taken from the game's table and handed to the audio manager. Default: lowertemple.
local function musicWanted()
    local file = io.open(folder .. "music.txt", "r")
    if not file then return "lowertemple" end
    local text = file:read("*a")
    file:close()
    return (text:match("music%s*=%s*([%w_]+)") or "lowertemple"):lower()
end

local function valueOfName(want)
    local list = StaticFindObject("/Script/Dungeons.ELevelNames")
    local found = nil
    list:ForEachName(function(name, value)
        if name:ToString():lower():gsub("^.*::", "") == want then found = value end
    end)
    return found
end

local function playMusic()
    local want = musicWanted()
    local number = valueOfName(want)
    if not number then return say("music: '" .. want .. "' is not a level name") end
    local component = (FindAllOf("AudioCollectionComponent") or {})[1]
    if not (component and component:IsValid()) then return say("music: no audio collection") end
    local entry = component.LevelAudioTable:Find(number)
    if entry == nil then return say("music: the table has no entry for " .. want .. " (" .. number .. ")") end
    say("music: entry is a " .. type(entry) .. " " .. tostring(entry))
    local value = entry
    local unwrapped, got = pcall(function() return entry:get() end)
    if unwrapped and got ~= nil then value = got end
    say("music: after :get() -> " .. tostring(unwrapped) .. " " .. type(value) .. " " .. tostring(value))
    for _, field in ipairs({ "LevelBackgroundMusic", "LevelIntroMusic", "LevelVOIntro", "LevelVOOutro",
                             "EnvironmentSFX", "MainReverb", "LevelEncounterMusic", "LevelBossMusic" }) do
        local ok, read = pcall(function() return value[field] end)
        say("music: field " .. field .. " -> " .. (ok and (type(read) .. " " .. tostring(read)) or ("error " .. tostring(read))))
    end
    local soft = value.LevelBackgroundMusic
    say("music: " .. want .. " = " .. number .. ", LevelBackgroundMusic is a " .. tostring(soft))
    if soft ~= nil then
        local meta = getmetatable(soft)
        say("music: metatable is " .. type(meta))
        if type(meta) == "table" then
            local names = {}
            for key in pairs(meta) do names[#names + 1] = tostring(key) end
            say("music: metatable keys: " .. table.concat(names, ", "))
            local index = rawget(meta, "__index")
            if type(index) == "table" then
                local more = {}
                for key in pairs(index) do more[#more + 1] = tostring(key) end
                say("music: __index keys: " .. table.concat(more, ", "))
            end
        end
        for _, how in ipairs({ "Get", "get", "IsValid", "IsNull", "IsPending", "GetAssetPathName", "GetAssetName",
                               "GetLongPackageName", "ToSoftObjectPath", "GetPathName", "GetFullName", "ToString",
                               "ResolveObject", "LoadSynchronous", "Load", "GetObject", "Resolve", "IsStale" }) do
            local fine, member = pcall(function() return soft[how] end)
            if fine and member ~= nil then
                local ok, text = pcall(function() return soft[how](soft) end)
                say("music: soft." .. how .. " exists -> " .. (ok and (type(text) .. " " .. tostring(text)) or ("error " .. tostring(text))))
            end
        end
    end
    if soft == nil then return say("music: the field cannot be read from Lua (stopping)") end
    local track = nil
    for _, how in ipairs({ "Get", "LoadSynchronous" }) do
        if not (track and track:IsValid()) then
            local ok, got = pcall(function() return soft[how](soft) end)
            say("music: soft:" .. how .. "() -> " .. (ok and tostring(got) or ("error " .. tostring(got))))
            if ok and got and type(got) == "userdata" and got:IsValid() then track = got end
        end
    end
    if not track then return say("music: could not get the track object") end
    say("music: track is " .. track:GetFullName())
    local manager = FindFirstOf("BP_AudioManager_C")
    if not (manager and manager:IsValid()) then return say("music: no BP_AudioManager_C") end
    local ok, why = pcall(function() manager:FPlayMusicTrack(track, 2.0) end)
    say("music: FPlayMusicTrack " .. (ok and "called" or ("failed: " .. tostring(why))))
end

hook("/Script/Dungeons.GameBP:OnLevelStarted", function()
    if not ours then return end
    audioProbe("level ready")
    playMusic()
end)

hook("/Script/Dungeons.MissionProgressHandler:MulticastMissionFinished", restore)

if ready then say("ready") end

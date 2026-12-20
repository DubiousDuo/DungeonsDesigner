-- StoreProbe: tests modstore (text kept in the character's name, with a file as backup).
-- Acts only on a character that has "ModdingTestKey". Each time you play that character it reads what is kept,
-- adds one to a counter, writes it back and says what happened (UE4SS.log, lines starting [StoreProbe]).
-- Put the word  fileonly  in mode.txt next to Scripts to pretend the name cannot be used: then only the file is written.
local store = require("modstore")

local TICK = "/Game/Actors/Characters/Player/BP_PlayerCharacter.BP_PlayerCharacter_C:ReceiveTick"
local MARK = "ModdingTestKey"
local LOOK_AT = 300                              -- ticks after the character appears
local hooked = false
local seen = {}

local function say(text) print("[StoreProbe] " .. text .. "\n") end

local mode = ""
do
    local here = debug.getinfo(1, "S").source:sub(2):gsub("\\", "/")
    local file = io.open((here:gsub("[^/]*$", "")) .. "../mode.txt", "r")
    if file then mode = file:read("*a"):lower(); file:close() end
end
store.skipName = mode:find("fileonly", 1, true) ~= nil

local function work(pawn)
    local utils = StaticFindObject("/Script/Dungeons.Default__UnlockKeyUtils")
    if not utils or not utils:IsValid() then return say("UnlockKeyUtils not found") end
    if not utils:IsUnlocked(pawn, MARK) then return say("not the test character: nothing done") end
    local controller = pawn.Controller
    if not controller or not controller:IsValid() then return say("no controller") end

    local text, info = store.read(controller)
    say(string.format("character id: %s | kept text: %s | source: %s | name ok: %s | file ok: %s | revision: %s",
        tostring(info.key), text and ("'" .. text:sub(1, 60) .. "'") or "none", tostring(info.source),
        tostring(info.nameOk), tostring(info.fileOk), tostring(info.rev)))

    local count = tonumber(text and text:match("^count=(%d+)")) or 0
    local fresh = "count=" .. (count + 1) .. ";" .. string.rep("x", 2000)
    local ok, result = store.write(controller, fresh)
    say(string.format("write %s | name kept: %s | file kept: %s | revision: %s | mode: %s",
        ok and "ok" or "FAILED", tostring(result.nameKept), tostring(result.fileKept), tostring(result.rev),
        store.skipName and "fileonly" or "normal"))
    local back, now = store.read(controller)
    say("read straight back: " .. ((back == fresh) and "exact" or "DIFFERENT") .. " from " .. tostring(now.source))
end

local function tick(context)
    local pawn = context:get()
    local id = pawn:GetAddress()
    local count = (seen[id] or 0) + 1
    seen[id] = count
    if count ~= LOOK_AT then return end
    local fine, trouble = pcall(work, pawn)
    if not fine then say("error: " .. tostring(trouble)) end
end

local function hook()
    if hooked then return end
    local class = StaticFindObject(TICK:match("^(.-):"))
    if not class or not class:IsValid() then return end
    local ok, why = pcall(RegisterHook, TICK, tick)
    hooked = ok
    say(ok and "watching your character" or "could not hook: " .. tostring(why))
end

RegisterHook("/Script/Engine.PlayerController:ClientRestart", hook)
hook()
say("loaded")

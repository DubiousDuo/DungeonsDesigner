-- Shared helpers. Anything that touches game objects goes through onGame().
local UEHelpers = require("UEHelpers")

local util = {}

function util.say(text)
    print("[DevKit] " .. text .. "\n")
end

-- Run on the game thread and report errors instead of losing them.
function util.onGame(work)
    ExecuteInGameThread(function()
        local ok, problem = pcall(work)
        if not ok then util.say("error: " .. tostring(problem)) end
    end)
end

-- Your player controller. UEHelpers searches every object in the game for it each time it is asked, which is
-- too slow to repeat many times a second, so it is kept for as long as it still has a character.
local kept = nil

-- Your own controller. In a game with guests the host has everybody's, and UEHelpers takes the first.
local function own()
    local first = nil
    for _, one in pairs(FindAllOf("PlayerController") or {}) do
        if one:IsValid() and one:IsLocalPlayerController() then
            local ok, initial = pcall(function() return one:IsOwnedByInitialLocalPlayer() end)      -- not the second one on this PC
            if ok and initial then return one end
            first = first or one
        end
    end
    return first
end

function util.controller()
    if kept and kept:IsValid() then
        local pawn = kept.Pawn
        if type(pawn) == "userdata" and pawn:IsValid() then return kept end    -- a discarded one gives junk
    end
    local ok, mine = pcall(own)
    kept = ok and mine or UEHelpers.GetPlayerController()
    if not kept or not kept:IsValid() then return nil end
    return kept
end

-- The character you are controlling, or nil.
function util.pawn()
    local controller = util.controller()
    if not controller then return nil end
    local pawn = controller.Pawn
    if not pawn or not pawn:IsValid() then return nil end
    return pawn
end

return util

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

-- The character you are controlling, or nil.
function util.pawn()
    local controller = UEHelpers.GetPlayerController()
    if not controller or not controller:IsValid() then return nil end
    local pawn = controller.Pawn
    if not pawn or not pawn:IsValid() then return nil end
    return pawn
end

return util

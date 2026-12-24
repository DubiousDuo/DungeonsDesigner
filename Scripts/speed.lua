-- Get around big maps faster. Nothing is saved to the game.
-- Your character's own clock runs faster, so walking, rolling, attacks and the animations all keep up with each other.
-- The walking speed itself is left alone, because the Movement Mod works on that.
local util = require("util")

local speed = {}
local CHOICES = { 2, 4, 8, 16 }
local wanted = 1

local function apply()
    local pawn = util.pawn()
    if not pawn then return "no character yet" end
    pawn.CustomTimeDilation = wanted
    return string.format("speed x %g", pawn.CustomTimeDilation)
end

local function set(factor)
    return function()
        wanted = factor
        return apply()
    end
end

-- Every map gives you a new character, which starts at normal speed.
local hooked, problem = pcall(RegisterHook, "/Script/Engine.PlayerController:ClientRestart", function()
    if wanted ~= 1 then util.onGame(apply) end
end)
if not hooked then util.say("speed: has to be chosen again on every map: " .. tostring(problem)) end

function speed.page()
    local items = {}
    for _, factor in ipairs(CHOICES) do
        items[#items + 1] = { label = "x " .. factor, action = set(factor) }
    end
    items[#items + 1] = { label = "Normal", action = set(1) }
    return { title = "Speed", items = items }
end

return speed

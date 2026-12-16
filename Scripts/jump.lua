-- A silly one: press Z to jump.
local util = require("util")

local HEIGHT = 900          -- upward speed; bigger goes higher

RegisterKeyBind(Key.Z, function()
    util.onGame(function()
        local pawn = util.pawn()
        if not pawn then return end
        if pawn.CharacterMovement:IsFalling() then return end      -- no jumping off thin air
        pawn:LaunchCharacter({ X = 0, Y = 0, Z = HEIGHT }, false, true)
    end)
end)

-- Press Space to jump. With stamina on, a jump costs some, and there is no jumping while exhausted.
-- The game has its forward roll on Space: move that to another key in the game's own settings.
local util = require("util")
local stamina = require("stamina")

local HEIGHT = 900          -- upward speed; bigger goes higher
local COST = 20             -- stamina a jump takes

local last = 0

local function jump()
    util.onGame(function()
        local controller, pawn = util.controller(), util.pawn()
        if not controller or not pawn then return end
        if controller:IsInputCapturedByUI() or controller:IsInputBlockedByUI() then return end
        if os.clock() - last < 0.2 then return end                  -- one press, one jump
        if pawn.CharacterMovement:IsFalling() then return end      -- no jumping off thin air
        if not stamina.spend(COST) then return end
        last = os.clock()
        pawn:LaunchCharacter({ X = 0, Y = 0, Z = HEIGHT }, false, true)
    end)
end

-- also while sprinting or with the roll key held
RegisterKeyBind(Key.SPACE, jump)
RegisterKeyBind(Key.SPACE, { ModifierKey.SHIFT }, jump)
RegisterKeyBind(Key.SPACE, { ModifierKey.CONTROL }, jump)

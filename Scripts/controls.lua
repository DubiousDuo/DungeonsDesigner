-- WASD movement, and a left click that attacks and interacts without walking you across the map.
-- A script take on two .pak mods by Stasis, the Shattered (LetMeMove and LetMeAttack, MIT); no code of theirs.
--
-- No keys are remapped. While the left button is down the game is told its own "stand still" action is held,
-- so the click does everything it usually does except walk there.
local util = require("util")

local controls = { move = true, stand = true }

local FORWARD, BACK, LEFT, RIGHT = "W", "S", "A", "D"
local CLICK = "LeftMouseButton"
local CHARACTER_TICK = "/Game/Actors/Characters/Player/BP_PlayerCharacter.BP_PlayerCharacter_C:ReceiveTick"

local clicking = false      -- we have told the game to stand still
local turned = nil          -- the game's own bOrientRotationToMovement, while we are moving you
local told = {}

local function down(controller, name)
    return controller:IsInputKeyDown({ KeyName = FName(name) })
end

local function busy(controller)      -- a menu has the input
    return controller:IsInputCapturedByUI() or controller:IsInputBlockedByUI()
end

local function click(controller)
    local wanted = controls.stand and not busy(controller) and down(controller, CLICK)
    if wanted == clicking then return end
    clicking = wanted
    controller:OnRootPlayer(wanted)
    if wanted then controller:StopMovement() end        -- the click may already have set off walking
end

local function walk(controller, pawn)
    local x, y = 0, 0
    if controls.move and not busy(controller) then
        if down(controller, FORWARD) then x = x + 1 end
        if down(controller, BACK) then x = x - 1 end
        if down(controller, RIGHT) then y = y + 1 end
        if down(controller, LEFT) then y = y - 1 end
    end
    local walking = pawn.CharacterMovement
    if x == 0 and y == 0 then
        if turned ~= nil then
            walking.bOrientRotationToMovement = turned
            turned = nil
        end
        return
    end
    if turned == nil then
        turned = walking.bOrientRotationToMovement
        controller:StopMovement()                       -- drop a click-to-walk that is still going
    end
    walking.bOrientRotationToMovement = true            -- face the way you walk
    -- "forward" is up the screen: the camera's heading
    local yaw = math.rad(controller.PlayerCameraManager:GetCameraRotation().Yaw)
    local length = math.sqrt(x * x + y * y)
    x, y = x / length, y / length
    pawn:AddMovementInput({ X = x * math.cos(yaw) - y * math.sin(yaw), Y = x * math.sin(yaw) + y * math.cos(yaw), Z = 0 },
        1.0, false)
end

local function step(self)
    local controller, pawn = util.controller(), util.pawn()
    if not controller or not pawn or self:get():GetAddress() ~= pawn:GetAddress() then return end
    for name, work in pairs({ click = function() click(controller) end, walk = function() walk(controller, pawn) end }) do
        local ok, problem = pcall(work)
        if not ok and not told[name] then
            told[name] = true
            util.say("controls, " .. name .. ": " .. tostring(problem))
        end
    end
end

-- The character's blueprint is only there once a level has loaded, so keep trying until the hook takes.
local hooked = false
LoopAsync(2000, function()
    if hooked then return true end          -- true ends the loop
    util.onGame(function()
        if hooked or not util.pawn() then return end
        hooked = pcall(RegisterHook, CHARACTER_TICK, step)
        if hooked then util.say("controls: WASD and left click are on") end
    end)
    return false
end)

function controls.toggleMove()
    controls.move = not controls.move
    return "WASD movement " .. (controls.move and "on" or "off")
end

function controls.toggleStand()
    controls.stand = not controls.stand
    return "left click stands still: " .. (controls.stand and "on" or "off")
end

return controls

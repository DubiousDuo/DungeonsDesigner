-- WASD movement, and a left click that attacks and interacts without walking you across the map.
-- A script take on two .pak mods by Stasis, the Shattered (LetMeMove and LetMeAttack, MIT); no code of theirs.
--
-- No keys are remapped. While the left button is down the game is told its own "stand still" action is held,
-- so the click does everything it usually does except walk there, and any walk the game starts is stopped.
local util = require("util")

local controls = { move = true, stand = true }

local FORWARD, BACK, LEFT, RIGHT = "W", "S", "A", "D"
local CLICK = "LeftMouseButton"
local AIM_BUTTONS = { "LeftMouseButton", "RightMouseButton" }   -- melee, ranged: face the mouse while walking
local AIM_HOLD = 0.4        -- seconds it keeps facing there after the button is let go
local LOG_KEYS = true       -- for now: note every change in what the game says is held, to find stuck keys
local CHARACTER_TICK = "/Game/Actors/Characters/Player/BP_PlayerCharacter.BP_PlayerCharacter_C:ReceiveTick"

local clicking = false      -- we have told the game to stand still
local turned = nil          -- the game's own bOrientRotationToMovement, while we are moving you
local told = {}
local aimUntil, lastHeld = 0, ""

local function down(controller, name)
    return controller:IsInputKeyDown({ KeyName = FName(name) })
end

local function busy(controller)      -- a menu has the input
    return controller:IsInputCapturedByUI() or controller:IsInputBlockedByUI()
end

-- No click-to-move at all. The game walks you to what you click, or to what you are fighting, by path following,
-- and it lets go of "stand still" on its own now and then: so both are dealt with every frame, not only on a click.
-- (Walking with the keys is not path following, so it is left alone.)
local function click(controller)
    local free = not busy(controller)
    local held = controls.stand and free and down(controller, CLICK)
    if held then
        controller:OnRootPlayer(true)
    elseif clicking then
        controller:OnRootPlayer(false)
    end
    -- with WASD off, walking by clicking is the only way about, so only the click itself is stopped
    if controls.stand and free and (controls.move or (held and not clicking)) then controller:StopMovement() end
    clicking = held
end

-- The direction from you to the point on the ground under the mouse, in degrees.
local function mouseYaw(controller, pawn)
    local at, toward = {}, {}
    if not controller:DeprojectMousePositionToWorld(at, toward) then return nil end
    local from, way = at.WorldLocation or at, toward.WorldDirection or toward
    if way.Z > -0.01 then return nil end
    local here = pawn:K2_GetActorLocation()
    local far = (here.Z - from.Z) / way.Z
    return math.deg(math.atan(from.Y + way.Y * far - here.Y, from.X + way.X * far - here.X))
end

-- Walking turns you the way you walk; attacking while walking turns you to the mouse instead.
local function face(controller, pawn)
    if not busy(controller) then
        for _, button in ipairs(AIM_BUTTONS) do
            if down(controller, button) then aimUntil = os.clock() + AIM_HOLD end
        end
    end
    if turned == nil then return end                    -- not walking by keys: the game aims by itself
    local aiming = os.clock() < aimUntil
    pawn.CharacterMovement.bOrientRotationToMovement = not aiming
    if not aiming then return end
    local yaw = mouseYaw(controller, pawn)
    if yaw then pawn:K2_SetActorRotation({ Pitch = 0, Yaw = yaw, Roll = 0 }, false) end
end

local function walk(controller, pawn)
    local x, y = 0, 0
    if controls.move and not busy(controller) then
        if down(controller, FORWARD) then x = x + 1 end
        if down(controller, BACK) then x = x - 1 end
        if down(controller, RIGHT) then y = y + 1 end
        if down(controller, LEFT) then y = y - 1 end
    end
    if LOG_KEYS then
        local held = (x > 0 and FORWARD or "") .. (x < 0 and BACK or "") .. (y > 0 and RIGHT or "") .. (y < 0 and LEFT or "")
        if held ~= lastHeld then
            lastHeld = held
            util.say("controls: held " .. (held == "" and "nothing" or held))
        end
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
    for _, part in ipairs({ { "click", click }, { "walk", walk }, { "aim", face } }) do
        local ok, problem = pcall(part[2], controller, pawn)
        if not ok and not told[part[1]] then
            told[part[1]] = true
            util.say("controls, " .. part[1] .. ": " .. tostring(problem))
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
    return "click-to-move " .. (controls.stand and "blocked" or "allowed")
end

return controls

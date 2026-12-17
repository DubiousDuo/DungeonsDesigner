-- A first stamina bar (design doc, section 4), shown on the roll button: rolling and sprinting drain it, it refills after a short rest,
-- and running it dry leaves you exhausted (slower, sweating, no rolls) until enough has come back.
-- Wear Multi-Roll: without it the roll charges this works through have not been shown to do anything.
local UEHelpers = require("UEHelpers")
local util = require("util")

local stamina = {}

-- ---- numbers to play with ----------------------------------------------------
local MAX = 100
local ROLL_COST = 30
local SPRINT_COST = 15      -- a second
local REFILL = 25           -- a second
local REST = 1.0            -- seconds after spending before it refills
local RECOVERED = 40        -- exhaustion ends here
local SPRINT_SPEED = 1.5    -- of the game's own speed
local TIRED_SPEED = 0.6
local FILL_REVERSED = false -- flip if the roll button's icon empties as stamina fills
local SPRINT_KEYS = { "LeftShift", "Gamepad_LeftThumbstick" }      -- held down
local TICK = 50             -- milliseconds
-- What gear that changed the roll cooldown does to stamina instead
local HEAVY_COST = 2.0                  -- "100% longer roll cooldown": rolls cost this many times as much
local ACROBAT_COST = { 0.85, 0.70, 0.55 }  -- Acrobat I, II, III: rolls cost this share (the game shows 15, 30, 45% less)
local ACROBAT_SPRINT = { 0.90, 0.80, 0.70 }  -- Acrobat also eases sprinting, less than it does rolls
local MULTIROLL_REFILL = { 1.2, 1.3, 1.4 }  -- Multi-Roll I, II, III: refills 20, 30, 40% faster, as its text says

-- The game puts its out-of-breath effect on after a roll, and puts it straight back if it is taken off. So it
-- is not fought: the effect itself is given next to no length while there is stamina.
local BREATH = "/Script/Dungeons.Default__DodgeRechargingGameplayEffect"
local SHORT = 0.05          -- seconds
local DROPS = "/Game/Effects/ParticleSystems/PlayerGenericVFX/PS_SweatDrops.PS_SweatDrops"
local OVERLAY = "DevKitStamina"
local ROLL_SOUND = "/Game/AudioForce/04_playback_soundCue/04_sfx_player_step/sfx_player_roll.sfx_player_roll"

local run = nil             -- the state while switched on

local function valid(object)
    return object ~= nil and object:IsValid()
end

local function movement(pawn)
    local found = nil
    pawn.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local one = element:get()
        if one:IsValid() and one:GetClass():GetFName():ToString() == "MovementAttributeSet" then found = one end
    end)
    return found
end

-- Looking up something the game has not loaded is slow (it cost 65 ms a look, about 15 frames a second), so
-- what is found is kept, and what is not is only looked for again every few seconds.
local found, missed = {}, {}

local function lookup(path)
    if valid(found[path]) then return found[path] end
    if missed[path] and os.clock() - missed[path] < 5 then return nil end
    local object = StaticFindObject(path)
    if valid(object) then
        found[path], missed[path] = object, nil
        return object
    end
    missed[path] = os.clock()
    return nil
end

-- ---- the old text bar -----------------------------------------------------------------
local function removeBars()
    for _, old in pairs(FindAllOf("UserWidget") or {}) do
        if old:IsValid() and old:GetFullName():find(OVERLAY, 1, true) then old:RemoveFromViewport() end
    end
end

-- ---- the out-of-breath effect ------------------------------------------------
-- Every time the game puts the effect on, it takes the length from this one object. Changing it lasts until
-- the game is closed, so the game's own figures are kept to put back.
local kept = nil            -- { how = the kind of calculation, value }

local function breath(short)
    local effect = lookup(BREATH)
    if not effect then return end
    local length = effect.DurationMagnitude
    if not kept then
        kept = { how = length.MagnitudeCalculationType, value = length.ScalableFloatMagnitude.Value }
        if kept.how == 0 and math.abs(kept.value - SHORT) < 0.001 then kept = { how = 1, value = 0 } end   -- ours
        util.say(string.format("out of breath was: policy %s, length kind %s, value %.3f",
            tostring(effect.DurationPolicy), tostring(kept.how), kept.value))
    end
    local how, value = kept.how, kept.value
    if short then how, value = 0, SHORT end            -- 0: a plain number
    if length.MagnitudeCalculationType ~= how then length.MagnitudeCalculationType = how end
    if math.abs(length.ScalableFloatMagnitude.Value - value) > 0.001 then length.ScalableFloatMagnitude.Value = value end
end

-- Neither roll charges nor the game's own CanDodge stopped a roll from the button. So an exhausted roll is let
-- start and then taken apart: no roll speed, and the animation and movement stopped as soon as it begins.
local function cancelRoll(pawn)
    local animation = pawn.Mesh:GetAnimInstance()
    if valid(animation) then animation:Montage_Stop(0.0, nil) end     -- 0: no fading out of the pose
    local walking = pawn.CharacterMovement
    if not walking:IsFalling() then walking:StopMovementImmediately() end   -- halting a fall holds you in the air
end

local function stopRolls(state, pawn, moving)
    -- only a roll that was begun while exhausted is taken apart, and only once; one already under way when the
    -- bar empties (the last roll, or a sprint running out during it) is left to finish
    if state.refused then
        cancelRoll(pawn)                    -- in case the hook below did not catch it
        state.refused = false
    end
    if not state.exhausted then
        if moving.DodgeSpeed == 0 then moving.DodgeSpeed = state.dodgeSpeed end
    elseif moving.DodgeSpeed ~= 0 and not state.rolling then
        state.dodgeSpeed = moving.DodgeSpeed
        moving.DodgeSpeed = 0
    end
end

local rollVolume = nil      -- the game's own, while the roll sound is muted

local function muteRoll(on)
    -- Never searched for here: it is picked up as you roll (step), which is when the game surely has it.
    local sound = found[ROLL_SOUND]
    if not valid(sound) then
        rollVolume = nil                -- unloaded: it comes back at the game's own volume
        return
    end
    if on and sound.VolumeMultiplier ~= 0 then
        rollVolume = sound.VolumeMultiplier
        sound.VolumeMultiplier = 0
    elseif not on and sound.VolumeMultiplier == 0 then
        sound.VolumeMultiplier = rollVolume or 1
    end
end

-- ---- the parts ---------------------------------------------------------------
local function sprintHeld()
    local controller = util.controller()
    if not controller then return false end
    for _, name in ipairs(SPRINT_KEYS) do
        if controller:IsInputKeyDown({ KeyName = FName(name) }) then return true end
    end
    return false
end

-- The walking speed itself is scaled, not the SpeedMultiplier attribute: speed buffs work on the attribute, and
-- one of them could save a sprinting or tired figure of ours and hand it back later, leaving it stuck.
-- If the game changes the walking speed itself, that new figure is remembered and scaled instead.
local function setSpeed(state, pawn, factor)
    local walking = pawn.CharacterMovement
    local now = walking.MaxWalkSpeed
    if not state.written or math.abs(now - state.written) > 0.01 then state.gameSpeed = now end
    local wanted = state.gameSpeed * factor
    if math.abs(now - wanted) > 0.01 then walking.MaxWalkSpeed = wanted end
    state.written = walking.MaxWalkSpeed

    -- The run animation goes with it. Only while running: the rate is for the whole character, and attacks
    -- and rolls (montages) should keep the timing the game gives them.
    local rate = 1
    if factor ~= 1 then
        local speed, animation = pawn:GetVelocity(), pawn.Mesh:GetAnimInstance()
        if math.abs(speed.X) + math.abs(speed.Y) > 50 and valid(animation) and not animation:Montage_IsPlaying(nil) then
            rate = factor
        end
    end
    local mesh = pawn.Mesh
    if math.abs(mesh.GlobalAnimRateScale - rate) > 0.001 then mesh.GlobalAnimRateScale = rate end
end

local function sweat(state, pawn, on)
    if on and not valid(state.drops) then
        local particles = lookup(DROPS)
        if not particles then return end
        state.drops = StaticFindObject("/Script/Engine.Default__GameplayStatics"):SpawnEmitterAttached(
            particles, pawn.RootComponent, FName("None"), { X = 0, Y = 0, Z = 90 },
            { Pitch = 0, Yaw = 0, Roll = 0 }, { X = 1, Y = 1, Z = 1 }, 0, true, 0)
    elseif not on and state.drops then
        if valid(state.drops) then state.drops:K2_DestroyComponent(state.drops) end
        state.drops = nil
    end
end

-- Once, and on its own, so that a fault in one part leaves the rest working.
local function try(state, name, work)
    local before = os.clock()
    local ok, problem = pcall(work)
    local took = (os.clock() - before) * 1000
    if took > 15 and name ~= "tick hook" and not state.told["slow " .. name] then
        state.told["slow " .. name] = true
        util.say(string.format("stamina: %s took %.0f ms", name, took))
    end
    if not ok and not state.told[name] then
        state.told[name] = true
        util.say("stamina, " .. name .. ": " .. tostring(problem))
    end
    return ok
end

-- ---- gear ----------------------------------------------------------------------
-- Each enchantment and armour property you are wearing is a component on your character, named after itself.
local function components(pawn)
    local names = {}
    local class = lookup("/Script/Dungeons.GearUtil")
    if not class then return names end
    local list = pawn:GetComponentsByClass(class)
    local function add(element)
        local one = element
        pcall(function() one = element:get() end)
        if not valid(one) then return end
        local level = 0
        pcall(function() level = tonumber(one.Level) or 0 end)      -- armour properties have none
        names[#names + 1] = { name = one:GetClass():GetFName():ToString(), level = level }
    end
    if type(list) == "table" then
        for _, element in ipairs(list) do add(element) end
    else
        list:ForEach(function(_, element) add(element) end)
    end
    return names
end

local function readGear(state, pawn)
    local cost, jump, sprint, refill, worn = 1, 1, 1, 1, {}
    for _, one in ipairs(components(pawn)) do
        local level = math.max(1, math.min(3, one.level))
        if one.name:find("DodgeCooldownIncrease", 1, true) then cost = cost * HEAVY_COST
        elseif one.name:find("Acrobat", 1, true) then
            cost, jump = cost * ACROBAT_COST[level], jump * ACROBAT_COST[level]
            sprint = sprint * ACROBAT_SPRINT[level]
        elseif one.name:find("MultiDodge", 1, true) then refill = math.max(refill, MULTIROLL_REFILL[level]) end
        worn[#worn + 1] = one.name .. (one.level > 0 and " " .. one.level or "")
    end
    state.rollCost, state.refill, state.jumpShare = ROLL_COST * cost, REFILL * refill, jump
    state.sprintCost = SPRINT_COST * sprint
    table.sort(worn)
    local said = string.format("roll costs %.0f, refill %.0f a second; wearing: %s", state.rollCost, state.refill,
        #worn > 0 and table.concat(worn, ", ") or "nothing found")
    if said ~= state.gearSaid then          -- only when something changes
        state.gearSaid = said
        util.say("stamina: " .. said)
    end
end

-- ---- the roll button ---------------------------------------------------------
-- The game's roll button has a fill and a counter of its own. Its every-frame function redraws it, so ours is
-- put on straight after that: the fill shows the stamina and the counter its number.
local BUTTON_TICK = "/Game/UI/Hotbar2/SlotIndent/UMG_HotbarSlotRollLite.UMG_HotbarSlotRollLite_C:Tick"
local buttonHooked = false

-- There are two roll buttons: the desktop one, whose icon is a cooldown sweep, and a "Lite" one.
-- The sweep (the white line going down the icon) is drawn by the icon's material from a starting time and a
-- length, on a clock of the game's own. Its figures are set every frame, with a length so long that it cannot
-- move by itself: where it stands is the stamina. (The icon's own update only took hold when a new cooldown
-- began, and then ran that cooldown out at its own pace.)
local LENGTH = 100000.0
local CLOCK = "/Game/UI/Materials/HotBar2/SlotBig/GameTime.GameTime"

-- The material only splits the icon in two in its grey mode, so the fill is made here. A grey copy of the icon
-- stays behind all the time, and the blue one is cut off from the top: the panel holding it clips to its own
-- edges and is moved down, and the picture inside is moved up by as much, which leaves the picture where it
-- was with its top missing. The grey copy has a panel of its own, told to clip to its own edges only, so the
-- cut does not take it too. Both lose their top few pixels, where the sweep leaves its white line.
local WHITE_TRIM = 4        -- off the top, in the icon's own units (it is 55 tall)
-- The filled layer is cut a little past where the sum says, so its edge meets the white line. The gap widens as
-- the bar empties, so there is a fixed part and a part that grows. Colour showing above the line: raise these.
local BLUE_DROP = 3         -- at any level
local BLUE_GROW = 3         -- more, in proportion to how empty it is (it vanished at 20 with 14 here)
local LINE_SPAN = 0.9       -- how far the white line travels; at 1 it ran on past the bottom of the art
local GHOST = "DevKitBehind"
local ghostSaid, heightSaid = false, false

-- The grey copy draws with its own material, and what was copied into it on one map can be wrong on the next
-- (it turned solid white). The blue icon keeps drawing properly, so its settings are copied across again as we go.
local copied = {}           -- grey material -> when it was last brought up to date
local describe = 0          -- how many more copies to write to the log first (set on a new map)

local function settings(material)
    local out = {}
    local parent = material.Parent
    out[1] = valid(parent) and parent:GetFName():ToString() or "no parent"
    pcall(function()
        material.ScalarParameterValues:ForEach(function(_, element)
            local one = element:get()
            out[#out + 1] = string.format("%s=%.2f", one.ParameterInfo.Name:ToString(), one.ParameterValue)
        end)
    end)
    pcall(function()
        material.TextureParameterValues:ForEach(function(_, element)
            local one = element:get()
            local texture = one.ParameterValue
            out[#out + 1] = one.ParameterInfo.Name:ToString() .. "="
                .. (valid(texture) and texture:GetFName():ToString() or "none")
        end)
    end)
    return table.concat(out, ", ")
end

local function mirror(image, source, now)
    local grey = image:GetDynamicMaterial()
    if not (valid(grey) and valid(source) and now) then return end
    local key = grey:GetAddress()
    if os.clock() - (copied[key] or -1) >= 0.5 then
        if describe > 0 then
            describe = describe - 1
            util.say("stamina: icon  " .. settings(source))
            util.say("stamina: grey  " .. settings(grey))
        end
        if valid(source.Parent) and (not valid(grey.Parent) or grey.Parent:GetAddress() ~= source.Parent:GetAddress()) then
            image:SetBrushFromMaterial(source.Parent)
            grey = image:GetDynamicMaterial()
            key = grey:GetAddress()
        end
        copied[key] = os.clock()
        grey:CopyParameterOverrides(source)
        grey:SetScalarParameterValue(FName("UseGreyIcon"), 1.0)
        grey:SetScalarParameterValue(FName("CooldownDuration"), 100000.0)
        grey:SetScalarParameterValue(FName("CooldownReduction"), 0.0)
    end
    -- every frame: a sweep that starts in the future draws solid white, and the game's clock starts again per map
    grey:SetScalarParameterValue(FName("CooldownStart"), now)
end

local function ghost(sweep, panel, icon, now)
    for i = 0, panel:GetChildrenCount() - 1 do          -- ours may be there from before a reload
        local child = panel:GetChildAt(i)
        if valid(child) and child:GetFName():ToString():find(GHOST, 1, true) then return child end
    end
    local material = sweep.IconDynamicMaterial
    if not (valid(material) and now) then return nil end
    local function make(class, name)
        return StaticConstructObject(StaticFindObject(class), sweep.WidgetTree,
            FName(name .. tostring(math.random(1000000))))
    end
    local box, image = make("/Script/UMG.CanvasPanel", GHOST), make("/Script/UMG.Image", GHOST .. "Image")
    image:SetBrushFromMaterial(material.Parent)
    local grey = image:GetDynamicMaterial()
    grey:CopyParameterOverrides(material)
    grey:SetScalarParameterValue(FName("UseGreyIcon"), 1.0)
    grey:SetScalarParameterValue(FName("CooldownDuration"), 100000.0)
    grey:SetScalarParameterValue(FName("CooldownReduction"), 0.0)
    grey:SetScalarParameterValue(FName("CooldownStart"), now)
    local inside = box:AddChildToCanvas(image)          -- stretched over the whole box
    inside:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })
    inside:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
    local slot, like = panel:AddChildToCanvas(box), icon.Slot.LayoutData
    slot:SetAnchors({ Minimum = { X = like.Anchors.Minimum.X, Y = like.Anchors.Minimum.Y },
                      Maximum = { X = like.Anchors.Maximum.X, Y = like.Anchors.Maximum.Y } })
    slot:SetOffsets({ Left = like.Offsets.Left, Top = like.Offsets.Top,
                      Right = like.Offsets.Right, Bottom = like.Offsets.Bottom })
    slot:SetAlignment({ X = like.Alignment.X, Y = like.Alignment.Y })
    slot:SetZOrder(-1)                                  -- behind the blue one
    box:SetClipping(2)                                  -- 2: its own edges, whatever its parents clip
    if not ghostSaid then
        ghostSaid = true
        util.say("stamina: grey copy of the roll icon made")
    end
    return box
end

-- gone: the share of the blue icon to cut away, or nil to put the button back as the game has it.
local function cut(sweep, gone, now)
    local panel, icon = sweep.WidgetTree.RootWidget, sweep.Icon
    if not (valid(panel) and valid(icon)) then return end
    local down, trim = 0, 0
    if gone then
        local height = 0
        pcall(function()
            height = lookup("/Script/UMG.Default__SlateBlueprintLibrary"):GetLocalSize(sweep:GetCachedGeometry()).Y
        end)
        local measured = height > 1
        if not measured then height = icon.Brush.ImageSize.Y end
        if not heightSaid then
            heightSaid = true
            util.say(string.format("stamina: roll icon height %.1f (%s)", height,
                measured and "measured" or "from its picture"))
        end
        trim = WHITE_TRIM
        down = trim + gone * (height - trim)
        if gone > 0 then down = down + BLUE_DROP + BLUE_GROW * gone end
    end
    panel:SetClipping(down > 0 and 1 or 0)              -- 1: clip to bounds, 0: as usual
    panel:SetRenderTranslation({ X = 0, Y = down })
    icon:SetRenderTranslation({ X = 0, Y = -down })
    icon:SetRenderOpacity((gone and gone >= 0.99) and 0.0 or 1.0)   -- empty means none of it, whatever its size
    local ok, problem = pcall(function()
        local box = ghost(sweep, panel, icon, now)
        if not box then return end
        box:SetRenderTranslation({ X = 0, Y = trim - down })       -- back where the icon is, less the trim
        box:GetChildAt(0):SetRenderTranslation({ X = 0, Y = -trim })
        mirror(box:GetChildAt(0), sweep.IconDynamicMaterial, now)
        box:SetVisibility(gone and 3 or 2)              -- 3: shown, 2: hidden
    end)
    if not ok and not ghostSaid then
        ghostSaid = true
        util.say("stamina: no grey copy: " .. tostring(problem))
    end
end

-- The white flash when a slot is used fades away over a moment. For the roll, while we draw it, it is made to
-- fade so fast that it is gone by the next frame. (Making its starting strength nought turned it solid white.)
local FAST = 1000.0
local fadeSpeed = nil       -- the game's own

local function noFlash(sweep, off)
    local speed = sweep.USAGE_HIGHLIGHT_FADE_SPEED
    if off then
        if fadeSpeed and speed == FAST then sweep.USAGE_HIGHLIGHT_FADE_SPEED = fadeSpeed end
    elseif speed ~= FAST then
        fadeSpeed = speed
        sweep.USAGE_HIGHLIGHT_FADE_SPEED = FAST
        util.say(string.format("stamina: roll icon flash fade was %.2f, start %.2f", speed,
            sweep.USAGE_HIGHLIGHT_START))
    end
end

local function fill(button, lite, share, off)
    if lite then
        button:SetCooldownFractionLite(FILL_REVERSED and 1 - share or share)
        return
    end
    local sweep = button.UMG_HotbarIconBasedCooldown
    if not valid(sweep) then return end
    pcall(noFlash, sweep, off)
    local material, collection = sweep.IconDynamicMaterial, lookup(CLOCK)
    if not valid(material) or not collection then return end
    local now = lookup("/Script/Engine.Default__KismetMaterialLibrary")
        :GetScalarParameterValue(button, collection, FName("GameTime"))
    cut(sweep, not off and 1 - share or nil, now)
    local done = FILL_REVERSED and share or 1 - share       -- 0: line at the top, 1: at the bottom
    done = math.min(done, 0.999)                            -- at 1 the cooldown is over and the line goes
    material:SetScalarParameterValue(FName("CooldownDuration"), LENGTH)
    material:SetScalarParameterValue(FName("CooldownReduction"), 0.0)
    material:SetScalarParameterValue(FName("CooldownStart"), now - done * LINE_SPAN * LENGTH)
    material:SetScalarParameterValue(FName("UseGreyIcon"), 0.0)     -- blue: the grey is the copy behind
end

local function paintButton(state, button, lite)
    fill(button, lite, state.value / MAX)
    local counter = button.UMG_ItemSlotTextCounter
    local number = math.floor(state.value + 0.5)
    if valid(counter) then
        counter:SetVisibility(3)                -- shown even without Multi-Roll
        counter:SetVisualCount(number, true)    -- every frame: the game writes its own roll count on a roll
    end
end

local function hookButton()
    if buttonHooked then return end
    local ok, problem = pcall(RegisterHook, BUTTON_TICK, function(self)
        local state = run
        if not state then return end
        try(state, "roll button", function()
            local button = self:get()
            if not state.told.painting then
                state.told.painting = true
                util.say("stamina: drawing on the roll button, after its own tick")
            end
            paintButton(state, button, true)
        end)
    end)
    buttonHooked = ok
    for _, name in ipairs({ "UMG_HotbarSlotRoll", "UMG_HotbarSlotRollLite" }) do
        local path = string.format("/Game/UI/Hotbar2/SlotIndent/%s.%s_C:UpdateDodgeCounter", name, name)
        local hooked, why = pcall(RegisterHook, path, function(self)
            local state = run
            if not state then return end
            try(state, "roll counter", function()
                local counter = self:get().UMG_ItemSlotTextCounter
                if valid(counter) then counter:SetVisualCount(math.floor(state.value + 0.5), true) end
            end)
        end)
        if not hooked then util.say("stamina: could not hook " .. name .. "'s counter: " .. tostring(why)) end
    end
    if not ok then util.say("stamina: could not hook the roll button: " .. tostring(problem)) end
    -- A roll spends a charge, and the game starts drawing its recharge on the icon: draw ours straight back.
    -- (Every hotbar slot shares this function, so only the roll buttons' own icons are touched.)
    local hooked, why = pcall(RegisterHook,
        "/Game/UI/Hotbar2/SlotIndent/UMG_HotbarIconBasedCooldown.UMG_HotbarIconBasedCooldown_C:OnUpdateCooldown",
        function(self)
            local state = run
            if not state then return end
            try(state, "roll recharge", function()
                local drawn = self:get():GetAddress()
                for _, one in ipairs(state.buttons or {}) do
                    if not one.lite and valid(one.widget) then
                        local sweep = one.widget.UMG_HotbarIconBasedCooldown
                        if valid(sweep) and sweep:GetAddress() == drawn then
                            fill(one.widget, false, state.value / MAX)
                            if not state.told.recharge then
                                state.told.recharge = true
                                util.say("stamina: repainted over the game's roll recharge")
                            end
                        end
                    end
                end
            end)
        end)
    if not hooked then util.say("stamina: could not hook the roll recharge: " .. tostring(why)) end
end

-- The buttons are also looked for and drawn from here. None of them names a character (which is why the first
-- try drew on nothing), so every live one is drawn on: in co-op they all show the first player's stamina.
-- Looking is slow, so it is done when a character appears and once more a little later, for a late screen.
local function findButtons(state)
    if state.search and os.clock() < state.search then return end
    local live, counts = {}, {}
    for _, kind in ipairs({ { class = "UMG_HotbarSlotRoll_C", lite = false },
                            { class = "UMG_HotbarSlotRollLite_C", lite = true } }) do
        local n = 0
        for _, button in pairs(FindAllOf(kind.class) or {}) do
            -- /Engine/Transient: made while playing, not one of the blueprints' own templates
            if button:IsValid() and button:GetFullName():find("/Engine/Transient", 1, true) then
                live[#live + 1], n = { widget = button, lite = kind.lite }, n + 1
            end
        end
        counts[#counts + 1] = kind.class .. " " .. n
    end
    state.buttons, state.searches = live, (state.searches or 0) + 1
    state.search = (#live == 0 or state.searches < 2) and os.clock() + 5 or math.huge
    util.say("stamina: live roll buttons: " .. table.concat(counts, ", "))
end

-- Hand the buttons back as the game would draw them.
local function releaseButtons(state)
    local pawn = util.pawn()
    for _, one in ipairs(state.buttons or {}) do
        local button = one.widget
        if valid(button) then
            if not one.lite then fill(button, false, 1, true)
            else button:SetCooldownFractionLite(button.CooldownFraction) end
            local counter = button.UMG_ItemSlotTextCounter
            if valid(counter) and pawn then counter:SetVisualCount(pawn:NumDodgesLeft(), true) end
            if one.lite then button:SetCounterVisibility(button.MultiDodgeEnabled)
            elseif valid(counter) then counter:SetVisibility(1) end      -- 1: not shown
        end
    end
end

local function step(state)
    local pawn = util.pawn()
    if not pawn then return end
    local moving = movement(pawn)
    if not moving then return end
    if state.pawn ~= pawn:GetFullName() then        -- a new level: start fresh
        state.pawn, state.written, state.drops, state.rolling = pawn:GetFullName(), nil, nil, false
        state.search, state.searches = nil, 0
        copied, describe = {}, 2
        state.gearAt = nil
        state.maxCharges = math.max(1, moving.MaxDodgeCharges)     -- never put back a nought of our own
    end

    local now = os.clock()
    local passed = math.min(now - (state.last or now), 0.25)
    state.last = now

    if not state.gearAt or now - state.gearAt >= 1 then    -- gear can be changed at any moment
        state.gearAt = now
        try(state, "gear", function() readGear(state, pawn) end)
        try(state, "out of breath", function() breath(true) end)    -- stays changed, so no need every frame
    end

    local rolling = false
    try(state, "rolls", function() rolling = pawn:IsDodgeRolling() end)
    if rolling and not state.rolling and not state.exhausted then       -- a stopped roll costs nothing
        state.value, state.spent = state.value - (state.rollCost or ROLL_COST), now
    end
    if rolling and not state.rolling then
        state.refused = state.exhausted     -- as it was when the roll began
        missed[ROLL_SOUND] = nil        -- look now, however recently it was not there
        lookup(ROLL_SOUND)
    end
    state.rolling = rolling

    local sprinting = false
    if not state.exhausted then
        try(state, "sprint key", function()
            if sprintHeld() then
                local speed = pawn:GetVelocity()
                sprinting = math.abs(speed.X) + math.abs(speed.Y) > 50
            end
        end)
    end
    if sprinting then
        if not rolling then     -- a roll has its own price: no sprint drain while it lasts
            state.value, state.spent = state.value - (state.sprintCost or SPRINT_COST) * passed, now
        end
    elseif now - state.spent >= REST then
        state.value = state.value + (state.refill or REFILL) * passed
    end
    state.value = math.max(0, math.min(MAX, state.value))
    if state.value <= 0 then state.exhausted = true end
    if state.exhausted and state.value >= RECOVERED then state.exhausted = false end

    -- Charges and the most there can be are kept equal, so the game never has a charge to win back.
    try(state, "charges", function()
        local most = math.ceil(MAX / ROLL_COST)
        if moving.MaxDodgeCharges ~= most then moving.MaxDodgeCharges = most end
        if moving.DodgeCharges ~= most then moving.DodgeCharges = most end
    end)
    try(state, "no rolling", function() stopRolls(state, pawn, moving) end)
    try(state, "roll sound", function() muteRoll(state.exhausted) end)
    try(state, "speed", function()
        setSpeed(state, pawn, state.exhausted and TIRED_SPEED or sprinting and SPRINT_SPEED or 1)
    end)
    try(state, "sweat", function() sweat(state, pawn, state.exhausted) end)
    try(state, "button", function()
        findButtons(state)
        local share = state.value / MAX
        for _, one in ipairs(state.buttons or {}) do
            -- Redrawn only when the stamina has moved. The game's own redraws are caught by the hooks above, and
            -- a few times a second covers anything they miss.
            if (not one.share or math.abs(share - one.share) > 0.001 or now >= one.again) and valid(one.widget) then
                paintButton(state, one.widget, one.lite)
                one.share, one.again = share, now + 0.2
            end
        end
    end)
end

-- ---- what drives it ----------------------------------------------------------
-- Your character's blueprint already runs a function every frame, so the stamina rides on that. It can only be
-- hooked once the blueprint is loaded, which is why this waits until stamina is switched on.
local CHARACTER_TICK = "/Game/Actors/Characters/Player/BP_PlayerCharacter.BP_PlayerCharacter_C:ReceiveTick"
local ticking = false

local function hookTick()
    if ticking then return end
    local ok, problem = pcall(RegisterHook, CHARACTER_TICK, function(self)
        local state = run
        if not state then return end
        try(state, "tick hook", function()
            local pawn = util.pawn()
            if not pawn or self:get():GetAddress() ~= pawn:GetAddress() then return end     -- co-op: only yours
            if not state.told.ticking then
                state.told.ticking = true
                util.say("stamina: running on the character's own tick")
            end
            state.ticked = os.clock()
            try(state, "step", function() step(state) end)
        end)
    end)
    ticking = ok
    if not ok then util.say("stamina: could not hook the character's tick, using a timer: " .. tostring(problem)) end
end

-- ---- on and off --------------------------------------------------------------
local function start()
    local state = { value = MAX, spent = 0, exhausted = false, told = {}, busy = false }
    run = state
    util.onGame(hookTick)
    util.onGame(hookButton)
    -- the timer is only for when the game's tick is not reaching us
    LoopAsync(TICK, function()
        if run ~= state then return true end        -- true ends the loop
        if not state.busy and os.clock() - (state.ticked or 0) > 0.25 then
            state.busy = true                       -- never queue a second step behind a slow one
            util.onGame(function()
                -- paused, the character does not tick either: that is not a reason to step in
                local pawn = util.pawn()
                local paused = pawn
                    and StaticFindObject("/Script/Engine.Default__GameplayStatics"):IsGamePaused(pawn)
                if run == state and not paused then try(state, "step", function() step(state) end) end
                state.busy = false
            end)
        end
        return false
    end)
    return "stamina on: roll, and hold Left Shift to sprint"
end

local function stop()
    local state = run
    if not state then return "stamina is off" end
    run = nil
    pcall(muteRoll, false)
    pcall(releaseButtons, state)
    pcall(breath, false)
    local pawn = util.pawn()
    if pawn and state.pawn == pawn:GetFullName() then
        local moving = movement(pawn)
        if moving then
            if state.written then setSpeed(state, pawn, 1) end
            moving.MaxDodgeCharges = state.maxCharges
            moving.DodgeCharges = state.maxCharges
        end
        sweat(state, pawn, false)
        if moving and moving.DodgeSpeed == 0 and state.dodgeSpeed then moving.DodgeSpeed = state.dodgeSpeed end
    end
    return "stamina off"
end

-- For other moves that take stamina (jumping). False if you are too tired for it; always true with stamina off.
function stamina.spend(cost)
    if not run then return true end
    if run.exhausted then return false end
    run.value, run.spent = math.max(0, run.value - cost * (run.jumpShare or 1)), os.clock()   -- Acrobat
    if run.value <= 0 then run.exhausted = true end
    return true
end

function stamina.toggle()
    if run then return stop() end
    return start()
end

-- Cancel an exhausted roll the moment it begins, not at the next look, so it is never drawn. The game tells
-- everyone a roll has begun through this function; the second callback runs after the game's own code.
local hooked, problem = pcall(RegisterHook, "/Script/Dungeons.PlayerCharacterMovementComponent:MulticastOnDodgeBegun",
    function() end,
    function(self)
        local state = run
        if not (state and state.exhausted) then return end
        try(state, "roll hook", function()
            local pawn = util.pawn()
            if pawn and self:get():GetOwner():GetFullName() == pawn:GetFullName() then
                cancelRoll(pawn)
                if not state.told.hook then
                    state.told.hook = true
                    util.say("stamina: caught the roll as it began")
                end
            end
        end)
    end)
if not hooked then util.say("stamina: could not hook the roll: " .. tostring(problem)) end

util.onGame(removeBars)     -- left over from before a reload
return stamina

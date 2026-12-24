-- Three tests for the scripting feasibility notes: can a script change these values, and does
-- the game act on them? Values are changed on the running character only. Every change can be undone.
local util = require("util")

local tests = {}

-- ["object|field"] = { object, field, original }
local changed = {}

local function set(object, field, value)
    local key = object:GetFullName() .. "|" .. field
    if not changed[key] then changed[key] = { object = object, field = field, original = object[field] } end
    object[field] = value
end

local function restore(prefix)
    local count = 0
    for key, saved in pairs(changed) do
        if saved.group == prefix then
            if saved.object:IsValid() then
                saved.object[saved.field] = saved.original
                count = count + 1
            end
            changed[key] = nil
        end
    end
    return "put back " .. count .. " values"
end

local function change(group, object, field, value)
    set(object, field, value)
    changed[object:GetFullName() .. "|" .. field].group = group
end

-- The character's attribute set of the given class, such as "MovementAttributeSet".
local function attributes(className)
    local pawn = util.pawn()
    if not pawn then return nil, "no character yet" end
    local found = nil
    pawn.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local one = element:get()
        if one:IsValid() and one:GetClass():GetFName():ToString() == className then found = one end
    end)
    if not found then return nil, "no " .. className .. " on this character" end
    return found, nil, pawn
end

-- ---- 1: more than one roll --------------------------------------------------
local function rollShow()
    local set_, problem, pawn = attributes("MovementAttributeSet")
    if not set_ then return problem end
    local ok, left = pcall(function() return pawn:NumDodgesLeft() end)
    return string.format("charges %.1f of %.1f, cooldown %.2f, rolls left: %s",
        set_.DodgeCharges, set_.MaxDodgeCharges, set_.DodgeCooldown, ok and tostring(left) or "?")
end

local function rollThree()
    local set_, problem = attributes("MovementAttributeSet")
    if not set_ then return problem end
    change("roll", set_, "MaxDodgeCharges", 3)
    change("roll", set_, "DodgeCharges", 3)
    return "now try rolling 3 times in a row. " .. rollShow()
end

-- The game only recharges below 1 + the level of Multi-Roll, so charges given past that are used up for good.
-- Either the level is raised, or the script does the refilling: all at once, a cooldown after the last roll.
local function multiRoll()
    local found = nil
    local pawn = util.pawn()
    if not pawn then return nil, "no character yet" end
    pawn.EnchantmentComponent.Enchantments:ForEach(function(_, element)
        local one = element:get()
        if one:IsValid() and one:GetClass():GetFName():ToString():find("MultiDodge") then found = one end
    end)
    if not found then return nil, "equip armor with Multi-Roll first" end
    return found
end

local function rollLevel()
    local enchantment, problem = multiRoll()
    if not enchantment then return problem end
    local was = enchantment.Level
    change("roll", enchantment, "Level", 5)
    return string.format("Multi-Roll level %d -> %d. Roll once, wait, then count. %s", was, enchantment.Level, rollShow())
end

local rollHeld = nil

local function rollHold(wanted)
  return function()
    local set_, problem = attributes("MovementAttributeSet")
    if not set_ then return problem end
    local _, missing = multiRoll()
    if missing then return missing end
    local before, waited = wanted, 0                      -- charges last seen, seconds since a roll
    change("roll", set_, "MaxDodgeCharges", wanted)
    change("roll", set_, "DodgeCharges", wanted)
    local mine = {}
    rollHeld = mine
    LoopAsync(200, function()
        if rollHeld ~= mine then return true end           -- true ends the loop
        util.onGame(function()
            if rollHeld ~= mine then return end
            local now = attributes("MovementAttributeSet")
            if not now then return end
            if now.MaxDodgeCharges < wanted then now.MaxDodgeCharges = wanted end
            local charges = now.DodgeCharges
            if charges < before then waited = 0 else waited = waited + 0.2 end
            if charges < wanted and waited >= now.DodgeCooldown then
                now.DodgeCharges = wanted
                charges = wanted
            end
            before = charges
        end)
        return false
    end)
    return wanted .. " rolls, refilled a cooldown after your last roll. " .. rollShow()
  end
end

local function rollBack()
    rollHeld = nil
    return restore("roll")
end

-- ---- 2: damage taken ----------------------------------------------------------
-- The game works this value out again from time to time (armor changes, for one), wiping ours. So it is
-- held: looked at five times a second and put back, counting how often the game took it away.
local hold = nil            -- { factor, game = the game's own value, written, times = overwritten }

local function keep()
    local set_ = attributes("HealthAttributeSet")
    if not set_ or not hold then return end
    local now = set_.TakeDamageMultiplier
    if hold.written and math.abs(now - hold.written) < 0.0001 then return end
    if hold.written then hold.times = hold.times + 1 end
    hold.game = now
    set_.TakeDamageMultiplier = now * hold.factor
    hold.written = set_.TakeDamageMultiplier
end

local function damageShow()
    local set_, problem = attributes("HealthAttributeSet")
    if not set_ then return problem end
    local held = hold and string.format(" (game's own %.3f x %s, taken back %d times)", hold.game, hold.factor, hold.times) or ""
    return string.format("damage taken x %.3f%s, health %.0f of %.0f",
        set_.TakeDamageMultiplier, held, set_.Health, set_.MaxHealth)
end

local function damageBack()
    if not hold then return "nothing to put back" end
    local set_, problem = attributes("HealthAttributeSet")
    if set_ and hold.written and math.abs(set_.TakeDamageMultiplier - hold.written) < 0.0001 then
        set_.TakeDamageMultiplier = hold.game
    end
    hold = nil
    return problem or damageShow()
end

local function damageTimes(factor)
    return function()
        damageBack()
        local mine = { factor = factor, game = 0, times = 0 }
        hold = mine
        keep()
        LoopAsync(200, function()
            if hold ~= mine then return true end           -- true ends the loop
            util.onGame(keep)
            return false
        end)
        return "held: get hit, swap your armor, then use Show. " .. damageShow()
    end
end

-- ---- 3: enchantment values --------------------------------------------------
-- The numbers an enchantment's own class adds (not Level and the like, which every enchantment has).
local function numbers(enchantment)
    local names = {}
    local class = enchantment:GetClass()
    while class and class:IsValid() and class:GetFName():ToString() ~= "Enchantment" do
        class:ForEachProperty(function(property)
            if property:IsA(PropertyTypes.FloatProperty) or property:IsA(PropertyTypes.IntProperty) then
                names[#names + 1] = property:GetFName():ToString()
            end
        end)
        class = class:GetSuperStruct()
    end
    return names
end

local function forEachEnchantment(work)
    local pawn = util.pawn()
    if not pawn then return "no character yet" end
    local count = 0
    pawn.EnchantmentComponent.Enchantments:ForEach(function(_, element)
        local one = element:get()
        if one:IsValid() then
            count = count + 1
            work(one, one:GetClass():GetFName():ToString())
        end
    end)
    if count == 0 then return "no enchantments active: equip something enchanted" end
end

local function enchantShow()
    local lines = {}
    local problem = forEachEnchantment(function(enchantment, name)
        local values = {}
        for _, field in ipairs(numbers(enchantment)) do
            values[#values + 1] = string.format("%s %.2f", field, enchantment[field])
        end
        lines[#lines + 1] = name .. ": " .. (#values > 0 and table.concat(values, ", ") or "no numbers of its own")
    end)
    return problem or table.concat(lines, "\n")
end

local function enchantTimes(factor)
    return function()
        -- from the value it came with, so repeats do not stack
        local problem = forEachEnchantment(function(enchantment)
            for _, field in ipairs(numbers(enchantment)) do
                local saved = changed[enchantment:GetFullName() .. "|" .. field]
                local original = saved and saved.original or enchantment[field]
                change("enchant", enchantment, field, original * factor)
            end
        end)
        return problem or enchantShow()
    end
end

-- ---- 4: the out-of-breath effect --------------------------------------------
-- What the game puts on you while a roll recharges: apply and remove it whenever we like.
local SWEAT = "/Script/Dungeons.DodgeRechargingGameplayEffect"

local function effectParts()
    local pawn = util.pawn()
    if not pawn then return nil, "no character yet" end
    local class = StaticFindObject(SWEAT)
    if not class or not class:IsValid() then return nil, "the game has no " .. SWEAT end
    return pawn.AbilitySystem, nil, class
end

local function sweatShow()
    local system, problem, class = effectParts()
    if not system then return problem end
    local moving = attributes("MovementAttributeSet")
    return string.format("out-of-breath effects on you: %d, speed x %.3f",
        system:GetGameplayEffectCount(class, nil, false), moving and moving.SpeedMultiplier or 0)
end

local function sweatApply()
    local system, problem, class = effectParts()
    if not system then return problem end
    system:BP_ApplyGameplayEffectToSelf(class, 1.0, system:MakeEffectContext())
    return "applied. " .. sweatShow()
end

-- The effect runs out by itself after a moment, so to keep it on, put it back as soon as it is gone.
local sweatHeld = nil

local function sweatKeep()
    local system, problem = effectParts()
    if not system then return problem end
    local mine = {}
    sweatHeld = mine
    LoopAsync(100, function()
        if sweatHeld ~= mine then return true end           -- true ends the loop
        util.onGame(function()
            local now, _, class = effectParts()
            if sweatHeld == mine and now and now:GetGameplayEffectCount(class, nil, false) == 0 then
                now:BP_ApplyGameplayEffectToSelf(class, 1.0, now:MakeEffectContext())
            end
        end)
        return false
    end)
    return "kept on until you remove it. " .. sweatShow()
end

local function sweatRemove()
    sweatHeld = nil
    local system, problem, class = effectParts()
    if not system then return problem end
    system:RemoveActiveGameplayEffectBySourceEffect(class, nil, -1)     -- every copy, whoever put it there
    return "removed. " .. sweatShow()
end

-- ---- 5: tired, built from parts ----------------------------------------------
-- The game's effect also stops you moving. This is only what we want of it: slower, and sweating.
local DROPS = "/Game/Effects/ParticleSystems/PlayerGenericVFX/PS_SweatDrops.PS_SweatDrops"
local SLOW = 0.6            -- of the game's own speed
local tired = nil           -- { game = the game's own speed, written, drops = the particles }

local function slow()
    local moving = attributes("MovementAttributeSet")
    if not moving or not tired then return end
    local now = moving.SpeedMultiplier
    if tired.written and math.abs(now - tired.written) < 0.0001 then return end
    tired.game = now
    moving.SpeedMultiplier = now * SLOW
    tired.written = moving.SpeedMultiplier
end

local function tiredOff()
    if not tired then return "not tired" end
    local moving = attributes("MovementAttributeSet")
    if moving and tired.written and math.abs(moving.SpeedMultiplier - tired.written) < 0.0001 then
        moving.SpeedMultiplier = tired.game
    end
    if tired.drops and tired.drops:IsValid() then tired.drops:K2_DestroyComponent(tired.drops) end
    tired = nil
    return "rested"
end

local function tiredOn()
    tiredOff()
    local moving, problem, pawn = attributes("MovementAttributeSet")
    if not moving then return problem end
    local mine = {}
    tired = mine
    slow()
    local shown, why = pcall(function()
        local particles = StaticFindObject(DROPS)
        assert(particles and particles:IsValid(), "the sweat particles are not loaded: roll until you sweat once")
        mine.drops = StaticFindObject("/Script/Engine.Default__GameplayStatics"):SpawnEmitterAttached(
            particles, pawn.RootComponent, FName("None"), { X = 0, Y = 0, Z = 90 },
            { Pitch = 0, Yaw = 0, Roll = 0 }, { X = 1, Y = 1, Z = 1 }, 0, true, 0)
    end)
    LoopAsync(200, function()
        if tired ~= mine then return true end           -- true ends the loop
        util.onGame(slow)
        return false
    end)
    return string.format("tired: speed x %.2f. %s", moving.SpeedMultiplier, shown and "" or ("no drops: " .. tostring(why)))
end

-- ---- 6: the roll icon's sweep --------------------------------------------------
-- Holds the icon's material at a fixed point, to see what each figure looks like. Turn the Movement Mod off first.
-- { how much of the cooldown is done, the grey mode }
local STEPS = { { 0.5, 0 }, { 0.5, 1 }, { 0, 0 }, { 0, 1 }, { 1, 0 }, { 1, 1 } }
local step = 0

local function iconStep()
    local pawn = util.pawn()
    if not pawn then return "no character yet" end
    step = step % #STEPS + 1
    local done, grey = STEPS[step][1], STEPS[step][2]
    local collection = StaticFindObject("/Game/UI/Materials/HotBar2/SlotBig/GameTime.GameTime")
    if not collection or not collection:IsValid() then return "the icons' clock is not loaded" end
    local now = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
        :GetScalarParameterValue(pawn, collection, FName("GameTime"))
    local set = 0
    for _, button in pairs(FindAllOf("UMG_HotbarSlotRoll_C") or {}) do
        if button:IsValid() and button:GetFullName():find("/Engine/Transient", 1, true) then
            local sweep = button.UMG_HotbarIconBasedCooldown
            local material = sweep:IsValid() and sweep.IconDynamicMaterial
            if material and material:IsValid() then
                -- so long that it stands still while you look
                material:SetScalarParameterValue(FName("CooldownDuration"), 100000.0)
                material:SetScalarParameterValue(FName("CooldownReduction"), 0.0)
                material:SetScalarParameterValue(FName("CooldownStart"), now - done * 100000.0)
                material:SetScalarParameterValue(FName("UseGreyIcon"), grey)
                set = set + 1
            end
        end
    end
    return string.format("step %d: %d%% done, grey mode %s, on %d buttons", step, done * 100, grey == 1 and "on" or "off", set)
end

-- ---- the menu ---------------------------------------------------------------
function tests.page()
    return { title = "Tests", items = {
        { label = "Rolls: show", action = rollShow },
        { label = "Rolls: give 3", action = rollThree },
        { label = "Rolls: Multi-Roll level 5", action = rollLevel },
        { label = "Rolls: keep 5 charges", action = rollHold(5) },
        { label = "Rolls: keep 99 charges", action = rollHold(99) },
        { label = "Rolls: put back", action = rollBack },
        { label = "Roll icon: next step", action = iconStep },
        { label = "Sweat: show", action = sweatShow },
        { label = "Sweat: apply", action = sweatApply },
        { label = "Sweat: keep on", action = sweatKeep },
        { label = "Sweat: remove", action = sweatRemove },
        { label = "Tired: on", action = tiredOn },
        { label = "Tired: off", action = tiredOff },
        { label = "Damage taken: show", action = damageShow },
        { label = "Damage taken: a tenth", action = damageTimes(0.1) },
        { label = "Damage taken: five times", action = damageTimes(5) },
        { label = "Damage taken: put back", action = damageBack },
        { label = "Enchantments: show", action = enchantShow },
        { label = "Enchantments: x 5", action = enchantTimes(5) },
        { label = "Enchantments: put back", action = function() return restore("enchant") end },
    } }
end

return tests

-- Change the attack values of the weapon you are holding. Nothing is saved to the game.
local util = require("util")

local weapons = {}

local FIELDS = {
    "Damage", "AttackRange", "CooldownSeconds", "AttackAnimationTimeDurationSeconds",
    "ConeAngleDegrees", "ConeOffsetUnits", "MinRange", "AttackActivationRangeMultiplier",
    "MaxZDiff", "DamageDelaySeconds", "DamageSplashMultiplier", "EffectsPushbackMultiplier",
    "StunMultiplier", "AttackVariantResetMultiplier", "ContinuousDamageInterval",
}

-- ["component|index|field"] = { original = n, written = n }
local changed = {}

local function forEachAttack(work)
    local pawn = util.pawn()
    if not pawn then return "no character yet" end
    local component = pawn.MeleeAttack
    if not component or not component:IsValid() then return "no melee attack on this character" end
    local attacks = component.ActiveAttackVariants
    if #attacks == 0 then attacks = component.ConfiguredAttackVariants end
    local owner = component:GetFullName()
    attacks:ForEach(function(index, element)
        work(owner .. "|" .. index, element:get(), index)
    end)
end

local function show(field)
    local values = {}
    local problem = forEachAttack(function(_, attack, index)
        values[#values + 1] = string.format("%d: %.2f", index, attack[field])
    end)
    return problem or (field .. "  " .. table.concat(values, "   "))
end

-- factor is applied to the value the weapon came with, so repeats do not stack
local function multiply(field, factor)
    local problem = forEachAttack(function(key, attack)
        key = key .. "|" .. field
        local current = attack[field]
        local saved = changed[key]
        local original = current
        -- a value we did not write means the weapon changed: start from the new one
        if saved and saved.written == current then original = saved.original end
        attack[field] = original * factor
        changed[key] = { original = original, written = attack[field] }
    end)
    return problem or show(field)
end

local function restore()
    local count = 0
    local problem = forEachAttack(function(key, attack)
        for _, field in ipairs(FIELDS) do
            local saved = changed[key .. "|" .. field]
            if saved and saved.written == attack[field] then
                attack[field] = saved.original
                count = count + 1
            end
            changed[key .. "|" .. field] = nil
        end
    end)
    return problem or ("restored " .. count .. " values")
end

local function fieldPage(field)
    return function()
        local items = { { label = "Show", action = function() return show(field) end } }
        for _, factor in ipairs({ 0, 0.1, 0.5, 3, 10, 100 }) do
            items[#items + 1] = { label = "x " .. factor, action = function() return multiply(field, factor) end }
        end
        return { title = field, items = items }
    end
end

function weapons.page()
    local items = { { label = "Put everything back", action = restore } }
    for _, field in ipairs(FIELDS) do
        items[#items + 1] = { label = field, page = fieldPage(field) }
    end
    return { title = "Melee weapon", items = items }
end

return weapons

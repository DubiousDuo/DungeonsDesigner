-- Three tests for Other Information/Scripting Feasibility.md: can a script change these values, and does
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

-- ---- 2: does a changed value stick ------------------------------------------
local function damageShow()
    local set_, problem = attributes("HealthAttributeSet")
    if not set_ then return problem end
    return string.format("damage taken x %.3f, health %.0f of %.0f", set_.TakeDamageMultiplier, set_.Health, set_.MaxHealth)
end

local function damageTimes(factor)
    return function()
        local set_, problem = attributes("HealthAttributeSet")
        if not set_ then return problem end
        change("damage", set_, "TakeDamageMultiplier", factor)
        return "get hit, swap your armor, then use Show. " .. damageShow()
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

-- ---- the menu ---------------------------------------------------------------
function tests.page()
    return { title = "Tests", items = {
        { label = "Rolls: show", action = rollShow },
        { label = "Rolls: give 3", action = rollThree },
        { label = "Rolls: put back", action = function() return restore("roll") end },
        { label = "Damage taken: show", action = damageShow },
        { label = "Damage taken: x 0.1", action = damageTimes(0.1) },
        { label = "Damage taken: x 5", action = damageTimes(5) },
        { label = "Damage taken: put back", action = function() return restore("damage") end },
        { label = "Enchantments: show", action = enchantShow },
        { label = "Enchantments: x 5", action = enchantTimes(5) },
        { label = "Enchantments: put back", action = function() return restore("enchant") end },
    } }
end

return tests

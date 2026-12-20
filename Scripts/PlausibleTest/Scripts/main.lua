-- PlausibleTest: a test mod for three things the design doc depends on. The first time you open your inventory (or
-- the mission map) it: adds 100 emeralds, puts one copy of an item you already carry in your stash, and puts a
-- speed effect on you for a minute. The emeralds and the item are saved to your character.
-- Each thing is tried once, ever: it is written to tried.txt before it is attempted, so one that crashes the game
-- is not attempted again. What happened is written to results.txt beside enabled.txt.
-- Hooks only: no key binds, no loops.

local UEHelpers = require("UEHelpers")

local EMERALDS = 100
local SECONDS = 60
local SPEED_EFFECTS = { "SwiftnessPotionGameplayEffect", "SwiftfootedGameplayEffect", "BootsOfSwiftnessGameplayEffect",
    "SweetBerrySwiftnessGameplayEffect" }
local INSTANT = 0       -- EGameplayEffectDurationType: an instant effect changes the value for good, so skip it
local FIXED = 0         -- EGameplayEffectMagnitudeCalculation: a plain number, which can be changed

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function say(text)
    print("[PlausibleTest] " .. text .. "\n")
    local file = io.open(folder .. "results.txt", "a")
    if file then
        file:write(text, "\n")
        file:close()
    end
end

local function valid(object)
    return object ~= nil and object:IsValid()
end

local function tried(step)
    local file = io.open(folder .. "tried.txt", "r")
    if not file then return false end
    local all = "\n" .. file:read("*a"):gsub("\r", "")
    file:close()
    return all:find("\n" .. step .. "\n", 1, true) ~= nil
end

-- Note it down first. If it cannot be noted, do not do it: it might then repeat for ever.
local function mark(step)
    local file = io.open(folder .. "tried.txt", "a")
    if not file then return false end
    file:write(step, "\n")
    file:close()
    return true
end

local function idOf(itemId)
    return itemId.SerializedId:ToString()
end

-- ---- 1: emeralds -------------------------------------------------------------
-- What the game itself calls emeralds: ask whatever on screen or in camp counts them.
local function emeraldId()
    for _, class in ipairs({ "CurrencyCounterWidgetBase", "MerchantCurrencyComponent" }) do
        for _, found in pairs(FindAllOf(class) or {}) do
            local ok, name = pcall(function() return idOf(found:GetCurrencyItemId()) end)
            if ok and name:lower():find("emerald") then return name end
        end
    end
    return nil
end

local function emeralds(pawn)
    local wallet = pawn.WalletComponent
    if not valid(wallet) then return say("emeralds: your character has no wallet") end
    local known = emeraldId()
    local name = known or "Emerald"
    local kind = { SerializedId = FName(name) }
    local before = wallet:Balance(kind)
    say("emeralds: '" .. name .. "'" .. (known and "" or " (my guess)") .. ", you hold " .. tostring(before))
    if not known and before <= 0 then return say("emeralds: not added, the name is unsure") end
    if not mark("emeralds") then return say("emeralds: could not write tried.txt") end
    say("emeralds: adding " .. EMERALDS)
    wallet:ClientAdd(kind, EMERALDS, 0)
    say("emeralds: now " .. tostring(wallet:Balance(kind)))
end

-- ---- 2: an item --------------------------------------------------------------
local function carried(stash)
    local list = {}
    stash.InventorySlots:ForEach(function(_, element)
        local slot = element:get()
        if valid(slot) and valid(slot.Item) then list[#list + 1] = slot.Item end
    end)
    return list
end

-- Something without armor perks is preferred, since the copy is given no perks or enchantments.
local function original(list)
    for _, item in ipairs(list) do
        local data = item.Item
        if data.ArmorProperties:GetArrayNum() == 0 then return data end
    end
    return nil
end

local function item(pawn)
    local stash = pawn.ItemStashComponent
    if not valid(stash) then return say("item: your character has no stash") end
    local list = carried(stash)
    local data = original(list)
    if not data then return say("item: no weapon or artifact in your inventory to copy; keep one unequipped") end
    local name, power, rarity = idOf(data.ItemId), data.ItemPower, data.Rarity
    say(string.format("item: copying '%s' (power %.2f, rarity %d), %d items carried", name, power, rarity, #list))
    if not mark("item") then return say("item: could not write tried.txt") end
    say("item: adding")
    stash:ClientAddItem({ ItemId = { SerializedId = FName(name) }, ItemPower = power, Rarity = rarity })
    say("item: now " .. #carried(stash) .. " items carried")
end

-- ---- 3: a speed effect -------------------------------------------------------
local function movement(pawn)
    local found = nil
    pawn.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local one = element:get()
        if valid(one) and one:GetClass():GetFName():ToString() == "MovementAttributeSet" then found = one end
    end)
    return found
end

local function speed(pawn)
    local moving = movement(pawn)
    local walking = pawn.CharacterMovement
    return moving and moving.SpeedMultiplier or 0, valid(walking) and walking.MaxWalkSpeed or 0
end

-- Put one effect on, lasting a minute if its length is a plain number. True if it made you faster.
local function try(pawn, name)
    local class = StaticFindObject("/Script/Dungeons." .. name)
    local effect = StaticFindObject("/Script/Dungeons.Default__" .. name)
    if not valid(class) or not valid(effect) then return say("effect " .. name .. ": not in the game") end
    local policy = effect.DurationPolicy
    if policy == INSTANT then return say("effect " .. name .. ": skipped, it changes values for good") end
    local length = effect.DurationMagnitude
    local fixed = length.MagnitudeCalculationType == FIXED
    local kept = fixed and length.ScalableFloatMagnitude.Value
    local system = pawn.AbilitySystem
    local speedBefore, walkBefore = speed(pawn)
    say(string.format("effect %s: applying (lasts: policy %d, kind %d, %s s)", name, policy,
        length.MagnitudeCalculationType, tostring(kept)))
    if fixed then length.ScalableFloatMagnitude.Value = SECONDS end
    local ok, problem = pcall(function()
        system:BP_ApplyGameplayEffectToSelf(class, 1.0, system:MakeEffectContext())
    end)
    if fixed then length.ScalableFloatMagnitude.Value = kept end
    if not ok then return say("effect " .. name .. " failed: " .. tostring(problem)) end
    local speedAfter, walkAfter = speed(pawn)
    say(string.format("effect %s: speed x %.3f -> %.3f, walk speed %.0f -> %.0f", name, speedBefore, speedAfter,
        walkBefore, walkAfter))
    if speedAfter > speedBefore + 0.001 or walkAfter > walkBefore + 1 then return true end
    system:RemoveActiveGameplayEffectBySourceEffect(class, nil, -1)
    return false
end

local function effect(pawn)
    if not mark("effect") then return say("effect: could not write tried.txt") end
    for _, name in ipairs(SPEED_EFFECTS) do
        local ok, faster = pcall(try, pawn, name)
        if not ok then say("effect " .. name .. " failed: " .. tostring(faster)) end
        if ok and faster then return say("effect: you are faster, from " .. name) end
    end
    say("effect: none of them made you faster")
end

-- ---- 4: a look at how the game holds its equipment and enchantments (reads only, changes nothing) --------------
local function shown(value)
    local ok, text = pcall(function() return type(value) == "userdata" and value:ToString() or tostring(value) end)
    return ok and text or "?"
end

local function survey(pawn)
    if not mark("survey") then return say("survey: could not write tried.txt") end
    local stash = pawn.ItemStashComponent
    local ok, problem = pcall(function()
        local count = 0
        stash.EquipmentSlots:ForEach(function(key, slot)
            count = count + 1
            local box, has = slot:get(), "empty"
            if valid(box) and valid(box.Item) then has = idOf(box.Item.Item.ItemId) end
            say(string.format("survey: equipment slot %s holds %s", shown(key:get()), has))
        end)
        say("survey: " .. count .. " equipment slots")
    end)
    if not ok then say("survey: slots failed: " .. tostring(problem)) end
    ok, problem = pcall(function()
        local finder = StaticFindObject("/Script/Dungeons.Default__EnchantmentAssetFinder")
        if not valid(finder) then return say("survey: no enchantment finder") end
        local paths = finder.EnchantmentAssetPaths
        say("survey: the enchantment finder lists " .. paths:GetArrayNum() .. " paths")
        local shownCount = 0
        paths:ForEach(function(_, path)
            shownCount = shownCount + 1
            if shownCount <= 6 then say("survey:   " .. shown(path:get())) end
        end)
    end)
    if not ok then say("survey: enchantment finder failed: " .. tostring(problem)) end
end

-- ---- running them ------------------------------------------------------------
local STEPS = { { "emeralds", emeralds }, { "item", item }, { "effect", effect }, { "survey", survey } }
local ran = false

local function run(why)
    if ran then return end
    local controller = UEHelpers.GetPlayerController()
    if not valid(controller) or not valid(controller.Pawn) then return end      -- no character yet: next time
    ran = true
    local told = false
    for _, step in ipairs(STEPS) do
        if not tried(step[1]) then
            if not told then
                say("-- " .. why .. " " .. os.date("%H:%M:%S"))
                told = true
            end
            local ok, problem = pcall(step[2], controller.Pawn)
            if not ok then say(step[1] .. " failed: " .. tostring(problem)) end
        end
    end
    if told then say("done") end
end

for _, trigger in ipairs({ "OnInventoryOpened", "OnMissionSelectOpened" }) do
    local ok, problem = pcall(RegisterHook, "/Script/Dungeons.HintManager:" .. trigger, function()
        local fine, trouble = pcall(run, trigger)
        if not fine then say(trigger .. " failed: " .. tostring(trouble)) end
    end)
    if not ok then say("could not hook " .. trigger .. ": " .. tostring(problem)) end
end

say("ready")

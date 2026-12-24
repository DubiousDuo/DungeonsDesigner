-- Try other potions, and brews of our own. Results go to "Potion results.txt", beside the Scripts folder.
-- The potion has an item slot of its own. This puts one of the game's other potions in it, the ones that otherwise only drop on the ground.
-- A brew is one of the game's effects (the one a pet gets from a Box of Hearts) that is given other numbers for a moment, while it is put on you.
-- The ground potions have no cooldown of their own (they are used up when picked up), so in the slot they would never run out. After a drink
-- the slot gets the health potion's cooldown here, in the game's own way: an effect on you that carries the slot's own cooldown tag.
-- Nothing is saved, and a new map gives you the normal potion again. Only while something is on, it looks at the slot a few times a second.
local UEHelpers = require("UEHelpers")
local util = require("util")
local menu = require("menu")

local potions = {}

-- What a brew does. 1.5 is 50% more, 0.25 is 75% less. "taken" is the damage you take.
local BREWS = {
    { name = "Berserker Brew", seconds = 30, melee = 1.5, ranged = 0.25 },
    { name = "Sniper Brew", seconds = 30, melee = 0.25, ranged = 1.5 },
    { name = "Stone Skin Brew", seconds = 30, taken = 0.5, speed = 0.7 },
}
local POTIONS = {                       -- as the game calls them, and as you see them
    { "StrengthPotion", "Strength Potion" }, { "SwiftnessPotion", "Swiftness Potion" }, { "BackstabbersBrew", "Shadow Brew" },
    { "BurningBrewPotion", "Burning Brew" }, { "DefensePotion", "Oakwood Brew" }, { "IcePotion", "Sweet Brew" },
    { "DenseBrewPotion", "Dense Brew" }, { "WaterBreathingPotion", "Water Breathing" },
}
local NORMAL = { "HealthPotion", "Health Potion" }
local EFFECT = "BoxOfHeartsGameplayEffect"
local PARTS = {                         -- the number on you, where it is kept, and what it is called in a brew
    { "MeleeAttackDamageMultiplier", "MeleeAttributeSet", "melee" }, { "RangedAttackDamageMultipler", "RangedAttributeSet", "ranged" },
    { "TakeDamageMultiplier", "HealthAttributeSet", "taken" }, { "SpeedMultiplier", "MovementAttributeSet", "speed" },
    { "MeleeAttackSpeedMultiplier", "MeleeAttributeSet", "melee speed" }, { "RangedAttackSpeedMultiplier", "RangedAttributeSet", "ranged speed" },
}
local SLOT = 0                          -- ESlotType: HealthPotion
local REFILL = 30                       -- seconds until an empty slot gets its potion again

local folder = (package.searchpath("potions", package.path) or ""):gsub("\\", "/"):match("^(.*)/Scripts/")
local inSlot = NORMAL                   -- what we put there
local withDrink = nil                   -- the brew you get on top when you drink
local watch = nil                       -- the look at the slot that is going on

local function stop(why) error(why, 0) end
local function valid(object) return type(object) == "userdata" and object:IsValid() end

local function note(text)
    local file = folder and io.open(folder .. "/Potion results.txt", "a")
    if not file then return end
    file:write(os.date("%H:%M:%S "), (text:gsub("\n", " / ")), "\n")
    file:close()
end

local function tell(text)
    note(text)
    menu.tell(text)
end

local function me() return util.pawn() or stop("no character yet") end

local function slotOf(pawn)
    local slot = pawn:GetItemSlotOfType(SLOT, 0)
    return valid(slot) and slot or stop("the potion slot was not found")
end

-- Does the work this many frames from now. A mistake is written down and shown.
local function after(frames, work)
    ExecuteInGameThreadAfterFrames(frames, function()
        local ok, why = pcall(work)
        if not ok then
            watch, inSlot, withDrink = nil, NORMAL, nil
            tell("stopped: " .. tostring(why))
        end
    end)
end

local function later(seconds, work)
    local due = os.clock() + seconds
    local function look() if os.clock() < due then after(5, look) else work() end end
    after(5, look)
end

-- The game's own clock, which stands still while it is paused. nil if it can't be read.
local function gameTime(pawn)
    local ok, now = pcall(function() return StaticFindObject("/Script/Engine.Default__GameplayStatics"):GetTimeSeconds(pawn) end)
    return ok and type(now) == "number" and now or nil
end

-- The six numbers on you, as text and as a table.
local function numbers(pawn)
    local sets, found, text = {}, {}, {}
    pawn.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local one = element:get()
        if valid(one) then sets[one:GetClass():GetFName():ToString()] = one end
    end)
    for _, part in ipairs(PARTS) do
        local set = sets[part[2]]
        found[part[3]] = set and set[part[1]]
        text[#text + 1] = part[3] .. " " .. (found[part[3]] and string.format("%.2f", found[part[3]]) or "?")
    end
    return found, table.concat(text, ", ")
end

local function describe(slot)
    local item = slot:GetItem()
    local name = valid(item) and item.ItemIdName:ToString() or "nothing"
    return string.format("%s, count %d, cooldown %.1f of %.1f s", name, slot:GetCount(), slot:GetCooldownSecondsRemaining(), slot:GetCooldownSecondsDuration()), name
end

-- What the game itself says about using it. A potion that can't be used, or that counts as passive, is drawn faded.
local function usable(slot)
    local item = slot:GetItem()
    if not valid(item) then return "nothing to use" end
    local function ask(work)
        local ok, answer = pcall(work)
        return ok and tostring(answer) or "?"
    end
    local library = StaticFindObject("/Script/Dungeons.Default__ItemFunctionLibrary")
    return string.format("usable: slot says %s, potion says %s. Passive: %s, busy: %s",
        ask(function() return slot:CanActivateSlot() end), ask(function() return item:CanActivate() end),
        ask(function() return library:GetIsPassiveForItemType({ SerializedId = FName(item.ItemIdName:ToString()) }) end),
        ask(function() return slot:IsBusy() end))
end

-- ---- brews -------------------------------------------------------------------------------------------------
-- The effect gets our numbers, is put on you, and has its own numbers back before anything else happens.
local function pour(brew)
    local pawn = me()
    local system = pawn.AbilitySystem
    local class, template = StaticFindObject("/Script/Dungeons." .. EFFECT), StaticFindObject("/Script/Dungeons.Default__" .. EFFECT)
    if not valid(system) or not valid(class) or not valid(template) then stop("the effect was not found") end
    local _, had = numbers(pawn)
    local undo, wrote = {}, {}
    -- where: a function that gets the place again each time, because what the game hands over is only good for a moment
    local function set(where, field, value)
        undo[#undo + 1] = { where, field, where()[field] }
        where()[field] = value
        if math.abs(where()[field] - value) > 0.001 then stop("a number did not stick: " .. field) end
    end
    local ok, why = pcall(function()
        if template.Modifiers:GetArrayNum() ~= #PARTS then stop("the effect looks different than expected") end
        local function number(i)
            local found = nil
            template.Modifiers:ForEach(function(index, element) if index == i then found = element:get() end end)
            return found
        end
        for i, part in ipairs(PARTS) do
            local readable, called = pcall(function() return number(i).Attribute.AttributeName:ToString() end)
            if not readable then note("   cannot read the name of number " .. i .. ", going by the order") end
            if readable and called ~= part[1] then stop("number " .. i .. " of the effect is " .. called) end
            local value = brew[part[3]] or 1
            if part[3] == "taken" then value = 1 / value end                    -- the effect divides by this one
            local function magnitude() return number(i).ModifierMagnitude end
            set(magnitude, "MagnitudeCalculationType", 0)                       -- 0: a plain number
            set(function() return magnitude().ScalableFloatMagnitude end, "Value", value)
            wrote[#wrote + 1] = string.format("%.2f", value)
        end
        set(function() return template end, "DurationPolicy", 2)                -- 2: ends by itself
        set(function() return template.DurationMagnitude end, "MagnitudeCalculationType", 0)
        set(function() return template.DurationMagnitude.ScalableFloatMagnitude end, "Value", brew.seconds)
        system:RemoveActiveGameplayEffectBySourceEffect(class, nil, -1)         -- only one brew at a time
        system:BP_ApplyGameplayEffectToSelf(class, 1.0, system:MakeEffectContext())
    end)
    for i = #undo, 1, -1 do pcall(function() undo[i][1]()[undo[i][2]] = undo[i][3] end) end
    if not ok then stop(tostring(why)) end

    local function count() return system:GetGameplayEffectCount(class, nil, false) end
    local _, has = numbers(pawn)
    note(string.format("%s for %d seconds (wrote %s)", brew.name, brew.seconds, table.concat(wrote, ", ")))
    note("   before: " .. had)
    note("   after:  " .. has .. ". Effects on you: " .. count())
    local mark = {}
    potions.last = mark
    local started, finish = gameTime(pawn), nil
    finish = function()
        if potions.last ~= mark or not valid(pawn) or not valid(system) then return end
        local now_ = gameTime(pawn)
        if started and now_ and now_ < started + brew.seconds + 1 then return later(1, finish) end       -- the game was paused
        local left = count()
        if left > 0 then system:RemoveActiveGameplayEffectBySourceEffect(class, nil, -1) end        -- it should be gone by now
        local _, now = numbers(pawn)
        note("   over:   " .. now .. (left > 0 and ". It did not end by itself, taken off" or ". It ended by itself"))
        menu.tell(brew.name .. " is over")
    end
    later(brew.seconds + 1, finish)
    return brew.name .. ", " .. brew.seconds .. " seconds"
end

-- ---- the cooldown ------------------------------------------------------------------------------------------
-- As long as the health potion's, with your gear's bonuses for it.
local function cooldownLength(pawn)
    local seconds, factor = nil, 1
    pcall(function()
        local library = StaticFindObject("/Script/Dungeons.Default__ItemFunctionLibrary")
        seconds = library:GetDefaultCooldownForItemType({ SerializedId = FName(NORMAL[1]) })
    end)
    pawn.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local one = element:get()
        if valid(one) and one:GetClass():GetFName():ToString() == "ItemAttributeSet" then factor = one.PotionCooldownMultiplier end
    end)
    note(string.format("   the health potion's cooldown: %s s, times %.2f", tostring(seconds), factor))
    if not seconds or seconds <= 0 then seconds = REFILL end
    return math.max(1, math.min(seconds * factor, 120))
end

-- The slot counts as cooling down while anything on you carries its tag. This effect is a leftover that the game never uses, with nothing in it
-- but one tag, so it can keep our tag and our time until the game closes.
local LEFTOVER, SLOT_TAG = "EmeraldShieldGameplayEffect", "Cooldown.SlotHealthPotion"

local function coolDown(pawn)
    local seconds = cooldownLength(pawn)
    note(string.format("   starting a cooldown of %.1f s", seconds))               -- written first: if the game crashes here, this is the last line
    local ok, why = pcall(function()
        local system = pawn.AbilitySystem
        local class, template = StaticFindObject("/Script/Dungeons." .. LEFTOVER), StaticFindObject("/Script/Dungeons.Default__" .. LEFTOVER)
        if not valid(system) or not valid(class) or not valid(template) then stop("the leftover effect was not found") end
        if template.Modifiers:GetArrayNum() ~= 0 or template.Executions:GetArrayNum() ~= 0 then stop("the leftover effect is not empty") end
        local function tags() return template.InheritableOwnedTagsContainer.CombinedTags end
        if tags().GameplayTags:GetArrayNum() ~= 1 then stop("the leftover effect has other tags than expected") end
        if tags().GameplayTags[1].TagName:ToString() ~= SLOT_TAG then
            tags().GameplayTags[1].TagName = FName(SLOT_TAG)
            if tags().ParentTags:GetArrayNum() == 1 then tags().ParentTags[1].TagName = FName("Cooldown") end
            if tags().GameplayTags[1].TagName:ToString() ~= SLOT_TAG then stop("the tag did not stick") end
        end
        template.DurationPolicy = 2                                             -- 2: ends by itself
        template.DurationMagnitude.MagnitudeCalculationType = 0                 -- 0: a plain number
        template.DurationMagnitude.ScalableFloatMagnitude.Value = seconds
        if math.abs(template.DurationMagnitude.ScalableFloatMagnitude.Value - seconds) > 0.001 then stop("the time did not stick") end
        system:BP_ApplyGameplayEffectToSelf(class, 1.0, system:MakeEffectContext())
    end)
    if not ok then note("   that failed: " .. tostring(why)) end
    after(15, function()
        if not valid(pawn) then return end
        local slot = slotOf(pawn)
        if slot:IsOnCooldown() then return note("   the slot is cooling down: " .. describe(slot)) end
        note("   the slot did not cool down, so it is emptied and filled again later")
        slot:Clear()
    end)
    return seconds
end

-- ---- the slot ----------------------------------------------------------------------------------------------
local function fill(slot, potion)
    slot:EquipItem({ ItemId = { SerializedId = FName(potion[1]) }, ItemPower = 1.0, Rarity = 0 }, 1, 1)        -- 1 of it, from the inventory
end

-- The game counts the ground potions as passive items, and the button fades those all the time. The button only passes a fade on when its own
-- answer changes, so setting the two parts that draw it stays. They then fade only while you can't drink, like with the health potion.
local function unfade(mine, slot)
    local ok, why = pcall(function()
        if not mine.buttons or not valid(mine.buttons[1]) then
            if mine.searches >= 3 or os.clock() < mine.search then return end
            mine.search, mine.searches, mine.buttons = os.clock() + 3, mine.searches + 1, {}
            local name = slot:GetFullName()
            for _, one in pairs(FindAllOf("UMG_HotbarSlotItemSlot_C") or {}) do
                if valid(one) and valid(one.ItemSlot) and one.ItemSlot:GetFullName() == name then mine.buttons[#mine.buttons + 1] = one end
            end
            note("   potion buttons found: " .. #mine.buttons)
        end
        local faded = valid(slot:GetItem()) and not slot:CanActivateSlot()
        for _, one in ipairs(mine.buttons) do
            if valid(one) and one.UMG_HotbarCooldown.Disabled ~= faded then
                one.UMG_HotbarCooldown:SetDisabled(faded)
                one.UMG_HotbarSlotGeneric:SetDisabled(faded)
                note(string.format("   button set to %s, it now says %s", faded and "faded" or "normal",
                    one.UMG_HotbarCooldown.Disabled and "faded" or "normal"))
            end
        end
    end)
    if not ok and not mine.noButton then
        mine.noButton = true
        note("   the button could not be changed: " .. tostring(why))
    end
end

-- Looks at the slot 12 times a second or so: was something drunk, and does it have to be filled again?
local function effectOf(pawn, item)            -- how many of this potion's effects are on you
    local count = 0
    if valid(item) then pcall(function() count = pawn.AbilitySystem:GetGameplayEffectCount(item.Effect, nil, false) end) end
    return count
end

local function look(mine)
    if watch ~= mine then return end
    local pawn = util.pawn()
    if not pawn or not valid(mine.pawn) or pawn:GetFullName() ~= mine.name then
        watch, inSlot, withDrink = nil, NORMAL, nil
        return tell("New map or character: the normal potion again")
    end
    local slot = slotOf(pawn)
    local text, name = describe(slot)
    local cooling, count = slot:IsOnCooldown(), slot:GetCount()
    local other = mine.item ~= NORMAL[1] and mine.item ~= "nothing"
    local effect = other and name == mine.item and effectOf(pawn, slot:GetItem()) or 0
    local how = mine.used and "the slot said so" or effect > mine.effect and "its effect started"
        or count < mine.count and "one less" or name == "nothing" and mine.item ~= "nothing" and "it is gone"
        or not other and cooling and not mine.cooling and "it cools down"
    if mine.ready and how and os.clock() > mine.quiet then
        mine.quiet = os.clock() + 2                                             -- several signs of the same drink
        note(string.format("drank %s (%s). Slot now: %s", mine.item, how, text))
        if withDrink then menu.tell(pour(withDrink)) end
        if other and not cooling and name ~= "nothing" then
            local seconds = coolDown(pawn)
            if not withDrink then menu.tell(string.format("Next one in %.0f seconds", seconds)) end
        end
        later(1, function()
            if not valid(pawn) then return end
            local _, now = numbers(pawn)
            note("   a second later: " .. now .. ". Slot: " .. describe(slotOf(pawn)))
        end)
    end
    if name == "nothing" and mine.ready and not mine.refill then
        mine.refill = os.clock() + REFILL
        menu.tell("Empty. A new one in " .. REFILL .. " seconds")
    elseif mine.refill and os.clock() > mine.refill then
        mine.refill, mine.ready = nil, false
        fill(slot, inSlot)
        mine.settle = os.clock() + 1
        note("filled again")
    end
    if not mine.ready and not mine.refill and os.clock() > mine.settle then mine.ready = true end       -- a new item takes a moment to arrive
    mine.cooling, mine.count, mine.item, mine.effect, mine.used = cooling, count, name, effect, false
    if not mine.noButton then unfade(mine, slot) end
    after(10, function() look(mine) end)
end

local function begin()
    if not ExecuteInGameThreadAfterFrames then stop("this UE4SS cannot wait") end
    local pawn = me()
    local slot = slotOf(pawn)
    local _, name = describe(slot)
    watch = { pawn = pawn, name = pawn:GetFullName(), slotName = slot:GetFullName(), cooling = false, count = 0, item = name, ready = false, settle = os.clock() + 1,
        effect = 0, quiet = 0, used = false, search = 0, searches = 0 }
    local mine = watch
    after(1, function() look(mine) end)
end

local function put(potion)
    return function()
        local slot = slotOf(me())
        note(string.format("---- putting %s in the slot. It was: %s", potion[2], describe(slot)))
        fill(slot, potion)
        inSlot = potion
        begin()
        local mine = watch
        later(1, function()
            if watch ~= mine then return end            -- another one was chosen meanwhile
            local text, name = describe(slotOf(me()))
            note(usable(slotOf(me())))
            tell(name == potion[1] and potion[2] .. " is in the slot.\nDrink it." or "It did not work. In the slot: " .. text)
        end)
        return "Putting it in the slot."
    end
end

local function drinkToo(brew)
    return function()
        withDrink = withDrink ~= brew and brew or nil
        note(withDrink and "---- drinking now also gives " .. brew.name or "---- drinking is normal again")
        if not withDrink then return "Drinking is normal again" end
        if not watch then begin() end
        return "Drink your potion:\nyou get " .. brew.name .. " too"
    end
end

-- Uses what is in the slot. "press" is what the potion key does. "use" goes round the slot and asks the potion itself.
local function drink(way)
    return function()
        local pawn, controller = me(), util.controller() or stop("no player yet")
        local slot = slotOf(pawn)
        local text = describe(slot)
        local before, had = numbers(pawn)
        note(string.format("---- drinking (%s): %s", way, text))
        note("   " .. usable(slot))
        note("   before: " .. had)
        if way == "press" then
            controller:SetWantsToActivateSlot(SLOT, 0, true)
            after(12, function() if valid(controller) then controller:SetWantsToActivateSlot(SLOT, 0, false) end end)
        else
            local item = slot:GetItem()
            if not valid(item) then stop("the slot is empty") end
            item:ActivateServer({})
        end
        later(1, function()
            if not valid(pawn) then return end
            local now, has = numbers(pawn)
            note("   after:  " .. has .. ". Slot: " .. describe(slotOf(pawn)))
            local changed = {}
            for _, part in ipairs(PARTS) do
                local was, is = before[part[3]], now[part[3]]
                if was and is and math.abs(was - is) > 0.005 then changed[#changed + 1] = string.format("%s %.2f to %.2f", part[3], was, is) end
            end
            tell(#changed > 0 and "It did something:\n" .. table.concat(changed, ", ") or "None of your six numbers changed.\nDid you see anything?")
        end)
        return "Drinking..."
    end
end

local function show()
    local pawn = me()
    local slot = slotOf(pawn)
    local text, use = describe(slot), usable(slot)
    local _, now = numbers(pawn)
    note("the slot: " .. text .. ". " .. use)
    note("you: " .. now)
    return "Slot: " .. text .. "\n" .. use .. "\n" .. now
end

-- The game reports every use of an item slot to its hint manager, and whether it worked. Called only then, so it costs nothing the rest of the time.
-- Needed because a potion's effect does not start again when you drink while it still runs: it only lasts longer.
local told, whyNot = pcall(RegisterHook, "/Script/Dungeons.HintManager:OnSlotActivated", function(_, slot, worked)
    if not watch then return end
    local ok, ours = pcall(function() return worked:get() and slot:get():GetFullName() == watch.slotName end)
    if ok and ours then watch.used = true end
end)
if not told then util.say("potions: the game's own message is not there: " .. tostring(whyNot)) end

function potions.page()
    local items = {}
    for _, brew in ipairs(BREWS) do items[#items + 1] = { label = brew.name .. ", now", action = function() return pour(brew) end } end
    for _, brew in ipairs(BREWS) do items[#items + 1] = { label = "Drinking also gives " .. brew.name .. ", on or off", action = drinkToo(brew) } end
    for _, potion in ipairs(POTIONS) do items[#items + 1] = { label = "Slot: " .. potion[2], action = put(potion) } end
    items[#items + 1] = { label = "Slot: Health Potion again", action = put(NORMAL) }
    items[#items + 1] = { label = "Show what I have", action = show }
    items[#items + 1] = { label = "Drink it, like the potion key", action = drink("press") }
    items[#items + 1] = { label = "Drink it, second way", action = drink("use") }
    return { title = "Potions", items = items }
end

return potions

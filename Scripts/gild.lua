-- Test tools for enchantment levels, on the F2 menu:
--   * gild an equipped item with any enchantment, at level I to V, using the game's own GildItem
--   * write down what every enchantment says about itself at levels I to V
-- Gilding changes your save, and nothing here takes it off again: back the save up first.
local util = require("util")

local gild = {}

local SLOTS = {     -- the inventory screen's three gear boxes
    { name = "armor", widget = "ArmorSlotWidget" },
    { name = "melee weapon", widget = "MeleeSlotWidget" },
    { name = "ranged weapon", widget = "RangedSlotWidget" },
}
local ROMAN = { "I", "II", "III", "IV", "V" }
local NETHERITE = 3         -- EEnchantmentSource: how the game marks a gilded enchantment
local slot, level = 1, 3

local folder = (package.searchpath("gild", package.path) or ""):gsub("\\", "/"):match("^(.*)/Scripts/")

local function valid(object)
    return object ~= nil and object:IsValid()
end

local function game()
    return StaticFindObject("/Script/Dungeons.Default__Enchantment")
end

-- Every enchantment the game knows, as { id, name }. The names are the game's internal ones.
local function kinds()
    local list = {}
    StaticFindObject("/Script/Dungeons.EEnchantmentTypeID"):ForEachName(function(label, value)
        local name = label:ToString():match("([^:]+)$")
        if value > 0 and not name:find("MAX$") and name ~= "Last" then list[#list + 1] = { id = value, name = name } end
    end)
    return list
end

-- The item in the chosen box, or nothing and why.
local function item()
    for _, hud in pairs(FindAllOf("UMG_InventoryHUD_C") or {}) do
        if valid(hud) and hud:IsVisible() then
            local box = hud[SLOTS[slot].widget]
            local found = valid(box) and valid(box.UMG_InventoryGenericSlot) and box.UMG_InventoryGenericSlot.InventoryItem
            if found and valid(found) then return found end
            return nil, "no " .. SLOTS[slot].name .. " equipped"
        end
    end
    return nil, "open your inventory first"
end

local function written(enchantment)
    return string.format("id %d level %d, category %d, source %d, points %d", enchantment.TypeID, enchantment.Level,
        enchantment.Category, enchantment.Source, enchantment.InvestedPoints)
end

-- What the game has stored on the item: written to the log in full.
local function show()
    local found, why = item()
    if not found then return why end
    local data = found.Item
    data.Enchantments:ForEach(function(index, element)
        util.say("item: slot " .. index .. ": " .. written(element:get()))
    end)
    local gilded = found:IsNetherite()
    if gilded then util.say("item: gilded: " .. written(data.NetheriteEnchantData)) end
    return (gilded and "gilded" or "not gilded") .. "; details are in UE4SS.log"
end

local function put(kind)
    local found, why = item()
    if not found then return why end
    if found:IsNetherite() then
        return "your " .. SLOTS[slot].name .. " is already gilded, and the game will not gild it again: pick another item"
    end
    -- as the game's own gildings are stored: no category and no points
    local done = found:GildItem({ TypeID = kind.id, Level = level, Category = 0, Source = NETHERITE, InvestedPoints = 0 })
    util.say("item: GildItem(" .. kind.name .. " " .. level .. ") said " .. tostring(done))
    if not done then return "the game refused to gild that item" end
    return "gilded your " .. SLOTS[slot].name .. " with " .. kind.name .. " " .. ROMAN[level]
        .. ": close and reopen the inventory"
end

local function choose()
    local list = kinds()
    table.sort(list, function(a, b) return a.name < b.name end)
    local items = {}
    for _, kind in ipairs(list) do
        items[#items + 1] = { label = kind.name, action = function() return put(kind) end }
    end
    return { title = "Gild " .. SLOTS[slot].name .. " at " .. ROMAN[level], items = items }
end

-- The game is asked for each enchantment's effect text at each level. A level it has no number for may crash it,
-- so every answer is saved the moment it comes, and running this again carries on past the one that did it.
local function describe()
    local path = folder .. "/level-texts.txt"
    local done = {}
    local old = io.open(path, "r")
    if old then
        for line in old:lines() do
            local id = tonumber(line:match("^(%d+)"))
            if id then done[id] = true end
        end
        old:close()
    end
    local out = assert(io.open(path, "a"))
    local function add(text)
        out:write(text)
        out:flush()
    end
    add("\n")
    local count = 0
    for _, kind in ipairs(kinds()) do
        if not done[kind.id] then
            count = count + 1
            add(kind.id .. " " .. kind.name)
            for n = 1, 5 do
                add(" | " .. ROMAN[n] .. ": ")
                local ok, text = pcall(function()
                    return game():GetLevelEffectDescriptionForEnchantmentType(kind.id, n, 100.0):ToString()
                end)
                add(ok and (text:gsub("%s+", " ")) or "error")
            end
            add("\n")
        end
    end
    out:close()
    return "wrote " .. count .. " enchantments to level-texts.txt in the DevKit folder"
end

function gild.page()
    local items = {}
    local function label()
        items[1].label = "Item: " .. SLOTS[slot].name
        items[2].label = "Level: " .. ROMAN[level]
    end
    items[1] = { action = function()
        slot = slot % #SLOTS + 1
        label()
        return "item: " .. SLOTS[slot].name
    end }
    items[2] = { action = function()
        level = level % #ROMAN + 1
        label()
        return "level " .. ROMAN[level]
    end }
    items[3] = { label = "Gild it with...", page = choose }
    items[4] = { label = "Show what the item has", action = show }
    items[5] = { label = "Write what every enchantment says at I to V", action = describe }
    label()
    return { title = "Gilding and levels (changes your save)", items = items }
end

return gild

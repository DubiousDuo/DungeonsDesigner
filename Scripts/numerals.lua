-- Numerals for enchantment levels IV and V, which the game's menus have nothing for. The small badge on a diamond
-- is text the game leaves empty, and the big one in the side panel is one of three pictures. Ours are
-- Art/visual_plate_no4.png and no5.png (128 by 128); replace those to redraw them.
local util = require("util")
local menuhooks = require("menuhooks")

local NUMERAL = { [4] = "IV", [5] = "V" }
local SIZE = 1.2            -- how much bigger than the game's own numeral space the big IV and V are drawn
local GAMES_III = "/Game/UI/Materials/Inventory2/Enchantment/Inspector2/visual_plate_no3.visual_plate_no3"
local SLOT = "/Game/UI/Inventory/Enchantment2/UMG_EnchantmentSelectedWidget.UMG_EnchantmentSelectedWidget_C"
local ICON = "/Game/UI/Inventory/Inspector2/UMG_EnchantmentBigIcon.UMG_EnchantmentBigIcon_C"

local FRAME = "/Game/UI/Inventory/Inspector2/UMG_EnchantmentBigFrame.UMG_EnchantmentBigFrame_C"

local folder = (package.searchpath("numerals", package.path) or ""):gsub("\\", "/"):match("^(.*)/Scripts/")
local loaded = {}           -- our pictures by their names in the game, never the objects themselves
local told = {}

local function once(key, text)
    if told[key] then return end
    told[key] = true
    util.say("numerals: " .. text)
end

local function valid(object)
    return object ~= nil and object:IsValid()
end

local function texture(level, context)
    local made = loaded[level] and StaticFindObject(loaded[level])
    if valid(made) then return made end
    local file = "visual_plate_no" .. level .. ".png"
    local loader = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    made = loader:ImportFileAsTexture2D(context, folder .. "/Art/" .. file)
    if not valid(made) then
        once("file " .. level, "could not load Art/" .. file)
        return nil
    end
    loaded[level] = made:GetFullName():match("^%S+%s+(.*)$")
    return made
end

-- The small badge. The game has just written its own numeral there, which is nothing above III.
local function badge(widget)
    local out = {}
    widget:GetLevel(out)
    local numeral = NUMERAL[out.Level]
    local block = widget.EnchantCountLabel
    if numeral and valid(block) and block:GetText():ToString() ~= numeral then
        block:SetText(FText(numeral))
        once("badge " .. numeral, "wrote " .. numeral .. " on a badge")
    end
end

-- The frame behind the big icon has one for each level up to III, and falls back to the plain one past that.
local function frame(widget)
    if not valid(widget) or not NUMERAL[widget.Level] then return end
    local switcher = widget.IconFrameSwitcher
    if valid(switcher) then
        switcher:SetActiveWidgetIndex(3)        -- the frames are numbered from 0, so this is III
        once("frame", "kept the III frame")
    end
end

-- The big numeral. Its third picture is shown for anything past III, so that is the one we change.
local function plate(icon)
    local widget = icon.UMG_EnchantmentBigLevelPlate
    if not valid(widget) then return end
    local image = widget.BadgeLevel3
    if not valid(image) then return end
    local level = icon.Level
    if NUMERAL[level] then
        local ours = texture(level, image)
        if ours then
            image:SetBrushFromTexture(ours, false)
            image:SetRenderScale({ X = SIZE, Y = SIZE })
            widget.BadgeLevelSwitcher:SetActiveWidgetIndex(2)
            once("plate " .. level, "showed " .. NUMERAL[level] .. " in the side panel")
        end
    else
        local shown = image.Brush.ResourceObject
        if valid(shown) and shown:GetFullName():find("/Engine/Transient.Texture2D", 1, true) then    -- only ours
            image:SetBrushFromTexture(StaticFindObject(GAMES_III), false)
            image:SetRenderScale({ X = 1.0, Y = 1.0 })
        end
    end
end

for _, name in ipairs({ "Tick", "UpdateGraphics" }) do menuhooks.add("numerals", SLOT .. ":" .. name, badge) end
for _, name in ipairs({ "SetTypeAndLevel", "SetLevel", "UpdateGraphics" }) do
    menuhooks.add("numerals", ICON .. ":" .. name, function(icon)
        plate(icon)
        frame(icon.UMG_EnchantmentBigFrame)
    end)
end
for _, name in ipairs({ "SetLevel", "UpdateGraphics" }) do menuhooks.add("numerals", FRAME .. ":" .. name, frame) end

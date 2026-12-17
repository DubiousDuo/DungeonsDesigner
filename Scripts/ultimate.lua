-- "Ultimate" enchantments: the ones rarity.txt charges extra for (Powerful with +points). The game knows only
-- Common and Powerful, so they stay Powerful to it, and here the menus are repainted: blue slot diamond, blue
-- badge, and "Ultimate" instead of "Powerful". The pictures are PNGs in the mod's Art folder.
local util = require("util")

local UI = "/Game/UI/Materials/Inventory2/Enchantment/"
local ART = {       -- where the game's own picture is, and ours to put in its place
    BaseSlot_powerful = { game = UI .. "Slots/BaseSlot_powerful.BaseSlot_powerful", file = "BaseSlot_ultimate.png" },
    powerful_icon = { game = UI .. "Inspector/powerful_icon.powerful_icon", file = "ultimate_icon.png" },
}
local BLUE = { SpecifiedColor = { R = 0.0, G = 0.67, B = 0.77, A = 1.0 }, ColorUseRule = 0 }

local MENUS = {     -- the three parts of the menus that show an enchantment's rarity
    slot = "/Game/UI/Inventory/Enchantment2/UMG_EnchantmentSelectedWidget.UMG_EnchantmentSelectedWidget_C",
    row = "/Game/UI/Inventory/Enchantment2/UMG_EnchantmentSlot.UMG_EnchantmentSlot_C",
    panel = "/Game/UI/Inventory/Inspector2/UMG_EnchantmentInspectorContents2.UMG_EnchantmentInspectorContents2_C",
}

local folder = (package.searchpath("ultimate", package.path) or ""):gsub("\\", "/"):match("^(.*)/Scripts/")
local ultimate, names = {}, {}          -- by enchantment number, and by the name the menus print
local coloured, told = {}, {}

-- No game object is ever kept from one moment to the next: the game throws menus (and unused pictures) away, and
-- reading one that has gone crashes it. What is needed is looked up afresh, or handed to us by the game.
local loaded = {}                       -- our pictures, by where the game has them, not the objects themselves

local function once(key, text)
    if told[key] then return end
    told[key] = true
    util.say("ultimate: " .. text)
end

local function valid(object)
    return object ~= nil and object:IsValid()
end

local function readList()
    for line in io.lines(folder .. "/rarity.txt") do
        local number, extra = line:match("^%s*(%d+)%s+powerful%s+%+?(%d+)")
        if number and tonumber(extra) > 0 then ultimate[tonumber(number)] = true end
    end
end

local function printedNames()
    local game = StaticFindObject("/Script/Dungeons.Default__Enchantment")
    if not valid(game) then return end
    for number in pairs(ultimate) do
        local name = game:GetNameForEnchantmentType(number):ToString()
        if name ~= "" then names[name] = true end
    end
end

local function texture(which, context)
    local made = loaded[which] and StaticFindObject(loaded[which])
    if valid(made) then return made end
    local loader = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    made = loader:ImportFileAsTexture2D(context, folder .. "/Art/" .. ART[which].file)
    if not valid(made) then
        once("file " .. which, "could not load " .. ART[which].file)
        return nil
    end
    loaded[which] = made:GetFullName():match("^%S+%s+(.*)$")
    return made
end

-- Put our picture on an image showing the game's, or the game's back if the image now shows something else's.
local function picture(image, want, which)
    if not valid(image) then return end
    local shown = image.Brush.ResourceObject
    if not valid(shown) then return end
    if want then
        if shown:GetFName():ToString() ~= which then return end
        local ours = texture(which, image)
        if ours then
            image:SetBrushFromTexture(ours, false)
            once("painted " .. which, "painted " .. which .. " blue")
        end
    elseif shown:GetFullName():find("/Engine/Transient.Texture2D", 1, true) then     -- only ours is made like that
        image:SetBrushFromTexture(StaticFindObject(ART[which].game), false)
    end
end

local function label(block, want)
    if not valid(block) then return end
    local address, text = block:GetAddress(), block:GetText():ToString()
    if want then
        if text:lower() == "powerful" then
            local was = block.ColorAndOpacity.SpecifiedColor
            coloured[address] = coloured[address] or { R = was.R, G = was.G, B = was.B, A = was.A }
            block:SetText(FText(text == text:upper() and "ULTIMATE" or "Ultimate"))
            text = "ultimate"
            once("label", "wrote the Ultimate label")
        end
        if text:lower() == "ultimate" then
            local now = block.ColorAndOpacity.SpecifiedColor
            if coloured[address] and now.R > 0.3 then
                once("colour", string.format("the label was back to %.2f %.2f %.2f", now.R, now.G, now.B))
            end
            block:SetColorAndOpacity(BLUE)
        end
    elseif coloured[address] then       -- the same widget now shows an ordinary enchantment
        block:SetColorAndOpacity({ SpecifiedColor = coloured[address], ColorUseRule = 0 })
        if text:lower() == "ultimate" then block:SetText(FText("Powerful")) end
        coloured[address] = nil
    end
end

-- Every text block inside a panel, however deep.
local function texts(widget, work, depth)
    if not valid(widget) or depth > 6 then return end
    local kind = widget:GetClass():GetFName():ToString()
    if kind:find("TextBlock") then return work(widget) end
    local ok, count = pcall(function() return widget:GetChildrenCount() end)
    if not ok or type(count) ~= "number" then return end
    for i = 0, count - 1 do texts(widget:GetChildAt(i), work, depth + 1) end
end

local PAINT = {
    slot = function(widget)
        local out = {}
        widget:GetEnchantmentType(out)
        local button = widget.UMG_IconButton
        if valid(button) then                       -- the diamond's frame is the picture behind the icon
            picture(button.Bg, ultimate[out.EnchantmentType] == true, "BaseSlot_powerful")
        end
    end,
    row = function(widget)
        if not valid(widget.EnchantmentName) then return end
        label(widget.EnchantmentRarity, names[widget.EnchantmentName:GetText():ToString()] == true)
    end,
    panel = function(widget)
        local big = widget.UMG_EnchantmentBigIcon
        if not valid(big) then return end
        local want = ultimate[big.EnchantmentType] == true
        picture(widget.PowefulIcon, want, "powerful_icon")      -- the game's own spelling
        texts(widget.Powerful, function(block) label(block, want) end, 0)
    end,
}

-- Only a real widget on screen is touched: the game also holds templates of them.
local function live(kind, widget)
    return widget:GetClass():GetFName():ToString() == MENUS[kind]:match("[^.]+$")
        and widget:GetFullName():find("/Engine/Transient", 1, true) ~= nil
        and widget:IsVisible()
end

-- Repaint everything that is on screen now.
local function pass()
    for kind, path in pairs(MENUS) do
        for _, widget in pairs(FindAllOf(path:match("[^.]+$")) or {}) do
            if valid(widget) and live(kind, widget) then
                local ok, problem = pcall(PAINT[kind], widget)
                if not ok then once("error " .. kind, "error in the " .. kind .. " menu: " .. tostring(problem)) end
            end
        end
    end
end

-- A few passes shortly after the game writes to one of these menus, and none otherwise.
local due = {}

local function tick()
    if due[1] and os.clock() >= due[1] then
        table.remove(due, 1)
        pass()
    end
end

-- The game writes these words with TextBlock:SetText. Rewriting straight after means "Powerful" is never drawn,
-- whenever in the frame the menu was rebuilt.
local rewriting = false

local WRITTEN = { EnchantmentName = true, EnchantmentRarity = true, EnchantCountLabel = true, Name = true }
local OURS = {}
for _, path in pairs(MENUS) do OURS[path:match("[^.]+$")] = true end

local function written(context)
    local block = context:get()
    if not WRITTEN[block:GetFName():ToString()] then return end
    local owner = block:GetOuter():GetOuter()           -- the text block's widget tree, then the widget
    if not valid(owner) then return end
    local class = owner:GetClass():GetFName():ToString()
    if not OURS[class] then return end
    if class == "UMG_EnchantmentSlot_C" then PAINT.row(owner) end      -- at once, so "Powerful" is never drawn
    local now = os.clock()
    due = { now + 0.05, now + 0.3, now + 1.0 }
end

local function recoloured(context)
    local block = context:get()
    if block:GetFName():ToString() ~= "EnchantmentRarity" then return end
    if block:GetText():ToString():lower() ~= "ultimate" then return end
    block:SetColorAndOpacity(BLUE)
    once("recoloured", "caught the game colouring the label")
end

-- Run our own code straight after one of the game's text functions. Our own calls inside it are not caught again.
local function after(name, work)
    local hooked, why = pcall(RegisterHook, "/Script/UMG.TextBlock:" .. name, function() end, function(context)
        if rewriting then return end
        rewriting = true
        local ok, problem = pcall(work, context)
        rewriting = false
        if not ok then once(name, "error after " .. name .. ": " .. tostring(problem)) end
    end)
    if not hooked then util.say("ultimate: could not hook " .. name .. ": " .. tostring(why)) end
end

local ok, problem = pcall(readList)
if not ok then
    util.say("ultimate: could not read rarity.txt: " .. tostring(problem))
elseif next(ultimate) then
    after("SetText", function(context)
        if not next(names) then printedNames() end
        written(context)
    end)
    after("SetColorAndOpacity", recoloured)

    -- The later passes ride on the character's own tick, which only exists once a level has loaded.
    local hooked = false
    LoopAsync(2000, function()
        if hooked then return true end          -- true ends the loop
        util.onGame(function()
            if hooked or not util.pawn() then return end
            hooked = pcall(RegisterHook,
                "/Game/Actors/Characters/Player/BP_PlayerCharacter.BP_PlayerCharacter_C:ReceiveTick", function()
                    local fine, trouble = pcall(tick)
                    if not fine then once("tick", "error while painting: " .. tostring(trouble)) end
                end)
        end)
        return false
    end)
end

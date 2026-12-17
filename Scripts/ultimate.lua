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
local watched, seen = {}, {}            -- widgets to keep repainting; menu kinds already watched
local textures, coloured, told = {}, {}, {}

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

local function texture(which)
    if not valid(textures[which]) then
        local loader = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
        textures[which] = loader:ImportFileAsTexture2D(util.controller(), folder .. "/Art/" .. ART[which].file)
        if not valid(textures[which]) then
            once("file " .. which, "could not load " .. ART[which].file)
            return nil
        end
    end
    return textures[which]
end

-- Put our picture on an image showing the game's, or the game's back if the image now shows something else's.
local function picture(image, want, which)
    if not valid(image) then return end
    local shown = image.Brush.ResourceObject
    if not valid(shown) then return end
    if want then
        if shown:GetFName():ToString() ~= which then return end
        local ours = texture(which)
        if ours then
            image:SetBrushFromTexture(ours, false)
            once("painted " .. which, "painted " .. which .. " blue")
        end
    elseif valid(textures[which]) and shown:GetAddress() == textures[which]:GetAddress() then
        image:SetBrushFromTexture(StaticFindObject(ART[which].game), false)
    end
end

-- The slot diamond's frame is the background picture of the button inside it.
local function frame(button, want)
    if not valid(button) then return end
    local shown = button.BgTexture
    if not valid(shown) then return end
    local which = "BaseSlot_powerful"
    if want then
        if shown:GetFName():ToString() ~= which then return end
        local ours = texture(which)
        if ours then
            button:SetBgTexture(ours)
            once("painted " .. which, "painted " .. which .. " blue")
        end
    elseif valid(textures[which]) and shown:GetAddress() == textures[which]:GetAddress() then
        button:SetBgTexture(StaticFindObject(ART[which].game))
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
        if text:lower() == "ultimate" then block:SetColorAndOpacity(BLUE) end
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
        frame(widget.UMG_IconButton, ultimate[out.EnchantmentType] == true)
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

-- What is being painted right now, kept in a small file: after a crash it says where this script was.
local function note(text)
    local file = io.open(folder .. "/ultimate-last.txt", "w")
    if not file then return end
    file:write(os.date("%H:%M:%S "), text, "\n")
    file:close()
end

-- Only a real widget on screen is touched. The game also holds templates of these widgets, and a widget that has
-- been thrown away can leave its place to something else.
local function live(kind, widget)
    if widget:GetClass():GetFName():ToString() ~= MENUS[kind]:match("[^.]+$") then return false end
    if not widget:GetFullName():find("/Engine/Transient", 1, true) then return false end
    return widget:IsVisible()
end

local function paint(kind, widget)
    note("painting the " .. kind .. " menu: " .. widget:GetFullName())
    local ok, problem = pcall(PAINT[kind], widget)
    note("idle")
    if not ok then once("error " .. kind, "error in the " .. kind .. " menu: " .. tostring(problem)) end
end

-- A menu's class only exists once the game has loaded it, so keep looking until each one is being watched.
local function watch()
    for kind, path in pairs(MENUS) do
        if not seen[kind] and valid(StaticFindObject(path)) then
            seen[kind] = true
            NotifyOnNewObject(path, function(widget) watched[#watched + 1] = { kind = kind, widget = widget } end)
            for _, widget in pairs(FindAllOf(path:match("[^.]+$")) or {}) do
                watched[#watched + 1] = { kind = kind, widget = widget }
            end
            util.say("ultimate: watching the " .. kind .. " menu")
        end
    end
end

local looks = 0

local function step()
    if looks % 10 == 0 then
        watch()
        if not next(names) then printedNames() end
    end
    looks = looks + 1
    for i = #watched, 1, -1 do
        local kind, widget = watched[i].kind, watched[i].widget
        if not valid(widget) then
            table.remove(watched, i)
        elseif live(kind, widget) then
            paint(kind, widget)
        end
    end
end

local ok, problem = pcall(readList)
if not ok then
    util.say("ultimate: could not read rarity.txt: " .. tostring(problem))
elseif next(ultimate) then
    local waiting = false
    LoopAsync(200, function()
        if not waiting then             -- never more than one look queued for the game
            waiting = true
            util.onGame(function()
                waiting = false
                if util.pawn() then step() end
            end)
        end
        return false
    end)
end

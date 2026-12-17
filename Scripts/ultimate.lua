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

local function nameOf(object)
    return valid(object) and object:GetFName():ToString() or "nothing"
end

-- The pictures a material has been handed, as { slot name = picture }.
local function handed(material)
    local out = {}
    pcall(function()
        material.TextureParameterValues:ForEach(function(_, item)
            local value = item:get()
            out[value.ParameterInfo.Name:ToString()] = value.ParameterValue
        end)
    end)
    return out
end

-- The slot diamond's frame is behind the icon, on one of the button's own images: either as that image's picture,
-- or handed to the material the image is drawn with.
local function frame(image, want)
    if not valid(image) then return end
    local which = "BaseSlot_powerful"
    picture(image, want, which)
    local material = image.Brush.ResourceObject
    if not valid(material) or not material:GetClass():GetFName():ToString():find("MaterialInstanceDynamic") then return end
    for slot, shown in pairs(handed(material)) do
        local ours = textures[which]
        if want and nameOf(shown) == which then
            ours = texture(which)
            if ours then
                material:SetTextureParameterValue(FName(slot), ours)
                once("handed " .. which, "painted the diamond blue (material slot " .. slot .. ")")
            end
        elseif not want and valid(ours) and valid(shown) and shown:GetAddress() == ours:GetAddress() then
            material:SetTextureParameterValue(FName(slot), StaticFindObject(ART[which].game))
        end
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

local PARTS = { "Bg", "Highlight", "Press", "shadow" }

-- Written to the log once for an Ultimate slot diamond: every picture it is made of.
local function describe(widget)
    if told.diamond then return end
    local button, said = widget.UMG_IconButton, {}
    local function add(label, image)
        if not valid(image) then return end
        local shown = image.Brush.ResourceObject
        local text = label .. " " .. nameOf(shown)
        if valid(shown) then
            for slot, picture in pairs(handed(shown)) do text = text .. " [" .. slot .. "=" .. nameOf(picture) .. "]" end
        end
        said[#said + 1] = text
    end
    for _, part in ipairs(PARTS) do add(part, valid(button) and button[part]) end
    add("ButtonImage", widget.ButtonImage)
    add("EnchantmentBg", widget.EnchantmentBg)
    once("diamond", "diamond: " .. table.concat(said, ", "))
end

local PAINT = {
    slot = function(widget)
        local out = {}
        widget:GetEnchantmentType(out)
        local want = ultimate[out.EnchantmentType] == true
        if want then describe(widget) end
        local button = widget.UMG_IconButton
        if not valid(button) then return end
        for _, part in ipairs(PARTS) do frame(button[part], want) end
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

-- Only a real widget on screen is touched. The game also holds templates of these widgets, and a widget that has
-- been thrown away can leave its place to something else.
local function live(entry)
    local widget = entry.widget
    if widget:GetClass():GetFName():ToString() ~= MENUS[entry.kind]:match("[^.]+$") then return false end
    if entry.real == nil then entry.real = widget:GetFullName():find("/Engine/Transient", 1, true) ~= nil end
    return entry.real and widget:IsVisible()
end

local function paint(entry)
    local ok, problem = pcall(PAINT[entry.kind], entry.widget)
    if not ok then once("error " .. entry.kind, "error in the " .. entry.kind .. " menu: " .. tostring(problem)) end
end

-- The words are repainted every frame, after the game has rewritten them and before the frame is drawn, so the
-- game's "Powerful" is never seen. It borrows the character's own tick, as stamina does.
local CHARACTER_TICK = "/Game/Actors/Characters/Player/BP_PlayerCharacter.BP_PlayerCharacter_C:ReceiveTick"
local ticking = false

local function everyFrame()
    for _, entry in ipairs(watched) do
        if entry.kind ~= "slot" and valid(entry.widget) and live(entry) then paint(entry) end
    end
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

-- The game writes these words with TextBlock:SetText. Rewriting straight after means "Powerful" is never drawn,
-- whenever in the frame the menu was rebuilt.
local rewriting = false

local function written(context)
    local block = context:get()
    local name = block:GetFName():ToString()
    if name ~= "EnchantmentRarity" and name ~= "EnchantmentName" then return end
    local owner = block:GetOuter():GetOuter()           -- the text block's widget tree, then the widget
    if not valid(owner) or owner:GetClass():GetFName():ToString() ~= "UMG_EnchantmentSlot_C" then return end
    PAINT.row(owner)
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
        if rewriting or not next(names) then return end
        rewriting = true
        local ok, problem = pcall(work, context)
        rewriting = false
        if not ok then once(name, "error after " .. name .. ": " .. tostring(problem)) end
    end)
    if not hooked then util.say("ultimate: could not hook " .. name .. ": " .. tostring(why)) end
end

local looks = 0

local function step()
    if looks % 10 == 0 then
        watch()
        if not next(names) then printedNames() end
    end
    looks = looks + 1
    if not ticking then
        ticking = pcall(RegisterHook, CHARACTER_TICK, function()
            local ok, problem = pcall(everyFrame)
            if not ok then once("frame", "error while painting: " .. tostring(problem)) end
        end)
    end
    for i = #watched, 1, -1 do
        local entry = watched[i]
        if not valid(entry.widget) then
            table.remove(watched, i)
        elseif live(entry) then
            paint(entry)
        end
    end
end

local ok, problem = pcall(readList)
if not ok then
    util.say("ultimate: could not read rarity.txt: " .. tostring(problem))
elseif next(ultimate) then
    after("SetText", written)
    after("SetColorAndOpacity", recoloured)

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

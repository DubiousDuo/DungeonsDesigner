-- A keyboard menu drawn as text over the game.
-- A page is { title = "...", items = { item, ... } }. An item has a label and either
--   action = function() return "status text" end
--   page   = function() return { title = ..., items = ... } end
local UEHelpers = require("UEHelpers")
local util = require("util")

local Menu = {}
local ROWS = 16
local OVERLAY = "DevKitOverlay"

local stack = {}
local open = false
local status = ""
local lastAction = nil
local widget, label = nil, nil

local function valid(object)
    return object ~= nil and object:IsValid()
end

-- Remove overlays left behind by an earlier load of this mod (Ctrl+R).
function Menu.removeOldOverlays()
    for _, old in pairs(FindAllOf("UserWidget") or {}) do
        if old:IsValid() and old:GetFullName():find(OVERLAY, 1, true) then
            old:RemoveFromViewport()
        end
    end
end

-- In the inventory, and in pause menus, the arrow keys move the game's own selection: so WASD steers this menu there,
-- and the arrows everywhere else.
local function paused()
    local pawn = util.pawn()
    if pawn and StaticFindObject("/Script/Engine.Default__GameplayStatics"):IsGamePaused(pawn) then return true end
    for _, hud in pairs(FindAllOf("UMG_InventoryHUD_C") or {}) do
        if valid(hud) and hud:IsVisible() then return true end
    end
    return false
end

function Menu.isOpen()
    return open
end

-- Whether these keys (letters: WASD, or else the arrows) are the ones steering the menu just now.
function Menu.takes(letters)
    return open and paused() == letters
end

local function buildOverlay()
    if valid(widget) and valid(label) then return true end
    local instance = UEHelpers.GetGameInstance()
    if not valid(instance) then return false end
    widget = StaticConstructObject(StaticFindObject("/Script/UMG.UserWidget"), instance,
        FName(OVERLAY .. tostring(os.time()) .. tostring(math.random(1000000))))
    widget.WidgetTree = StaticConstructObject(StaticFindObject("/Script/UMG.WidgetTree"), widget)
    label = StaticConstructObject(StaticFindObject("/Script/UMG.TextBlock"), widget.WidgetTree)
    widget.WidgetTree.RootWidget = label
    label.Font.Size = 16
    label:SetShadowOffset({ X = 1.5, Y = 1.5 })
    label:SetShadowColorAndOpacity({ R = 0, G = 0, B = 0, A = 1 })
    label:SetRenderTranslation({ X = 40, Y = 140 })
    widget:AddToViewport(100)
    return true
end

local function text()
    local page = stack[#stack]
    local lines = { "== " .. page.title .. " ==" }
    local first = math.max(1, math.min(page.index - ROWS // 2, #page.items - ROWS + 1))
    for i = first, math.min(#page.items, first + ROWS - 1) do
        local mark = (i == page.index) and "> " or "   "
        lines[#lines + 1] = mark .. page.items[i].label
    end
    if #page.items > ROWS then
        lines[#lines + 1] = string.format("   (%d of %d)", page.index, #page.items)
    end
    lines[#lines + 1] = ""
    lines[#lines + 1] = paused() and "W/S move  D select  A back  F2 close  End repeat"
        or "Up/Down move  Right select  Left back  F2 close  End repeat"
    if status ~= "" then lines[#lines + 1] = status end
    return table.concat(lines, "\n")
end

local function render()
    local shown, problem = pcall(function()
        if not open then
            if valid(widget) then widget:SetVisibility(1) end -- collapsed
            return
        end
        assert(buildOverlay(), "no game instance yet")
        label:SetText(FText(text()))
        widget:SetVisibility(3) -- visible, lets mouse clicks through
    end)
    if not shown and open then
        util.say("on-screen menu failed: " .. tostring(problem))
        util.say("\n" .. text())
    end
end

local function push(page)
    page.index = 1
    stack[#stack + 1] = page
end

function Menu.setRoot(page)
    stack = {}
    push(page)
end

function Menu.toggle()
    open = not open
    render()
end

function Menu.move(step)
    if not open then return end
    local page = stack[#stack]
    page.index = (page.index - 1 + step) % #page.items + 1
    render()
end

function Menu.back()
    if not open then return end
    if #stack > 1 then table.remove(stack) else open = false end
    render()
end

local function run(action)
    local ok, result = pcall(action)
    status = ok and (result or "done") or ("error: " .. tostring(result))
    util.say(status)
end

-- For work that goes on after its action: shows how it is going.
function Menu.tell(text)
    status = text
    util.say(text)
    render()
end

function Menu.select()
    if not open then return end
    local page = stack[#stack]
    local item = page.items[page.index]
    if item.page then
        push(item.page())
    else
        lastAction = item.action
        run(item.action)
    end
    render()
end

-- Do the last chosen action again, with the menu open or closed.
function Menu.again()
    if not lastAction then return end
    run(lastAction)
    render()
end

return Menu

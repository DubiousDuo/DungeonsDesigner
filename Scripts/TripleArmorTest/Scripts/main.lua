-- TripleArmorTest: extra Helmet and Boots slots in the inventory.
-- F12 (inventory open): add the boxes.  Drag or right-click armor to equip.
-- F8: fill both from your bag.  F9: empty both.  F7: print what the game has to the UE4SS log.
local UEHelpers = require("UEHelpers")

local ARMOR_TAG = 12
local SLOT_TYPE = 16
local SLOT_IDS = { Helmet = 6, Boots = 7 }   -- one each, so the game can tell them apart
local NAMES = { "Helmet", "Boots" }
local REGISTER = true                        -- false: don't add the slots to the game's own list

local CustomSlots = { Helmet = {}, Boots = {} }

local function say(text) print("[TripleArmor] " .. text .. "\n") end

local function valid(object) return object ~= nil and object:IsValid() end

local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end

-- Everything that touches game objects runs on the game thread. An error is reported once, not 20 times a second.
local lastProblem = nil
local function onGame(work)
    ExecuteInGameThread(function()
        local ok, problem = pcall(work)
        if not ok and tostring(problem) ~= lastProblem then
            lastProblem = tostring(problem)
            say("error: " .. lastProblem)
        end
    end)
end

local function GetPlayerComponents()
    local PC = UEHelpers.GetPlayerController()
    if not valid(PC) then return nil, nil end

    local Pawn = PC.Pawn
    local EquipComp = valid(Pawn) and Pawn:GetComponentByClass(StaticFindObject("/Script/Dungeons.EquipmentComponent")) or nil
    if not valid(EquipComp) then EquipComp = FindFirstOf("EquipmentComponent") end

    return EquipComp, FindFirstOf("ItemStashComponent")
end

-- The slot with this id in the game's own list, or nil.
local function RegisteredSlot(EquipComp, id)
    local found = nil
    EquipComp.EquipmentSlots:ForEach(function(_, element)
        local slot = element:get()
        if valid(slot) and slot.EquipmentSlotId == id then found = slot end
    end)
    return found
end

local function EnsureBackendSlot(EquipComp, KeyName)
    local Entry = CustomSlots[KeyName]
    local id = SLOT_IDS[KeyName]

    -- Found again after a script reload, and never carried over from the character of an earlier level.
    local slot = RegisteredSlot(EquipComp, id)
    if slot then return slot end
    if valid(Entry.BackendSlot) and Entry.Owner == EquipComp:GetAddress() then return Entry.BackendSlot end

    slot = StaticConstructObject(StaticFindObject("/Script/Dungeons.ItemSlot"), EquipComp, FName(0, 0))
    if not valid(slot) then
        say("could not create the " .. KeyName .. " slot")
        return nil
    end
    slot.SlotTypeId = SLOT_TYPE
    slot.EquipmentSlotId = id
    Entry.BackendSlot, Entry.Owner = slot, EquipComp:GetAddress()

    if REGISTER then
        local before = #EquipComp.EquipmentSlots
        say(string.format("adding the %s slot to the game's list (it has %d)...", KeyName, before))
        local ok, problem = pcall(function() EquipComp.EquipmentSlots[before + 1] = slot end)
        if ok and RegisteredSlot(EquipComp, id) then
            say(string.format("%s registered: the game now has %d slots", KeyName, #EquipComp.EquipmentSlots))
        else
            say(KeyName .. " was NOT registered: " .. tostring(problem or "the list did not change"))
        end
    end
    return slot
end

local function IsCustomGenericSlot(GSlot)
    if not valid(GSlot) then return false end
    for _, KeyName in ipairs(NAMES) do
        local W = CustomSlots[KeyName].Widget
        if valid(W) and same(W.UMG_InventoryGenericSlot, GSlot) then return true end
    end
    return false
end

local function SetBagItemLocked(TargetInvItem, bLocked)
    if not valid(TargetInvItem) then return end
    for _, GSlot in ipairs(FindAllOf("UMG_InventoryGenericSlot_C") or {}) do
        if valid(GSlot) and not IsCustomGenericSlot(GSlot) and same(GSlot.InventoryItem, TargetInvItem) then
            GSlot:SetLocked(bLocked)
        end
    end
end

local function RefreshWidgetVisuals(KeyName)
    local Entry = CustomSlots[KeyName]
    if not valid(Entry.Widget) then return end

    local GenericSlot = Entry.Widget.UMG_InventoryGenericSlot
    if not valid(GenericSlot) then return end

    GenericSlot:SetCanDrag(true)
    local filled = valid(Entry.EquippedInvItem)
    if filled then
        GenericSlot:SetInventoryItem(Entry.EquippedInvItem)
    else
        GenericSlot:SetInventoryItem(nil)
        GenericSlot:SetNoItem()
    end
    GenericSlot:SetLocked(false)
    if valid(Entry.Widget.Plus) then Entry.Widget.Plus:SetVisibility(filled and 1 or 0) end
end

-- The item in the game's own armor slot, if the inventory is open.
local function MainArmorItem()
    local HUD = FindFirstOf("UMG_InventoryHUD_C")
    if not valid(HUD) or not valid(HUD.ArmorSlotWidget) then return nil end
    local GSlot = HUD.ArmorSlotWidget.UMG_InventoryGenericSlot
    return valid(GSlot) and GSlot.InventoryItem or nil
end

local function EquipIntoCustomSlot(KeyName, InvItem)
    local EquipComp = GetPlayerComponents()
    if not valid(EquipComp) then return end

    if valid(InvItem) then
        for _, Other in ipairs(NAMES) do
            if Other ~= KeyName and same(CustomSlots[Other].EquippedInvItem, InvItem) then
                say("that item is already in " .. Other)
                return
            end
        end
        if same(MainArmorItem(), InvItem) then
            say("that item is already worn as your armor")
            return
        end
    end

    local Entry = CustomSlots[KeyName]
    if valid(Entry.EquippedInvItem) then SetBagItemLocked(Entry.EquippedInvItem, false) end

    local BackendSlot = EnsureBackendSlot(EquipComp, KeyName)
    if not BackendSlot then return end
    BackendSlot:Clear()
    if valid(InvItem) then BackendSlot:EquipItem(InvItem.Item, 1, 0) end
    EquipComp:OnEquippableItemSlotUpdated(BackendSlot)

    Entry.EquippedInvItem = valid(InvItem) and InvItem or nil
    RefreshWidgetVisuals(KeyName)
    if Entry.EquippedInvItem then SetBagItemLocked(Entry.EquippedInvItem, true) end
end

local WasRightDown = false
local DraggedArmorItem = nil

local function Tick()
    local HUD = FindFirstOf("UMG_InventoryHUD_C")
    if not valid(HUD) or not HUD:IsVisible() then
        DraggedArmorItem = nil
        WasRightDown = false
        return
    end

    local PC = UEHelpers.GetPlayerController()
    if not valid(PC) then return end

    local DraggedW = HUD.DraggedWidget
    if valid(DraggedW) then
        local Item = DraggedW.InventoryItem
        if valid(Item) and Item:GetTag() == ARMOR_TAG then DraggedArmorItem = Item end
    elseif DraggedArmorItem then
        for _, KeyName in ipairs(NAMES) do
            local W = CustomSlots[KeyName].Widget
            if valid(W) and valid(W.UMG_InventoryGenericSlot) and W.UMG_InventoryGenericSlot.Hovered then
                EquipIntoCustomSlot(KeyName, DraggedArmorItem)
                break
            end
        end
        DraggedArmorItem = nil
    end

    local RightDown = PC:IsInputKeyDown({ KeyName = FName("RightMouseButton") })
    local Clicked = RightDown and not WasRightDown
    WasRightDown = RightDown
    if not Clicked then return end

    for _, KeyName in ipairs(NAMES) do
        local Entry = CustomSlots[KeyName]
        if valid(Entry.Widget) and Entry.Widget.UMG_InventoryGenericSlot.Hovered then
            if Entry.EquippedInvItem then EquipIntoCustomSlot(KeyName, nil) end
            return
        end
    end

    -- Right-click on armor in the bag, while the armor slot is already taken: it goes to the first empty box.
    if not valid(MainArmorItem()) then return end
    for _, GSlot in ipairs(FindAllOf("UMG_InventoryGenericSlot_C") or {}) do
        if valid(GSlot) and not IsCustomGenericSlot(GSlot) and GSlot.Hovered then
            local Item = GSlot.InventoryItem
            if valid(Item) and Item:GetTag() == ARMOR_TAG and not GSlot.locked then
                for _, KeyName in ipairs(NAMES) do
                    local Entry = CustomSlots[KeyName]
                    if valid(Entry.Widget) and not valid(Entry.EquippedInvItem) then
                        EquipIntoCustomSlot(KeyName, Item)
                        return
                    end
                end
            end
        end
    end
end

local waiting = false
LoopAsync(50, function()
    if not waiting then
        waiting = true
        onGame(function()
            waiting = false
            Tick()
        end)
    end
    return false
end)

local function FillFromBag()
    local _, StashComp = GetPlayerComponents()
    if not valid(StashComp) then return end

    EquipIntoCustomSlot("Helmet", nil)
    EquipIntoCustomSlot("Boots", nil)

    local Worn = MainArmorItem()
    local Found = {}
    StashComp.InventorySlots:ForEach(function(_, element)
        local InvSlot = element:get()
        if valid(InvSlot) and valid(InvSlot.Item) and InvSlot.Item:GetTag() == ARMOR_TAG
                and not same(InvSlot.Item, Worn) and #Found < 2 then
            table.insert(Found, InvSlot.Item)
        end
    end)

    for i, Item in ipairs(Found) do EquipIntoCustomSlot(NAMES[i], Item) end
end

local function Unequip()
    for _, KeyName in ipairs(NAMES) do EquipIntoCustomSlot(KeyName, nil) end
    say("emptied Helmet and Boots")
end

local function SpawnWidgets()
    local HUD = FindFirstOf("UMG_InventoryHUD_C")
    if not valid(HUD) then
        say("open the inventory screen first")
        return
    end

    local ArmorW = HUD.ArmorSlotWidget
    if not valid(ArmorW) then return end

    local HBox = ArmorW:GetParent()
    local ChildCount = HBox:GetChildrenCount()
    if ChildCount >= 7 then
        CustomSlots.Helmet.Widget = HBox:GetChildAt(ChildCount - 2)
        CustomSlots.Boots.Widget  = HBox:GetChildAt(ChildCount - 1)
    else
        local SlotClass = ArmorW:GetClass()
        local PC = UEHelpers.GetPlayerController()
        local WidgetLib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        for _, KeyName in ipairs(NAMES) do
            local NewWidget = WidgetLib:Create(HUD, SlotClass, PC)
            if valid(NewWidget) then
                NewWidget.SlotType = SLOT_TYPE
                local HBoxSlot = HBox:AddChildToHorizontalBox(NewWidget)
                local BaseHSlot = ArmorW.Slot
                if valid(HBoxSlot) and valid(BaseHSlot) then
                    HBoxSlot:SetPadding(BaseHSlot.Padding)
                    HBoxSlot:SetHorizontalAlignment(BaseHSlot.HorizontalAlignment)
                    HBoxSlot:SetVerticalAlignment(BaseHSlot.VerticalAlignment)
                end
                CustomSlots[KeyName].Widget = NewWidget
            end
        end
    end

    for _, KeyName in ipairs(NAMES) do
        RefreshWidgetVisuals(KeyName)
        SetBagItemLocked(CustomSlots[KeyName].EquippedInvItem, true)
    end
    say("Helmet and Boots boxes are on the inventory")
end

-- What the game itself has: its slot list, and the numbers behind the slot names.
local function Report()
    for _, name in ipairs({ "ESlotType", "EEquipmentSlot" }) do
        local enum = StaticFindObject("/Script/Dungeons." .. name)
        if valid(enum) then
            enum:ForEachName(function(label, value) say(name .. " " .. tostring(value) .. " = " .. label:ToString()) end)
        end
    end
    local EquipComp = GetPlayerComponents()
    if not valid(EquipComp) then return say("no equipment component here") end
    EquipComp.EquipmentSlots:ForEach(function(index, element)
        local slot = element:get()
        if valid(slot) then
            say(string.format("slot %d: type %d, id %d, holding %s", index, slot.SlotTypeId, slot.EquipmentSlotId,
                              valid(slot.Instance) and slot.Instance:GetFullName() or "nothing"))
        end
    end)
end

RegisterKeyBind(Key.F7, function() onGame(Report) end)
RegisterKeyBind(Key.F8, function() onGame(FillFromBag) end)
RegisterKeyBind(Key.F9, function() onGame(Unequip) end)
RegisterKeyBind(Key.F12, function() onGame(SpawnWidgets) end)
say("loaded")

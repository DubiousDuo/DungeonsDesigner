-- CustomRealms (2026-12-18): a "Custom Realms" tab on the mission map. Press it and the maps listed in maps.txt appear
-- as buttons beside it; press one and that map starts. The Designer installs this and keeps its own line in maps.txt.
--
-- maps.txt (beside enabled.txt), one map a line:   Name shown | mission number | level file name
--     My Arena | 2 | designer_my_arena
-- A fourth field is optional: settings for that map only, written to DesignerMaps\trial.txt while it starts:
--     My Arena | 2 | designer_my_arena | rarity=UNIQUE; type=MELEE; speed=1.5; mob_enchant=0.5 -> freezing
-- (keys as in DesignerMaps: rarity, type, speed, damage, health, mob_speed, emerald_health, lives, player_enchant,
-- mob_enchant, replace_melee, replace_ranged). Without it DesignerMaps\trial.txt is used as it is.
-- Another mod or map can add its own line. Lines starting with # are ignored. With no maps.txt, the one map named in
-- DesignerMaps\swap.txt is listed. No maps at all: no tab.
-- How a map starts: the chosen map is written to DesignerMaps\swap.txt (which swaps the level file in when that mission
-- starts), then the map screen is told to start the mission. swap.txt is put back as it was once the level starts or
-- the map screen is opened again. mode.txt holding "select" only picks the mission on the map (press Start yourself);
-- "diamond" is a test that also shows one of the game's own mission diamonds beside the buttons; "grid" shows a diamond
-- with the map's name under it for every map, laid over the mission map in rows of four, instead of the buttons.
-- Pressing a diamond starts its map. "grid x6" pretends there are six maps, to see the layout. "grid page" also puts a
-- background of the game's own over the map (islands, mainland or dimensions: "grid page mainland") so it looks like a
-- page of its own; a map's line may set where its diamond goes: "| x=-200; y=80" (pixels from the middle).
-- A map's rewards, story and modifiers are those of the mission it borrows (number) and of the settings above.
-- What happens is written to log.txt. Hooks and a new-object notice only: no key binds, no loops, no timers.

local folder = (debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", ""))
local SWAP = folder .. "../DesignerMaps/swap.txt"

local SWITCHER_NAME = "UMG_RealmsSwitcher2_C"
local SWITCHER = "/Game/UI/MissionSelectMap/Realms/UMG_RealmsSwitcher2." .. SWITCHER_NAME
local BUTTON = "/Game/UI/MissionSelectMap/Realms/UMG_RealmSwitcherButton.UMG_RealmSwitcherButton_C"
local CLICK = BUTTON .. ":BndEvt__UMG_ContentSizedButton_K2Node_ComponentBoundEvent_0_OnClicked__DelegateSignature"
local MAX_GRID = 24                  -- the grid: six rows of four
local MAX_SHOWN = 8                     -- the tab bar is one row: more would run off the screen

local ours = {}                         -- the address of every button we made -> {kind = "tab"} or {kind = "map", map = ...}
local hooked = {}
local bar = nil                         -- {switcher, box, shown = {buttons}} for the tab bar that is open

local function say(text)
    print("[CustomRealms] " .. text .. "\n")
    local file = io.open(folder .. "log.txt", "a")
    if file then
        file:write(os.date("%H:%M:%S "), text, "\n")
        file:close()
    end
end

local function loaded(path)
    local found = StaticFindObject(path)
    return found and found:IsValid() and found or nil
end

-- work runs before the game's own function; after, if `later` is set (then it runs after instead, and nothing before)
local function hook(path, work, later)
    local key = later and path .. "#after" or path
    if hooked[key] then return end
    local name = path:match(":(.+)$")
    local function guarded(context, ...)
        local fine, trouble = pcall(work, context, ...)
        if not fine then say(name .. " failed: " .. tostring(trouble)) end
    end
    local ok, problem = pcall(RegisterHook, path, later and function() end or guarded, later and guarded or nil)
    hooked[key] = ok
    say((ok and "watching " or "could not watch ") .. name .. (ok and "" or ": " .. tostring(problem)))
end

local function readFile(path)
    local file = io.open(path, "r")
    if not file then return nil end
    local text = file:read("*a")
    file:close()
    return text
end

-- ---- the list ---------------------------------------------------------------------------------------------------
local function pretty(file)
    local text = file:gsub("^designer_", ""):gsub("_", " ")
    return (text:gsub("(%a)([%w']*)", function(first, rest) return first:upper() .. rest end))
end

-- ---- mission numbers of our own -----------------------------------------------------------------------------------
-- A map made in the Designer has a number from 200 up (kept in its map.json, written into maps.txt). The game's list
-- of mission names (ELevelNames) has nothing there, so each number is added once: InsertIntoNames(name, value,
-- index, false) -- that order of arguments is the one that works (tested in game 2026-12-19).
local OWN_FIRST = 200
local numbersAdded = {}
local function ensureNumber(value)
    if numbersAdded[value] ~= nil then return numbersAdded[value] end
    local enum = StaticFindObject("/Script/Dungeons.ELevelNames")
    if not (enum and enum:IsValid()) then return false end         -- not asked again, so it is tried the next time
    local back
    pcall(function() back = enum:GetNameByValue(value):ToString() end)
    if back and back ~= "None" and back ~= "" then numbersAdded[value] = true; return true end
    local total = 0
    enum:ForEachName(function() total = total + 1 end)
    local ok, why = pcall(function() enum:InsertIntoNames("ELevelNames::designer_slot_" .. value, value, total, false) end)
    pcall(function() back = enum:GetNameByValue(value):ToString() end)
    local fine = back ~= nil and back ~= "None" and back ~= ""
    say("mission number " .. value .. (fine and " added to the game's list as " .. tostring(back)
        or (" could NOT be added: " .. tostring(ok and "no error but it reads nothing" or why))))
    numbersAdded[value] = fine
    return fine
end

local slotsWritten = nil
local function maps()
    local list = {}
    for line in (readFile(folder .. "maps.txt") or ""):gmatch("[^\r\n]+") do
        if not line:match("^%s*#") then
            local name, number, file, rest = line:match("^%s*(.-)%s*|%s*(%d+)%s*|%s*([%w_]+)%s*(.*)$")
            if name and name ~= "" then
                local settings, at = {}, {}
                for pair in (rest or ""):gsub("^%s*|", ""):gmatch("[^;]+") do
                    local key, value = pair:match("^%s*([%w_]+)%s*=%s*(.-)%s*$")
                    if key == "x" or key == "y" then
                        at[key] = tonumber(value)                -- where its diamond goes on the page, in pixels from the middle
                    elseif key and value ~= "" then
                        settings[#settings + 1] = key .. "=" .. value
                    end
                end
                list[#list + 1] = { name = name, number = tonumber(number), file = file, settings = settings,
                                    x = at.x, y = at.y }
                if tonumber(number) >= OWN_FIRST then ensureNumber(tonumber(number)) end
            end
        end
    end
    if #list == 0 then
        local number, file = (readFile(SWAP) or ""):match("^%s*(%d+)%s*=%s*([%w_]+)")
        if number then list[1] = { name = pretty(file), number = tonumber(number), file = file, settings = {} } end
    end
    -- Tell the SlotRecords dll (Mods\SlotRecords) which real mission's record each of our numbers should use for loot and
    -- the like (a number of ours has none; without a record a finished map creates no reward). The donor is the mission
    -- number in donor.txt (2 = Creeper Woods when that file is missing). Harmless if the dll is not installed.
    local donor = tonumber((readFile(folder .. "donor.txt") or ""):match("%d+")) or 2
    local slots = {}
    for _, one in ipairs(list) do
        if one.number and one.number >= OWN_FIRST then slots[#slots + 1] = one.number .. "=" .. donor end
    end
    local text = table.concat(slots, "\n") .. (#slots > 0 and "\n" or "")
    if text ~= slotsWritten then
        local file = io.open(folder .. "slots.txt", "w")
        if file then file:write(text); file:close(); slotsWritten = text end
        say("slots.txt written: " .. (#slots > 0 and table.concat(slots, ", ") or "(none)"))
    end
    return list
end

-- ---- starting a map ---------------------------------------------------------------------------------------------
local armed = nil                       -- {before = what swap.txt held, beforeTrial = what trial.txt held (or false)}
local TRIAL = folder .. "../DesignerMaps/trial.txt"
local last = { difficulty = 1, threat = 0 }   -- the choice of the last mission started from the map's own buttons

local function write(path, text)
    local file = io.open(path, "w")
    if not file then return false end
    file:write(text)
    file:close()
    return true
end

local function disarm(why)
    if not armed then return end
    if armed.before then write(SWAP, armed.before) else os.remove(SWAP) end
    if armed.changedTrial then
        if armed.beforeTrial then write(TRIAL, armed.beforeTrial) else os.remove(TRIAL) end
    end
    armed = nil
    say("swap.txt put back (" .. why .. ")")
end

local function mode()
    local text = (readFile(folder .. "mode.txt") or ""):lower()
    return text:find("select", 1, true) and "select" or "start"
end

-- Writes swap.txt (and trial.txt) for a map, remembering what they held. Returns false if DesignerMaps is missing.
local function arm(map)
    if not armed then armed = { before = readFile(SWAP) or false, beforeTrial = readFile(TRIAL) or false } end
    if not write(SWAP, map.number .. "=" .. map.file .. "\n") then
        armed = nil
        say("cannot arm " .. map.name .. ": the DesignerMaps mod is not installed (no DesignerMaps folder)")
        return false
    end
    map.settings = map.settings or {}
    if #map.settings > 0 then
        armed.changedTrial = true
        write(TRIAL, table.concat(map.settings, "\n") .. "\n")
        say("settings for this map: " .. table.concat(map.settings, "; "))
    end
    return true
end

local starting = false                  -- true while start() picks a mission itself

local function start(map)
    if not arm(map) then return end
    local widget = FindFirstOf("UMG_MissionSelectMapWidget_C")
    if not (widget and widget:IsValid()) then
        return say("cannot start " .. map.name .. ": the mission map's widget was not found")
    end
    say("starting " .. map.name .. " (mission " .. map.number .. ", " .. map.file .. "), mode " .. mode() ..
        ", difficulty " .. last.difficulty .. ", threat " .. last.threat)
    starting = true
    if mode() == "start" then
        -- Difficulty 0 and threat 0 are "Invalid" in the game's lists (difficulties are 1 to 3): the first try used 0 and
        -- the map came up with no mobs and no working reward chest. Now: the last real start's choice, else difficulty 1.
        local ok, problem = pcall(function()
            widget:LoadMission({ levelName = map.number, difficulty = last.difficulty, threatLevel = last.threat })
        end)
        if ok then starting = false; return say("LoadMission answered without an error") end
        say("LoadMission failed: " .. tostring(problem) .. "  (trying select instead)")
    end
    local ok, problem = pcall(function() widget:SelectMission(map.number) end)
    starting = false
    say(ok and "SelectMission answered without an error: the mission is picked on the map, press Start"
        or ("SelectMission failed: " .. tostring(problem)))
end

-- ---- the buttons ------------------------------------------------------------------------------------------------
local function newButton(switcher, box, text)
    local class = loaded(BUTTON)
    local library = loaded("/Script/UMG.Default__WidgetBlueprintLibrary")
    local button = library:Create(switcher, class, switcher:GetOwningPlayer())
    local slot = box:AddChildToHorizontalBox(button)
    pcall(function() slot:SetPadding(box:GetChildAt(0).Slot.Padding) end)
    button.RealmName:SetText(FText(text))
    -- the game's tab bar lights every button whose realm is the one asked for; a new button's realm is the enum's
    -- first real value (Mainland), which is why ours lit up with Mainland. Ours belongs to realm 4.
    pcall(function() button.Realm = 4 end)
    return button
end

local MARKER = "/Game/UI/MissionSelectMap/Marker/Buttons/UMG_MissionMarkerButton.UMG_MissionMarkerButton_C"
local MARKER_RELEASED = MARKER .. ":BndEvt__UMG_ContentSizedButton_K2Node_ComponentBoundEvent_10_OnReleased__DelegateSignature"
local MARKER_PRESSED = MARKER .. ":BndEvt__UMG_ContentSizedButton_K2Node_ComponentBoundEvent_9_OnPressed__DelegateSignature"

local collapse                          -- defined below

local function markerReleased(context)
    local one = ours[context:get():GetAddress()]
    if not one then return end
    say("diamond released: " .. one.map.name)
    if one.kind == "map" then
        local map = one.map
        -- collapse() removes the very widget that is reporting this release: start first, tidy up after
        start(map)
        collapse()
    end
end

-- One of the game's own mission diamonds for a map. With a name, it is put in a box with the name under it (a test:
-- making plain boxes and text from Lua is untried). Pressing it starts the map. Returns what to add to the bar.
local function cell(map, named)
    local class = loaded(MARKER)
    if not class then return say("diamond: the game's marker class is not loaded") end
    local library = loaded("/Script/UMG.Default__WidgetBlueprintLibrary")
    local owner = bar.switcher:GetOwningPlayer()
    local marker = library:Create(bar.switcher, class, owner)
    say("diamond: made " .. marker:GetFullName())
    local ok, problem = pcall(function() marker:SetFullState(map.number, 1, false, false) end)
    say("diamond: SetFullState " .. (ok and "answered without an error" or ("failed: " .. tostring(problem))))
    ours[marker:GetAddress()] = { kind = "map", map = map }
    hook(MARKER_RELEASED, markerReleased)
    hook(MARKER_PRESSED, function(context)
        if ours[context:get():GetAddress()] then say("diamond pressed") end
    end)
    local shown = marker
    if named then
        local fine, trouble = pcall(function()
            local stack = StaticConstructObject(StaticFindObject("/Script/UMG.VerticalBox"), bar.switcher)
            local label = StaticConstructObject(StaticFindObject("/Script/UMG.TextBlock"), stack)
            label:SetText(FText(map.name))
            pcall(function() label:SetFont(bar.tab.RealmName.Font) end)
            pcall(function() label:SetJustification(1) end)
            stack:AddChildToVerticalBox(marker)
            stack:AddChildToVerticalBox(label)
            shown = stack
        end)
        say("diamond: name under it " .. (fine and "made" or ("failed, diamond alone: " .. tostring(trouble))))
    end
    return shown
end

local COLUMNS = 4

-- A grid of cells laid over the mission map (a test: where it goes depends on what the map's top widget is).
-- Returns the grid, or nil with the reason logged; the cells are then put in the tab bar's row instead.
local BACKGROUNDS = {
    islands = "/Game/UI/MissionSelectMap/Background/Maps/UMG_MissionMapBackgroundIslands.UMG_MissionMapBackgroundIslands_C",
    mainland = "/Game/UI/MissionSelectMap/Background/Maps/UMG_MissionMapBackgroundMainland.UMG_MissionMapBackgroundMainland_C",
    dimensions = "/Game/UI/MissionSelectMap/Background/Maps/UMG_MissionMapBackgroundOtherDimensions.UMG_MissionMapBackgroundOtherDimensions_C",
}
local SPACING_X, SPACING_Y = 380, 300       -- names are wider than the diamonds

-- Test: a page of its own, built INSIDE the game's current realm map, so the game's own dragging and camera apply:
-- our background goes into the realm's background panel (its camera offset is forwarded to ours), our diamonds into
-- the realm's marker canvas, and the realm's own background and markers are hidden while the page is open.
local GENERIC = "/Game/UI/MissionSelectMap/Realms/UMG_MapRealmGeneric.UMG_MapRealmGeneric_C"
local MARKER_FULL = "/Game/UI/MissionSelectMap/Marker/UMG_MissionMarker.UMG_MissionMarker_C"
local MARKER_BASE = "/Game/UI/MissionSelectMap/Marker/UMG_MissionMarkerBase.UMG_MissionMarkerBase_C"
local MAP_WIDGET = "/Game/UI/MissionSelectMap/UMG_MissionSelectMapWidget.UMG_MissionSelectMapWidget_C"

local function hide(part, label)
    local was = part:GetVisibility()
    part:SetVisibility(2)                                    -- Hidden
    bar.hidden[#bar.hidden + 1] = { widget = part, was = was }
    if label then say("page:   hid " .. label .. " (was " .. tostring(was) .. ")") end
end

local function className(object)
    local ok, name = pcall(function() return object:GetClass():GetFName():ToString() end)
    return ok and name or "?"
end

-- list: the maps behind the cells, for their x and y (else rows of four, centered on the realm's own markers).
-- The drag surface limits panning to the size of the realm's art; our realm has none, so it could not be dragged. While
-- our realm is shown the limits are off (what they were is kept and put back when another realm is shown).
local function dragFree(widget, on)
    local drag = widget.UMG_DragSurfaceMap
    if not (drag and drag:IsValid()) then return end
    if on then
        bar.dragWas = bar.dragWas or {}
        local was = bar.dragWas
        if was.saved == nil then
            pcall(function() was.enabled, was.rubber = drag.EnabledBounds, drag.hasRubberMargin end)
            was.saved = true
            say("drag: limits were EnabledBounds " .. tostring(was.enabled) .. ", hasBounds " .. tostring(drag.hasBounds) ..
                ", rubber " .. tostring(was.rubber) .. ", Disabled " .. tostring(drag.Disabled))
        end
        pcall(function() drag.EnabledBounds = false; drag.hasBounds = false; drag.hasRubberMargin = false end)
    elseif bar.dragWas and bar.dragWas.saved then
        local was = bar.dragWas
        pcall(function() drag.EnabledBounds = was.enabled; drag.hasRubberMargin = was.rubber end)
        was.saved = nil
        say("drag: limits put back")
    end
end

-- GetMissionMarker returns the FIRST marker of the mission: the real one in its own realm. Ours are moved in front of it.
local function ourMarkersFirst(widget)
    local list = widget.MissionButtons
    if not list then return end
    local items = {}
    local fine, why = pcall(function()
        list:ForEach(function(index, element) items[#items + 1] = { index = index, object = element:get() } end)
    end)
    if not fine then return say("order: could not read MissionButtons: " .. tostring(why)) end
    local moved = 0
    for _, mine in ipairs(items) do
        if ours[mine.object:GetAddress()] then
            for _, other in ipairs(items) do
                if other.index < mine.index and not ours[other.object:GetAddress()]
                    and other.object.LevelName == mine.object.LevelName then
                    local ok, trouble = pcall(function()
                        list[other.index] = mine.object
                        list[mine.index] = other.object
                    end)
                    if ok then
                        other.object, mine.object = mine.object, other.object
                        moved = moved + 1
                    else
                        return say("order: could not swap the marker list: " .. tostring(trouble))
                    end
                    break
                end
            end
        end
    end
    say("order: " .. #items .. " markers listed, " .. moved .. " of ours moved ahead of the real ones")
end

-- Writes every entry of ELevelNames (name=value) to levels.txt, once, so the free mission slots can be chosen.
local levelsDumped = false
local function dumpLevels()
    if levelsDumped then return end
    levelsDumped = true
    local enum = StaticFindObject("/Script/Dungeons.ELevelNames")
    if not (enum and enum:IsValid()) then return say("levels: ELevelNames was not found") end
    local lines = {}
    enum:ForEachName(function(name, value) lines[#lines + 1] = name:ToString() .. "=" .. tostring(value) end)
    local file = io.open(folder .. "levels.txt", "w")
    if file then file:write(table.concat(lines, "\n"), "\n"); file:close() end
    say("levels: " .. #lines .. " entries written to levels.txt")
end

-- the game's click path for our diamonds (arming the map, keeping the realm, focus), installed once
local DRAG = "/Game/UI/MissionSelectMap/UMG_DragSurface.UMG_DragSurface_C"
local dragLogs = { down = 0, moved = 0, up = 0 }
local function dragState(drag)
    local function read(name) local ok, v = pcall(function() return drag[name] end); return ok and tostring(v) or "?" end
    local pos = "?"
    pcall(function() local p = drag.position; pos = string.format("%.0f,%.0f", p.X, p.Y) end)
    local vis = "?"
    pcall(function() vis = tostring(drag:GetVisibility()) end)
    return "vis " .. vis .. ", disabled " .. read("disabled") .. ", dragging " .. read("dragging") .. ", pressed " .. read("pressed") ..
        ", EnabledBounds " .. read("EnabledBounds") .. ", hasBounds " .. read("hasBounds") .. ", rubber " .. read("hasRubberMargin") .. ", position " .. pos
end

local ourSlots = {}                     -- mission numbers of our diamonds (set when the page is built)
local followHook                        -- set to followOwnDrag once that is defined
local function pageHooks()
    if not bar.dragWatched then
        bar.dragWatched = true
        hook(DRAG .. ":OnMouseButtonDown", function(context)
            local ours4 = false
            pcall(function() ours4 = bar and bar.fresh and bar.fresh:IsValid() and bar.fresh:GetVisibility() == 4 end)
            if dragLogs.down < 120 then dragLogs.down = dragLogs.down + 1; say("drag input: mouse DOWN (realm 4 shown: " .. tostring(ours4) .. ", ours: " .. tostring(bar and bar.ownDrag and context:get():GetAddress() == bar.ownDrag:GetAddress()) .. "): " .. dragState(context:get())) end
        end)
        hook(DRAG .. ":OnMouseButtonUp", function(context)
            local ours4 = false
            pcall(function() ours4 = bar and bar.fresh and bar.fresh:IsValid() and bar.fresh:GetVisibility() == 4 end)
            if ours4 and dragLogs.up < 120 then dragLogs.up = dragLogs.up + 1; say("drag input: mouse UP in realm 4 reached the drag surface: " .. dragState(context:get())) end
        end)
        hook(DRAG .. ":SetPosition", function(context, position)
            local moved = false
            pcall(function() local p = position:get(); moved = (p.X ~= 0 or p.Y ~= 0) end)
            local ours4 = false
            pcall(function() ours4 = bar and bar.fresh and bar.fresh:IsValid() and bar.fresh:GetVisibility() == 4 end)
            if ours4 and moved and dragLogs.moved < 8 then dragLogs.moved = dragLogs.moved + 1; say("drag input: SetPosition to a new place: " .. dragState(context:get())) end
            -- a second driver for the pan: the realm container's tick is not always there (see the "not following" log)
            if ours4 and followHook and bar and bar.ownDrag then
                local mine = false
                pcall(function() mine = context:get():GetAddress() == bar.ownDrag:GetAddress() end)
                if mine then pcall(followHook) end
            end
        end)
    end
        hook(MAP_WIDGET .. ":SelectMission", function(context, levelParam)
            -- the map's own SelectMission follows a press on one of our diamonds: that must not undo what the press armed
            if not starting and not (bar and bar.selecting) then disarm("another mission was picked") end
            -- a real mission was chosen (the NEW / View Next button and the G key do this): the game is about to move to its
            -- realm, so our hold must end, like a press on one of the game's tabs
            local level
            pcall(function() level = levelParam:get() end)
            if bar and bar.holding and level and not ourSlots[level] then
                if bar.tab then pcall(function() bar.tab:SetIsCurrent(false) end) end
                bar.selecting, bar.holding = nil, nil
                say("a real mission (" .. tostring(level) .. ") was chosen: the hold on our realm ends")
            end
        end)
        hook(MARKER_BASE .. ":SelectMission", function(context)
            local pressed = context:get()
            local mine = bar and ours[pressed:GetAddress()]
            say("diamond pressed: " .. (mine and "ours" or "a real one"))
            if mine then
                bar.clicked, bar.selecting, bar.logged = pressed, true, 0
                -- arm the swap now: this has to be a pre-hook, a post-hook on this Blueprint function never fires
                if mine.kind == "map" and arm(mine.map) then
                    say("picked " .. mine.map.name .. " (mission " .. tostring(mine.map.number) .. "): swap.txt armed with " ..
                        mine.map.number .. "=" .. mine.map.file)
                end
            end
        end)
        hook(MAP_WIDGET .. ":SetDesiredRealm", function(context, realmParam)
            local asked
            pcall(function() asked = realmParam:get() end)
            -- while our page is open the realm is not to change: a press on one of the game's tabs runs our click
            -- hook first, which closes the page, so those requests are let through
            if not bar then return end
            local hold = bar and bar.pageRealm and (bar.page or bar.holding)
            local change = hold and asked ~= nil and asked ~= bar.pageRealm
            bar.logged = (bar.logged or 0) + 1
            if bar.logged <= 40 then
                say("realm change asked for: " .. tostring(asked) .. " (page open: " .. tostring(bar and bar.page) ..
                    (change and "; kept on " .. tostring(bar.pageRealm) or "") .. ")")
            end
            if change then pcall(function() realmParam:set(bar.pageRealm) end) end
        end)
        hook(MAP_WIDGET .. ":SetFocusOnMissionMarker", function(context, marker)
            if not (bar and (bar.page or bar.holding) and bar.pageMarkers) then return end
            local real = marker:get()
            if not (real and real:IsValid()) or ours[real:GetAddress()] then return end
            local level = real.LevelName
            local pick = bar.clicked
            if not (pick and pick:IsValid() and pick.LevelName == level) then
                pick = nil
                for _, mine in ipairs(bar.pageMarkers) do
                    if mine:IsValid() and mine.LevelName == level then pick = mine; break end
                end
            end
            if not pick then return end
            local set, why = pcall(function() marker:set(pick) end)
            say("focus: the game picked the real marker of mission " .. tostring(level) .. "; handed it ours: " ..
                (set and "yes" or tostring(why)))
        end)
        hook(MAP_WIDGET .. ":SetFocusOnMissionMarker", function(context)
            -- the game keeps the marker it was given and checks it every frame: make sure that is ours
            if not (bar and (bar.page or bar.holding) and bar.clicked and bar.clicked:IsValid()) then return end
            pcall(function() context:get().focusOnMissionMarker = bar.clicked end)
        end, true)
end

-- Our own fourth realm is the game's empty base realm: it has no map parts of its own (no marker canvas, no background,
-- and every one of its functions asks a "generic part" it does not have). So the diamonds go in a canvas of ours that
-- fills the map's pan container (it moves with dragging), and the game is told about each one through the realm's own
-- NewBaseMarkerAdded, which is what a real realm's generic part does. Small labelled marks show where things are.
-- The words of a map of our own: the game looks a mission's name, story title and story up by its number in its own
-- text, and there is nothing there for a number of ours (the diamond reads "<UNKNOWN>"). These three native functions
-- answer for such a number from texts.txt ("file|field|text", written by the Designer); the file's number is the one in
-- maps.txt. Post-hooks: the return value comes first, then the argument.
local DEFS = "/Script/Dungeons.MissionDefs"
local wordLogs = {}
local wordCache = {}                  -- read once per game run: the Designer only changes the files while the game is closed
local function wordsOf(number)
    if wordCache[number] ~= nil then return wordCache[number] or nil end
    local file
    for _, one in ipairs(maps()) do
        if one.number == number then file = one.file; break end
    end
    if not file then wordCache[number] = false; return nil end
    local found = {}
    for line in (readFile(folder .. "texts.txt") or ""):gmatch("[^\r\n]+") do
        local owner, field, text = line:match("^([%w_]+)|([%w_]+)|(.*)$")
        if owner == file and text and text ~= "" then found[field] = text end
    end
    wordCache[number] = found
    return found
end

local function wordHooks()
    for name, field in pairs({ GetMissionDisplayName = "name", GetMissionDisplayStoryTitle = "story_title",
                               GetMissionDisplayStoryContents = "story" }) do
        hook(DEFS .. ":" .. name, function(context, ...)
            local args = { ... }
            local result, level = args[1], nil
            pcall(function() level = args[2]:get() end)
            if not (level and level >= OWN_FIRST and result) then return end
            local words = wordsOf(level)
            local text = words and words[field]
            if not text then return end
            local ok, why = pcall(function() result:set(FText(text)) end)
            if not ok then ok, why = pcall(function() result:set(text) end) end
            wordLogs[name] = (wordLogs[name] or 0) + 1
            if wordLogs[name] <= 3 then
                say("words: " .. name .. "(" .. tostring(level) .. ") answered '" .. text:sub(1, 40) .. "': " ..
                    (ok and "set" or ("NOT set: " .. tostring(why))))
            end
        end, true)
    end
end

-- Card art (first test): the mission banner and the loading screen ask these two for a mission's picture. For a number of
-- ours they get Creeper Woods' loading picture, which the Designer's "loading picture" replaces in the game's files
-- (one picture for all of our maps for now). The soft one returns a soft object pointer, which Lua can hardly read:
-- what works is logged.
local ART = "/Game/UI/Materials/LoadingScreens/loadingCreeperWoods.loadingCreeperWoods"
local artLogs = {}
local artObject
local function artSay(key, text)
    artLogs[key] = (artLogs[key] or 0) + 1
    if artLogs[key] <= 3 then say("art: " .. text) end
end
local function artTexture()
    if artObject and artObject:IsValid() then return artObject end
    artObject = loaded(ART)
    if not artObject then
        local ok, got = pcall(function() return LoadAsset(ART) end)
        say("art: LoadAsset: " .. (ok and (type(got) .. " " .. tostring(got)) or ("error " .. tostring(got))))
        if ok and got and type(got) == "userdata" and got.IsValid and got:IsValid() then artObject = got end
        artObject = artObject or loaded(ART)
    end
    return artObject
end

-- puts the picture straight on the banner(s) of the mission panel
local function paintBanners(texture)
    for _, banner in ipairs(FindAllOf("UMG_MissionBanner_C") or {}) do
        local image
        pcall(function() image = banner.BannerImage end)
        if banner:IsValid() and image and image:IsValid() then
            local ok, why = pcall(function() image:SetBrushFromTexture(texture, false) end)
            artSay("brush", "BannerImage:SetBrushFromTexture -> " .. (ok and "no error" or tostring(why)))
        end
    end
end

local function artHooks()
    for _, name in ipairs({ "GetMissionLoadingScreenTexture", "GetMissionLoadingScreenSoftTexture" }) do
        hook(DEFS .. ":" .. name, function(context, ...)
            local args = { ... }
            local result, level = args[1], nil
            pcall(function() level = args[2]:get() end)
            if not (level and level >= OWN_FIRST and result) then return end
            local texture = artTexture()
            if not texture then return artSay(name, name .. "(" .. tostring(level) .. "): the picture could not be loaded") end
            -- The soft one's return value is a soft object pointer, not an object: writing an object into it crashed the
            -- game (2026-12-19). Only the plain-object one may be set; the banner is painted directly instead.
            if name == "GetMissionLoadingScreenTexture" then
                local ok, why = pcall(function() result:set(texture) end)
                artSay(name, name .. "(" .. tostring(level) .. ") set with the object: " .. (ok and "no error" or tostring(why)))
            end
            pcall(paintBanners, texture)
        end, true)
    end
end

-- The loading screen's "Travelling to <name>" asks for the display name of the level being started (it is given the
-- level settings, whose file name is ours).
local function loadingNameHook()
    hook("/Script/Dungeons.LevelSettingsUtil:GetLevelDisplayName", function(context, ...)
        local args = { ... }
        local result, file = args[1], nil
        pcall(function() file = args[2]:get().levelFilename:ToString() end)
        if not (file and file:sub(1, 9) == "designer_" and result) then return end
        local label
        for _, one in ipairs(maps()) do
            if one.file == file then label = one.name; break end
        end
        if not label then return end
        local ok, why = pcall(function() result:set(FText(label)) end)
        artSay("loadname", "GetLevelDisplayName(" .. file .. ") answered '" .. label .. "': " .. (ok and "set" or tostring(why)))
    end, true)
end

-- What the game asks, for finding out how the story button and the loading screen get their words (2026-12-19): each
-- different level a name or story function is asked about is logged once, and the story button's own checks for ours.
local asked = {}
local function spyHooks()
    -- (the three display functions are NOT spied on here: hook() keeps one hook per path, and wordHooks() must own them)
    for _, name in ipairs({
                            "GetMissionVariationType", "IsTutorial", "IsMissionThreatLevelSelectorHidden",
                            "IsXPAllowed", "IsTrial", "IsTowerMission", "IsSecret", "IsSalvageEnabled", "IsOfflineOnly",
                            "IsHyperMission", "GetMissionRequiresOfferings", "GetMissionNightModeType", "GetMissionUITheme",
                            "GetMissionExtraChallenge" }) do
        hook(DEFS .. ":" .. name, function(context, ...)
            local args = { ... }
            local level, result
            pcall(function() level = args[2]:get() end)
            pcall(function() result = args[1]:get() end)
            -- every real mission answers 1 (a plain mission); a number of ours answers 0, and the mission panel then skips the
            -- story button and its title (seen 2026-12-19). Answer 1 for ours.
            if name == "GetMissionVariationType" and level and level >= OWN_FIRST and args[1] then
                local was
                pcall(function() was = args[1]:get() end)
                local ok, why = pcall(function() args[1]:set(1) end)
                if not asked.variation then
                    asked.variation = true
                    say("variation: GetMissionVariationType(" .. tostring(level) .. ") was " .. tostring(was) .. ", set to 1: " ..
                        (ok and "no error" or tostring(why)))
                end
                return
            end
            local key = name .. ":" .. tostring(level)
            if asked[key] then return end
            asked[key] = true
            local shown = tostring(result)
            pcall(function() if result and result.ToString then shown = result:ToString() end end)
            say("asked: " .. name .. "(" .. tostring(level) .. ") answered '" .. shown .. "'")
        end, true)
    end
    for _, path in ipairs({ "/Game/UI/MissionSelectMap/Inspector/UMG_MissionSelectedInspector.UMG_MissionSelectedInspector_C:UpdateStoryContent",
                            "/Game/UI/MissionSelectMap/Inspector/UMG_MissionSelectedInspector.UMG_MissionSelectedInspector_C:GetShouldAlwaysShowStory",
                            "/Game/UI/BPL_UIMissions.BPL_UIMissions_C:GetMissionStoryTitle" }) do
        hook(path, function(context, ...)
            local key = path .. "#called"
            asked[key] = (asked[key] or 0) + 1
            if asked[key] <= 3 then say("asked: " .. path:match(":(.+)$") .. " was called (" .. asked[key] .. ")") end
        end)
    end
end

-- Why is our map's reward chest empty? (2026-12-19) Logging only: which reward functions the game calls after a map of
-- ours is finished, how often, and what the ones with an answer say. Nothing is changed.
local rewardCalls = {}

-- Hand the players' memory addresses to the RewardTracer dll (Mods\RewardTracer), which watches each one's pending reward
-- count and logs the game code that changes it (tracer.log in that mod's folder). Harmless if the dll is not installed.
local function tracerTargets(why)
    local lines, seen = {}, {}
    for _, class in ipairs({ "BP_PlayerCharacter_C", "PlayerCharacter" }) do
        local found = FindAllOf(class)
        for _, player in ipairs(found or {}) do
            local ok, address = pcall(function() return player:GetAddress() end)
            if ok and address and not seen[address] then
                seen[address] = true
                lines[#lines + 1] = string.format("%.0f", address)
            end
        end
    end
    local file = io.open(folder .. "tracer_target.txt", "w")
    if file then file:write(table.concat(lines, "\n"), "\n"); file:close() end
    say("tracer: " .. #lines .. " player address(es) written (" .. why .. ")")
end

local function rewardSpy()
    pcall(tracerTargets, "map opened")
    local plain = {                                              -- called before: just count
        "/Script/Dungeons.MissionProgressHandler:OnMissionFinished",
        "/Script/Dungeons.MissionProgressHandler:MulticastMissionFinished",
        "/Script/Dungeons.MissionProgressHandler:PlayMissionEndVideo",
        "/Script/Dungeons.MissionProgressHandler:OnEndVideoFinished",
        "/Script/Dungeons.MissionProgressComponent:SetCompletedMission",
        "/Script/Dungeons.MissionSelectorComponent:ClientRequestFinished",
        "/Script/Dungeons.PostGameWidget:GetMissionFinishedSummary",
        "/Game/UI/MissionLoot/UMG_MissionLoot.UMG_MissionLoot_C:Construct",
        "/Game/UI/MissionLoot/UMG_MissionLoot.UMG_MissionLoot_C:HasAnyPendingRewards",
        "/Game/UI/MissionLoot/UMG_MissionLoot.UMG_MissionLoot_C:PendingRewardsNum",
        "/Script/Dungeons.DungeonsGameMode:OnOpenLootChest",
        "/Script/Dungeons.LootActor:Open",
        "/Script/Dungeons.LootUnlockerComponent:RequestUnlock",
        "/Script/Dungeons.PlayerCharacter:StorePendingRewardItem",
        "/Script/Dungeons.PlayerCharacter:ClaimPendingRewardItem",
        "/Script/Dungeons.MissionChancesUtil:GetMapRewardItemTypeChances",
        "/Game/UI/MissionLoot/UMG_MissionLoot.UMG_MissionLoot_C:TryClaimPlayerRewards",
        "/Game/UI/MissionLoot/UMG_MissionLoot.UMG_MissionLoot_C:ShowItemReward",
        "/Game/UI/MissionLoot/UMG_MissionLootReward.UMG_MissionLootReward_C:SetupLevelCompletionReward",
        "/Game/UI/MissionLoot/UMG_MissionLootSummary.UMG_MissionLootSummary_C:SetNumRewards",
    }
    for _, path in ipairs(plain) do
        hook(path, function(context, ...)
            rewardCalls[path] = (rewardCalls[path] or 0) + 1
            if rewardCalls[path] <= 4 then say("reward: " .. path:match(":(.+)$") .. " called (" .. rewardCalls[path] .. ")") end
            if path:find("MulticastMissionFinished", 1, true) or path:find("ClientRequestFinished", 1, true) then
                pcall(tracerTargets, path:match(":(.+)$"))
            end
        end)
    end
    local answers = {                                            -- native, with an answer: log it after the game has made it
        "/Script/Dungeons.PlayerCharacter:NumPendingRewards",
        "/Script/Dungeons.PlayerCharacter:HasPendingRewardItem",
        "/Script/Dungeons.MissionProgressComponent:DoesMissionHaveNewRewards",
        "/Script/Dungeons.MissionThemeDefs:hasRewards",
    }
    for _, path in ipairs(answers) do
        hook(path, function(context, ...)
            local args = { ... }
            rewardCalls[path] = (rewardCalls[path] or 0) + 1
            if rewardCalls[path] > 6 then return end
            local shown = {}
            for i, a in ipairs(args) do
                local ok, v = pcall(function() return a:get() end)
                shown[#shown + 1] = i .. "=" .. (ok and tostring(v) or "?")
            end
            say("reward: " .. path:match(":(.+)$") .. " answered [" .. table.concat(shown, ", ") .. "]")
        end, true)
    end
end


local PROGRESS = "/Script/Dungeons.MissionProgressComponent"
local slotLogs = 0
local function slotHooks()
    -- a marker asks the progress component whether its mission is revealed and unlocked; a slot of ours has no progress,
    -- so the marker would hide itself. Answer yes for our slots only.
    for _, name in ipairs({ "IsMissionRevealed", "IsMissionUnlocked" }) do
        hook(PROGRESS .. ":" .. name, function(context, ...)
            local args = { ... }
            local result = args[1]                    -- a post-hook hands over the return value first
            local level
            pcall(function() level = args[3]:get() end)
            if slotLogs < 6 then
                local shown = {}
                for i, a in ipairs(args) do
                    local ok, v = pcall(function() return a:get() end)
                    shown[#shown + 1] = i .. "=" .. (ok and tostring(v) or "?") .. "(" .. type(v) .. ")"
                end
                say("slot: " .. name .. " arguments: " .. #args .. " [" .. table.concat(shown, ", ") .. "]")
            end
            if slotLogs < 12 and level then
                local seen
                pcall(function() seen = result:get() end)
                slotLogs = slotLogs + 1
                say("slot: " .. name .. "(" .. tostring(level) .. ") answered " .. tostring(seen) .. (ourSlots[level] and " [ours]" or ""))
            end
            if level and ourSlots[level] and result then
                local before
                pcall(function() before = result:get() end)
                pcall(function() result:set(true) end)
                say("slot: " .. name .. "(" .. tostring(level) .. ") was " .. tostring(before) .. ", changed to true")
            end
        end, true)
    end
end

-- The Inspector opens on the left and pushes the map aside; our region must start where it ends.
local fitLogs = 0
local function fitRegion()
    if not (bar and bar.regionSlot) then return end
    bar.fitTick = (bar.fitTick or 0) + 1
    if bar.fitTick % 8 ~= 0 then return end
    local box = bar.inspectorBox
    if not (box and box:IsValid()) then
        box = nil
        for _, candidate in ipairs(FindAllOf("SizeBox") or {}) do
            local ok, name = pcall(function() return candidate:GetFName():ToString() end)
            if ok and name == "InspectorSizeBox" then box = candidate end
        end
        bar.inspectorBox = box
        if not box then return end
    end
    local width, viewW, scale = 0, 0, 1
    pcall(function() width = box:GetDesiredSize().X end)
    local layout = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary")
    pcall(function() viewW = layout:GetViewportSize(box).X end)
    pcall(function() scale = layout:GetViewportScale(box) end)
    if not (viewW and viewW > 0) then return end
    local left = math.max(0, math.min(0.7, (width * scale) / viewW))
    if math.abs(left - (bar.regionLeft or 0)) > 0.004 then
        bar.regionLeft = left
        pcall(function() bar.regionSlot:SetAnchors({ Minimum = { X = left, Y = 0.13 }, Maximum = { X = 1, Y = 0.74 } }) end)
        if fitLogs < 12 then fitLogs = fitLogs + 1; say(string.format("region: inspector width %.0f, scale %.2f, viewport %.0f: region starts at %.3f", width, scale, viewW, left)) end
    end
end

-- each frame while realm 4 is shown: the position of our drag surface is handed to the game's, which moves the map
local followLogs = 0
local following, followErrors = false, 0
local function followCore()
    if not (bar and bar.ownDrag and bar.stockDrag) then return end
    local mine, stock = bar.ownDrag, bar.stockDrag
    local function stop(why)
        if bar.lastStop ~= why then
            bar.lastStop = why
            bar.stopLogs = (bar.stopLogs or 0) + 1
            if bar.stopLogs <= 30 then say("drag: not following (" .. why .. ")") end
        end
    end
    if not mine:IsValid() then return stop("our surface is gone") end
    if not stock:IsValid() then return stop("the game's surface is gone") end
    if not (bar.fresh and bar.fresh:IsValid()) then return stop("our layer is gone") end
    local vis = tostring(bar.fresh:GetVisibility())
    if vis ~= "4" then return stop("our layer is hidden, visibility " .. vis) end
    bar.lastStop = nil
    local pressed = mine.pressed
    -- a press that never ends would be a lost mouse release: say so once per press
    if pressed then
        bar.pressedSince = bar.pressedSince or os.clock()
        if not bar.longLogged and os.clock() - bar.pressedSince > 4 then
            bar.longLogged = true
            local p = mine.position
            say(string.format("drag: our surface has been pressed for %.0f s (position %.0f, %.0f): a release may have been lost", os.clock() - bar.pressedSince, p.X, p.Y))
        end
    else
        bar.pressedSince, bar.longLogged = nil, nil
    end
    if pressed ~= bar.ownPressed then
        bar.ownPressed = pressed
        if followLogs < 120 then followLogs = followLogs + 1; say("drag: our own surface pressed = " .. tostring(pressed)) end
    end
    -- the view may not wander off: no further than the diamonds plus about a screen
    local reach = bar.extent or { x = 0, y = 0 }
    local limitX, limitY = reach.x + 250, reach.y + 250
    do
        local p = mine.position
        local cx, cy = math.max(-limitX, math.min(limitX, p.X)), math.max(-limitY, math.min(limitY, p.Y))
        if cx ~= p.X or cy ~= p.Y then
            bar.clamped = (bar.clamped or 0) + 1
            if bar.clamped <= 6 then say(string.format("drag: position %.0f, %.0f held to %.0f, %.0f", p.X, p.Y, cx, cy)) end
            pcall(function() mine:SetPosition({ X = cx, Y = cy }) end)
            pcall(function() mine:SetVelocity({ X = 0, Y = 0 }) end)
        end
    end
    if pressed or mine.dragging then
        local p = mine.position
        stock:SetPosition({ X = p.X, Y = p.Y })
    elseif not stock.dragging then
        local p = stock.position
        mine:SetPosition({ X = p.X, Y = p.Y })
    end
    if bar.panSlot then
        local p = stock.position
        bar.panSlot:SetPosition({ X = p.X, Y = p.Y })
        local q0 = mine.position
        if (math.abs(q0.X) > 600 or math.abs(q0.Y) > 400 or math.abs(p.X) > 600 or math.abs(p.Y) > 400)
            and os.clock() - (bar.beat or 0) > 0.4 and (bar.beats or 0) < 40 then
            bar.beat, bar.beats = os.clock(), (bar.beats or 0) + 1
            local shown = "?"
            pcall(function() local sp = bar.panSlot:GetPosition(); shown = string.format("%.0f, %.0f", sp.X, sp.Y) end)
            say(string.format("drag: far out: ours %.0f, %.0f; game's %.0f, %.0f; layer at %s; pressed %s; limit %.0f, %.0f",
                q0.X, q0.Y, p.X, p.Y, shown, tostring(pressed), limitX, limitY))
        end
        local q = mine.position
        if not pressed and (math.abs(p.X - q.X) > 8 or math.abs(p.Y - q.Y) > 8) and (bar.desyncLogs or 0) < 6 then
            bar.desyncLogs = (bar.desyncLogs or 0) + 1
            say(string.format("drag: our surface (%.0f, %.0f) and the game's (%.0f, %.0f) differ while idle", q.X, q.Y, p.X, p.Y))
        end
    end
end
local function followOwnDrag()
    if following then return end
    following = true
    local ok, err = pcall(followCore)
    following = false
    if not ok then
        followErrors = (followErrors or 0) + 1
        if followErrors <= 5 then say("drag: follow failed: " .. tostring(err)) end
    end
end
followHook = followOwnDrag

local treeDumped = false
local function dumpTree(widget)
    if treeDumped then return end
    treeDumped = true
    local function name(w)
        local n, c, v, z = "?", "?", "?", ""
        pcall(function() n = w:GetFName():ToString() end)
        pcall(function() c = w:GetClass():GetFName():ToString() end)
        pcall(function() v = tostring(w:GetVisibility()) end)
        pcall(function() local slot = w.Slot; if slot and slot:IsValid() then z = ", z " .. tostring(slot.ZOrder or slot:GetZOrder()) end end)
        return n .. " <" .. c .. "> vis " .. v .. z
    end
    local cur, level, count = widget.Map, 0, 0
    while cur and cur:IsValid() and level < 14 and count < 140 do
        say("tree: [" .. level .. "] " .. name(cur))
        local parent
        pcall(function() parent = cur:GetParent() end)
        if parent and parent:IsValid() then
            local kids = 0
            pcall(function() kids = parent:GetChildrenCount() end)
            for i = 0, kids - 1 do
                local ok, kid = pcall(function() return parent:GetChildAt(i) end)
                if ok and kid and kid:IsValid() and kid:GetAddress() ~= cur:GetAddress() then
                    count = count + 1
                    say("tree:        beside it [" .. i .. "] " .. name(kid))
                end
            end
            cur = parent
        else
            local owner
            pcall(function() owner = cur:GetOuter():GetOuter() end)      -- the user widget that owns this widget tree
            if owner and owner:IsValid() and owner:GetAddress() ~= cur:GetAddress() and pcall(function() return owner:GetVisibility() end) then
                say("tree: (inside the user widget below)")
                cur = owner
            else
                break
            end
        end
        level, count = level + 1, count + 1
    end
end

local markerSetLogged = ""
local function markerLevels(widget, why)
    local seen, order = {}, {}
    pcall(function()
        widget.MissionButtons:ForEach(function(index, element)
            local ok, level = pcall(function() return element:get().LevelName end)
            if ok and level and not ours[element:get():GetAddress()] and not seen[level] then seen[level] = true; order[#order + 1] = level end
        end)
    end)
    table.sort(order)
    local text = table.concat(order, ",")
    if text ~= markerSetLogged then
        markerSetLogged = text
        say("markers: levels that have a real marker on the realms seen so far (" .. why .. "): " .. text)
    end
end

local function freshPage(widget, realm, list)
    pcall(dumpTree, widget)
    pcall(markerLevels, widget, "page build")
    for _, one in ipairs(list) do ourSlots[one.number] = true end
    slotHooks()
    wordHooks()
    artHooks()
    loadingNameHook()
    spyHooks()
    rewardSpy()
    local library = loaded("/Script/UMG.Default__WidgetBlueprintLibrary")
    local markerClass = loaded(MARKER_FULL)
    if not markerClass then return say("page: the game's mission marker class is not loaded") end
    local parent = widget.Map
    if not (parent and parent:IsValid()) then return say("page: the map's pan canvas was not found") end
    local made = {}
    bar.drag = widget.UMG_DragSurfaceMap
    local canvas = bar.pan
    if not (canvas and canvas:IsValid()) then
        -- Nothing in the map's own tree gets a mouse press in this realm (not the game's drag surface, not one of ours
        -- inside it). So the page lives in a canvas of its own on the player UI root, above the map widget:
        --   top (fills the screen, takes no clicks) > region (the middle of the screen, clips) > [our drag surface, pan]
        -- `pan` carries the diamonds and is moved to follow the map's drag position (see followOwnDrag).
        local rootCanvas
        local inside = (readFile(folder .. "mode.txt") or ""):lower():find("inside", 1, true)
        if inside then
            -- inside the map widget itself: a layer of ours between the map (MapActualBounds) and the game's panels
            -- (legend, navigation, shadow, vignette), which are raised one step so they stay above us
            local screenBounds, mapLayer
            pcall(function() mapLayer = widget.Map:GetParent(); screenBounds = mapLayer:GetParent() end)
            if screenBounds and screenBounds:IsValid() then
                local raised = 0
                for i = 0, screenBounds:GetChildrenCount() - 1 do
                    local kid = screenBounds:GetChildAt(i)
                    if kid and kid:IsValid() and kid:GetAddress() ~= mapLayer:GetAddress() then
                        pcall(function() kid.Slot:SetZOrder(2); raised = raised + 1 end)
                    end
                end
                rootCanvas = screenBounds
                say("page: inside the map widget: " .. raised .. " of the game's panels raised above our layer")
            else
                inside = nil
            end
        end
        if not rootCanvas then pcall(function() rootCanvas = widget:GetParent() end) end
        local panelClass = StaticFindObject("/Script/UMG.CanvasPanel")
        local top, region
        if rootCanvas and rootCanvas:IsValid() then
            top = StaticConstructObject(panelClass, widget)
            local topSlot = rootCanvas:AddChildToCanvas(top)
            topSlot:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })
            topSlot:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
            topSlot:SetZOrder(inside and 1 or 100)
            pcall(function() top:SetVisibility(4) end)
            region = StaticConstructObject(panelClass, widget)
            local regionSlot = top:AddChildToCanvas(region)
            if inside then
                regionSlot:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })   -- the map's own free area
            else
                regionSlot:SetAnchors({ Minimum = { X = 0, Y = 0.13 }, Maximum = { X = 1, Y = 0.74 } })
                bar.regionSlot, bar.regionLeft = regionSlot, 0
            end
            regionSlot:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
            pcall(function() region:SetVisibility(4) end)
            pcall(function() region:SetClipping(1) end)        -- ClipToBounds: diamonds do not spill over the game's panels
            say("page: our own screen is on the player UI root, above the map")
        else
            say("page: the player UI root was not found; the page stays inside the map")
            top = StaticConstructObject(panelClass, widget)
            local slot = parent:AddChildToCanvas(top)
            slot:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })
            slot:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
            slot:SetZOrder(5)
            pcall(function() top:SetVisibility(4) end)
            region = top
        end
        pcall(function()
            local class = loaded(DRAG)
            if not class then return say("drag: the drag surface class is not loaded") end
            local surface = library:Create(widget, class, widget:GetOwningPlayer())
            local fill = region:AddChildToCanvas(surface)
            fill:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })
            fill:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
            fill:SetZOrder(0)
            surface:SetVisibility(0)
            pcall(function() surface.EnabledBounds = false; surface.hasBounds = false; surface.hasRubberMargin = false end)
            bar.ownDrag = surface
            bar.stockDrag = widget.UMG_DragSurfaceMap
            say("drag: our own drag surface fills our region")
        end)
        canvas = StaticConstructObject(panelClass, widget)
        local panSlot = region:AddChildToCanvas(canvas)
        panSlot:SetAnchors({ Minimum = { X = 0.5, Y = 0.5 }, Maximum = { X = 0.5, Y = 0.5 } })
        panSlot:SetAlignment({ X = 0, Y = 0 })
        panSlot:SetAutoSize(true)
        panSlot:SetPosition({ X = 0, Y = 0 })
        panSlot:SetZOrder(5)
        pcall(function() canvas:SetVisibility(4) end)
        bar.fresh, bar.pan, bar.panSlot = top, canvas, panSlot
    end
    local function put(item, x, y)
        local slot = canvas:AddChildToCanvas(item)
        slot:SetAnchors({ Minimum = { X = 0.5, Y = 0.5 }, Maximum = { X = 0.5, Y = 0.5 } })
        slot:SetAlignment({ X = 0.5, Y = 0.5 })
        slot:SetAutoSize(true)
        slot:SetPosition({ X = x, Y = y })
        return slot
    end
    local marksWanted = (readFile(folder .. "mode.txt") or ""):lower():find("marks", 1, true)
    for _, at in ipairs(marksWanted and { { 0, 0 }, { -900, -450 }, { 900, -450 }, { -900, 450 }, { 900, 450 }, { -450, 0 }, { 450, 0 }, { 0, -450 }, { 0, 450 } } or {}) do
        pcall(function()
            local mark = StaticConstructObject(StaticFindObject("/Script/UMG.TextBlock"), widget)
            mark:SetText(FText("+ " .. at[1] .. ", " .. at[2]))
            put(mark, at[1], at[2])
            pcall(function() mark:SetVisibility(3) end)
            made[#made + 1] = mark
        end)
    end
    local items = {}
    for i = 1, math.min(#list, MAX_GRID) do items[i] = list[i] end
    local rows = math.ceil(#items / COLUMNS)
    for i, one in ipairs(items) do
        local col, row = (i - 1) % COLUMNS, (i - 1) // COLUMNS
        local across = math.min(COLUMNS, #items - row * COLUMNS)
        local x = one.x or (col - (across - 1) / 2) * SPACING_X
        local y = one.y or (row - (rows - 1) / 2) * SPACING_Y
        bar.extent = bar.extent or { x = 0, y = 0 }
        bar.extent.x = math.max(bar.extent.x, math.abs(x))
        bar.extent.y = math.max(bar.extent.y, math.abs(y))
        local fine, trouble = pcall(function()
            local toAdd = library:Create(widget, markerClass, widget:GetOwningPlayer())
            toAdd.LevelName = one.number
            ours[toAdd:GetAddress()] = { kind = "map", map = one }
            bar.pageMarkers = bar.pageMarkers or {}
            bar.pageMarkers[#bar.pageMarkers + 1] = toAdd
            put(toAdd, x, y)
            made[#made + 1] = toAdd
            realm:NewBaseMarkerAdded(toAdd)                    -- the game's registration, edge arrow and click path
            pcall(function() toAdd:SetOwnedRealm(4) end)
            pcall(function() toAdd:SetMissionLocked(false) end)
            pcall(function() toAdd:SetMissionHidden(false) end)
            say("page: real marker for " .. one.name .. " (mission " .. one.number .. ") registered in our realm at " .. x .. ", " .. y)
        end)
        if not fine then say("page: marker " .. i .. " failed: " .. tostring(trouble)) end
    end
    pageHooks()
    pcall(function()
        local moved, why = pcall(function() widget.UMG_DragSurfaceMap:SetTargetPosition({ X = 0, Y = 0 }, 0.25) end)
        say("page: asked the drag surface to move the view to 0, 0: " .. (moved and "answered" or tostring(why)))
    end)
    say("page: " .. #made .. " widget(s) added to our realm")
    -- what the game does to our markers afterwards (it may hide ones whose mission it does not list)
    local pageMarkers = bar.pageMarkers
    pcall(function()
        ExecuteWithDelay(1500, function()
            pcall(function()
                local lines = {}
                for i, marker in ipairs(pageMarkers or {}) do
                    if marker:IsValid() then
                        local function prop(name) local ok, v = pcall(function() return marker[name] end); return ok and tostring(v) or "?" end
                        lines[#lines + 1] = i .. ": vis " .. tostring(marker:GetVisibility()) .. ", level " .. tostring(marker.LevelName) ..
                            ", hidden " .. prop("MissionHidden") .. ", locked " .. prop("MissionLocked") .. ", difficulty " .. prop("Difficulty")
                    else
                        lines[#lines + 1] = i .. ": gone"
                    end
                end
                local c = bar and bar.fresh
                pcall(function() say("drag: surface 1.5 s later: " .. dragState(bar.drag)) end)
                say("page: 1.5 s later, canvas " .. ((c and c:IsValid()) and ("vis " .. tostring(c:GetVisibility()) .. ", " .. c:GetChildrenCount() .. " children") or "gone") .. "; markers " .. table.concat(lines, "; "))
            end)
        end)
    end)
    return #made > 0 and made or nil
end

local function pageOver(cells, list, background, given)
    local widget = FindFirstOf("UMG_MissionSelectMapWidget_C")
    if not (widget and widget:IsValid()) then return say("page: the mission map's widget was not found") end
    local realms = widget.UMG_MapRealms
    if not (realms and realms:IsValid()) then return say("page: the map's realm switcher was not found") end
    if background == "real4" then return freshPage(widget, given, list) end
    local realm
    pcall(function() realm = realms:GetCurrentRealmMap() end)
    if given and given:IsValid() then realm = given end      -- our own realm, handed over as it is made
    if not (realm and realm:IsValid()) then realm = realms.realmMap end
    if not (realm and realm:IsValid()) then return say("page: the current realm's map was not found") end
    local generic
    pcall(function()
        local found = realm.UMG_MapRealmGeneric                 -- the realm's child widget that holds the art and markers
        if found and found:IsValid() then generic = found end
    end)
    if not generic then
        pcall(function()
            local found = realm:GetMapRealmGeneric()
            if found and found:IsValid() then generic = found end
        end)
    end
    generic = generic or realm
    say("page: realm is a " .. className(realm) .. ", its generic part a " .. className(generic))
    local function part(name)
        local ok, found = pcall(function() return generic[name] end)
        if ok and found and found:IsValid() then return found end
        say("page: no " .. name .. " on the " .. className(generic))
    end
    local panel, markers = part("MapBGPanel"), part("RealmMarkerCanvas")
    pcall(function()                                          -- the realm's own canvas is probably where its markers sit
        local own = realm.MarkerCanvas
        if not (own and own:IsValid()) then return end
        local a = own:GetChildrenCount()
        local b = markers and markers:GetChildrenCount() or -1
        say("page: marker canvases: the realm's own has " .. a .. " children, the generic's has " .. b)
        if a > b then markers = own end
    end)
    if not (panel and markers) then return say("page: the realm's background panel or marker canvas was not found") end
    bar.hidden = bar.hidden or {}
    local made = {}
    local fresh = background == "real4"      -- our own fourth realm: nothing of the game's to hide
    bar.pageMarkers = {}
    local library = loaded("/Script/UMG.Default__WidgetBlueprintLibrary")

    -- Our page is a canvas of its own that takes the place of the realm's marker canvas in its NamedSlot: the same place and
    -- frame, so the game's panning and positions apply unchanged. Everything else in the realm (terrain, background,
    -- lines; the game re-shows markers and streams terrain in) is hidden: at each level from the slot up to the realm,
    -- every sibling of the path is hidden. All of it is put back when the page closes.
    local host
    local fine0, trouble0 = fresh or pcall(function()
        local slotParent = markers:GetParent()
        local kind0 = className(slotParent)
        if kind0 ~= "NamedSlot" then error("the marker canvas sits in a " .. kind0) end
        local mine = StaticConstructObject(StaticFindObject("/Script/UMG.CanvasPanel"), widget)
        local realCanvas = markers
        slotParent:SetContent(mine)
        bar.hidden[#bar.hidden + 1] = { undo = function() slotParent:SetContent(realCanvas) end }
        made[#made + 1] = mine
        host = mine
        pcall(function() mine:SetVisibility(4) end)             -- SelfHitTestInvisible: only the diamonds catch clicks
        say("page: our canvas replaced the realm's marker canvas in its NamedSlot")
        local node = slotParent
        for level = 1, 14 do
            if node:GetAddress() == realm:GetAddress() or node:GetAddress() == realms:GetAddress() then break end
            local up = node:GetParent()
            if up and up:IsValid() then
                local many = up:GetChildrenCount()
                for i = 0, many - 1 do
                    local sibling = up:GetChildAt(i)
                    local other = sibling:GetAddress() ~= node:GetAddress() and className(sibling):find("^UMG_MapRealm[A-Z]") and className(sibling) ~= "UMG_MapRealmGeneric_C"
                    if other then
                        say("page:   level " .. level .. ": left " .. className(sibling) .. " alone (another realm)")
                    elseif sibling:GetAddress() ~= node:GetAddress() then
                        pcall(hide, sibling, "level " .. level .. ": " .. className(sibling) .. " " .. sibling:GetFName():ToString())
                    end
                end
                node = up
            else
                local owner                                   -- the top of a widget's own tree: its owner is the user widget
                pcall(function() owner = node:GetOuter():GetOuter() end)
                if not (owner and owner:IsValid()) then say("page:   stopped at level " .. level .. ": no owner above " .. className(node)); break end
                say("page:   level " .. level .. ": up into " .. className(owner))
                node = owner
            end
        end
    end)
    if not fine0 then say("page: could not take the marker canvas's place (" .. tostring(trouble0) .. "): hiding the real markers one by one") end
    if not fresh then pcall(function() hide(widget.EdgeMarkers, "the edge arrows") end) end

    -- background: the realm's own art unless a word chose another
    local inst = generic.MapBackGroundInst
    local class = BACKGROUNDS[background or ""] and loaded(BACKGROUNDS[background])
    if not class and inst and inst:IsValid() then class = inst:GetClass() end
    class = class or loaded(BACKGROUNDS.islands)
    local bgPanel = host or panel
    local kind = className(bgPanel)
    say("page: background goes into a " .. kind .. "; the real background is a " ..
        ((inst and inst:IsValid()) and className(inst) or "missing") .. " in a " ..
        ((inst and inst:IsValid()) and className(inst.Slot) or "?"))
    local ok, problem = pcall(function()
        if fresh then return end
        local back = library:Create(widget, class, widget:GetOwningPlayer())
        local slot
        if kind == "CanvasPanel" then
            slot = bgPanel:AddChildToCanvas(back)
            local real = inst.Slot
            local copied = (not host) and pcall(function()
                slot:SetAnchors(real:GetAnchors()); slot:SetOffsets(real:GetOffsets()); slot:SetAlignment(real:GetAlignment())
            end)
            if not copied then
                slot:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })
                slot:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
            end
            slot:SetZOrder(-10)
            say("page: background slot " .. (copied and "copied from the real one" or "filled the panel"))
        elseif kind == "Overlay" then
            slot = bgPanel:AddChildToOverlay(back)
            pcall(function() slot:SetHorizontalAlignment(inst.Slot.HorizontalAlignment) end)
            pcall(function() slot:SetVerticalAlignment(inst.Slot.VerticalAlignment) end)
        else
            error("no way yet to add to a " .. kind)
        end
        made[#made + 1] = back
        pcall(function() back:SetVisibility(3) end)             -- HitTestInvisible: the drag surface below must get the mouse
        bar.back, bar.generic = back, generic
        local offset = generic.CameraOffset
        say("page: the realm's camera offset is " .. tostring(offset.X) .. ", " .. tostring(offset.Y))
        local set, why = pcall(function() back:SetCameraOffset(offset) end)
        say("page: our background took that offset: " .. (set and "yes" or tostring(why)))
        if inst and inst:IsValid() then hide(inst, "the real background") end
    end)
    if not ok then say("page: background failed: " .. tostring(problem)) end
    hook(GENERIC .. ":RefreshBackgroundCameraOffset", function(context)
        if not (bar and bar.back) then return end
        local one = context:get()
        pcall(function() bar.back:SetCameraOffset(one.CameraOffset) end)
    end, true)

    -- The real mission markers show where this realm's frame is: anchors from one of them, and the middle of them all.
    local anchors
    local sx, sy, count = 0, 0, 0
    local counted, children = pcall(function() return markers:GetChildrenCount() end)
    say("page: the realm's marker canvas (" .. className(markers) .. ") has " .. (counted and children or "?") .. " children")
    for i = 0, (counted and children or 0) - 1 do
        pcall(function()
            local child = markers:GetChildAt(i)
            local name = className(child)
            if name == "UMG_MissionMarker_C" then
                local here = child.Slot:GetPosition()
                sx, sy, count = sx + here.X, sy + here.Y, count + 1
                anchors = anchors or child.Slot:GetAnchors()
                if count <= 3 then say("page:   real mission marker at " .. here.X .. ", " .. here.Y) end
            end
        end)
    end
    local realmValue
    bar.pageRealm = nil
    for i = 0, (counted and children or 0) - 1 do
        if realmValue ~= nil and realmValue ~= 0 then break end
        pcall(function()
            local child = markers:GetChildAt(i)
            if className(child) == "UMG_MissionMarker_C" then realmValue = child.ownedRealm end
        end)
    end
    if realmValue == nil or realmValue == 0 then
        local name = className(realm)                          -- ERealmName: 1 Mainland, 2 Islands, 3 Other Dimensions
        realmValue = name:find("Mainland") and 1 or name:find("Islands") and 2 or name:find("OtherDimensions") and 3 or nil
        say("page: realm value from the class name " .. name .. ": " .. tostring(realmValue))
    else
        say("page: realm value read from a real marker: " .. tostring(realmValue))
    end
    if fresh then realmValue = 4 end
    bar.pageRealm = realmValue
    local cx, cy = count > 0 and sx / count or 0, count > 0 and sy / count or 0
    say("page: middle of the " .. count .. " real mission markers is " .. cx .. ", " .. cy)

    if fresh then
        say("page: our own realm: its marker canvas is used as it is")
    elseif host then
        markers = host
    else
        -- no canvas of our own beside the realm maps: replace the realm's marker canvas where it sits, else hide its
        -- markers one by one (the game re-shows some of them)
        local replaced = false
        local fine, trouble = pcall(function()
            local parent = markers:GetParent()
            local kind2 = className(parent)
            local mine = StaticConstructObject(StaticFindObject("/Script/UMG.CanvasPanel"), widget)
            local old = markers.Slot
            if kind2 == "CanvasPanel" then
                local slot = parent:AddChildToCanvas(mine)
                slot:SetAnchors(old:GetAnchors()); slot:SetOffsets(old:GetOffsets()); slot:SetAlignment(old:GetAlignment())
                slot:SetZOrder(old:GetZOrder() + 1)
                hide(markers)
            elseif kind2 == "NamedSlot" then
                parent:SetContent(mine)
                local realCanvas = markers
                bar.hidden[#bar.hidden + 1] = { undo = function() parent:SetContent(realCanvas) end }
            else
                error("its parent is a " .. kind2)
            end
            made[#made + 1] = mine
            markers = mine
            replaced = true
            say("page: own marker canvas put where the realm's was (a " .. kind2 .. ")")
        end)
        if not fine then say("page: no own marker canvas (" .. tostring(trouble) .. "): hiding the real markers one by one") end
        if not replaced then
            for i = 0, (counted and children or 0) - 1 do pcall(function() hide(markers:GetChildAt(i)) end) end
        end
        pcall(function() hide(generic.RequirementRelationsCanvas, "the lines between markers") end)
    end
    local real = background == "real" or fresh
    local items = cells or {}
    if real then items = {} for i = 1, math.min(#list, MAX_GRID) do items[i] = list[i] end end
    local rows = math.ceil(#items / COLUMNS)
    local markerClass = real and loaded(MARKER_FULL)
    if real and not markerClass then say("page: the game's mission marker class is not loaded"); return nil end
    for i, one in ipairs(items) do
        local col, row = (i - 1) % COLUMNS, (i - 1) // COLUMNS
        local across = math.min(COLUMNS, #items - row * COLUMNS)
        local x = list[i] and list[i].x or (col - (across - 1) / 2) * SPACING_X
        local y = list[i] and list[i].y or (row - (rows - 1) / 2) * SPACING_Y
        local fine, trouble = pcall(function()
            local toAdd = one
            if real then
                toAdd = library:Create(widget, markerClass, widget:GetOwningPlayer())
                toAdd.LevelName = one.number
                ours[toAdd:GetAddress()] = { kind = "map", map = one }
                bar.pageMarkers = bar.pageMarkers or {}
                bar.pageMarkers[#bar.pageMarkers + 1] = toAdd
                pcall(function() toAdd.ownedRealm = realm:GetRealm() end)
            end
            local slot = markers:AddChildToCanvas(toAdd)
            pcall(function() slot:SetAnchors(anchors or { Minimum = { X = 0, Y = 0 }, Maximum = { X = 0, Y = 0 } }) end)
            slot:SetAlignment({ X = 0.5, Y = 0.5 })
            slot:SetAutoSize(true)
            slot:SetPosition({ X = cx + x, Y = cy + y })
            slot:SetZOrder(100)
            made[#made + 1] = toAdd
            if real then
                -- the game's own registration: lists, progress component, edge arrow, theme and the click -> Inspector
                generic:AddNewBaseMarker(toAdd)
                -- registering sets the marker's realm to the generic part's own (probably none), and the game's per-frame
                -- focus then switches to the realm it names: set the realm we are really in, after registering
                local here, readback = realmValue, nil
                local set, why = pcall(function() toAdd:SetOwnedRealm(here) end)
                pcall(function() readback = toAdd:GetOwnedRealm() end)
                if i == 1 then
                    say("page: marker realm set to " .. tostring(here) .. ": " .. (set and "ok" or tostring(why)) ..
                        "; reads back " .. tostring(readback))
                end
                pcall(function() toAdd:SetMissionLocked(false) end)   -- its state is the borrowed slot's: open it
                pcall(function() toAdd:SetMissionHidden(false) end)
                say("page: real marker for " .. one.name .. " (mission " .. one.number .. ") registered")
            end
        end)
        if not fine then say("page: marker " .. i .. " failed: " .. tostring(trouble)) end
    end
    if real then pageHooks() end
    -- the game's own rule (ScrollToMission): the camera position that centres a marker is minus its position
    pcall(function()
        local drag = widget.UMG_DragSurfaceMap
        local moved, why = pcall(function() drag:SetTargetPosition({ X = -cx, Y = -cy }, 0.25) end)
        say("page: asked the drag surface to move the view to " .. (-cx) .. ", " .. (-cy) .. ": " ..
            (moved and "answered" or tostring(why)))
    end)
    say("page: " .. #made .. " widget(s) added")
    return #made > 0 and made or nil
end

-- The tab that is lit is the page we are on: ours on, the game's off; put back when the page closes.
-- keep: the game's tab bar sets the tabs again when the realm changes; set ours on top again, keeping what was saved.
local function highlight(keep)
    local first = not (keep and bar.currents and #bar.currents > 0)
    if first then bar.currents = {} end
    local counted, count = pcall(function() return bar.box:GetChildrenCount() end)
    for i = 0, (counted and count or 0) - 1 do
        pcall(function()
            local child = bar.box:GetChildAt(i)
            local mine = child:GetAddress() == bar.tab:GetAddress()
            if first then bar.currents[#bar.currents + 1] = { button = child, was = child.Current } end
            child:SetIsCurrent(mine)
        end)
    end
end

local function gridOver(cells)
    local widget = FindFirstOf("UMG_MissionSelectMapWidget_C")
    if not (widget and widget:IsValid()) then return say("grid: the mission map's widget was not found") end
    local root = widget.WidgetTree and widget.WidgetTree.RootWidget
    if not (root and root:IsValid()) then return say("grid: the map's top widget was not found") end
    local kind = root:GetClass():GetFName():ToString()
    say("grid: the map's top widget is a " .. kind)
    local grid = StaticConstructObject(StaticFindObject("/Script/UMG.UniformGridPanel"), widget)
    for i, one in ipairs(cells) do
        local slot = grid:AddChildToUniformGrid(one)           -- the row and column are the slot's
        slot:SetRow((i - 1) // COLUMNS)
        slot:SetColumn((i - 1) % COLUMNS)
    end
    if kind == "CanvasPanel" then
        local slot = root:AddChildToCanvas(grid)
        pcall(function() slot:SetAnchors({ Minimum = { X = 0.5, Y = 0.5 }, Maximum = { X = 0.5, Y = 0.5 } }) end)
        pcall(function() slot:SetAlignment({ X = 0.5, Y = 0.5 }) end)
        pcall(function() slot:SetAutoSize(true) end)
        pcall(function() slot:SetPosition({ X = 0, Y = 0 }) end)
        pcall(function() slot:SetZOrder(100) end)
    elseif kind == "Overlay" then
        local slot = root:AddChildToOverlay(grid)
        pcall(function() slot:SetHorizontalAlignment(2) end)
        pcall(function() slot:SetVerticalAlignment(2) end)
    else
        return say("grid: no way yet to add to a " .. kind)
    end
    say("grid: " .. #cells .. " cell(s) added over the map")
    return grid
end

-- The game gives every marker it is told about an arrow for the screen edge (the map widget's MissionEdgeButtons): ours
-- must go with them, or an arrow stays when the page is closed.
local function cleanEdges()
    local widget = FindFirstOf("UMG_MissionSelectMapWidget_C")
    if not (widget and widget:IsValid()) then return end
    pcall(function()
        widget.MissionEdgeButtons:ForEach(function(_, element)
            pcall(function()
                local edge = element:get()
                if ours[edge.MissionMarker:GetAddress()] then edge:RemoveFromParent() end
            end)
        end)
    end)
end

function collapse()
    if not bar then return end
    if bar.page then cleanEdges() end
    for _, button in ipairs(bar.shown) do
        pcall(function() button:RemoveFromParent() end)
    end
    bar.shown = {}
    local saved = bar.hidden or {}
    for i = #saved, 1, -1 do                -- last first: a widget hidden twice must end up as it was the first time
        local one = saved[i]
        if one.undo then pcall(one.undo) else pcall(function() one.widget:SetVisibility(one.was) end) end
    end
    bar.hidden = {}
    for _, one in ipairs(bar.currents or {}) do
        pcall(function() one.button:SetIsCurrent(one.was) end)
    end
    bar.currents, bar.back, bar.generic, bar.page, bar.pageMarkers = {}, nil, nil, false, nil
    bar.clicked, bar.selecting, bar.pageRealm = nil, nil, nil
end

-- Ctrl+R keeps the screen but forgets what the script hid. The two containers the page hides whole are put back when
-- nothing of ours is open and they are found hidden.
local function sweepStale()
    if bar and bar.page then return end
    local widget = FindFirstOf("UMG_MissionSelectMapWidget_C")
    if not (widget and widget:IsValid()) then return end
    for _, name in ipairs({ "UMG_MapRealms", "EdgeMarkers" }) do
        pcall(function()
            local part = widget[name]
            if part and part:IsValid() and tonumber(part:GetVisibility()) == 2 then
                part:SetVisibility(4)
                say("put back " .. name .. ": it was left hidden by an earlier run")
            end
        end)
    end
end

-- EXPERIMENT (mode word "realm4"): a real fourth realm. ERealmName gets a new entry (value 4), the realm container's
-- own table of map widgets (MapRealmClasses) gets a class for it, and the map is told to go there. Every step is
-- logged; "realm4" alone uses the game's empty base realm, "realm4 islands|mainland|dimensions" a real realm's class.
local REALM_CLASSES = {
    base = "/Game/UI/MissionSelectMap/Realms/UMG_MapRealmBase.UMG_MapRealmBase_C",
    islands = "/Game/UI/MissionSelectMap/Realms/Maps/UMG_MapRealmIslands.UMG_MapRealmIslands_C",
    mainland = "/Game/UI/MissionSelectMap/Realms/Maps/UMG_MapRealmMainland.UMG_MapRealmMainland_C",
    dimensions = "/Game/UI/MissionSelectMap/Realms/Maps/UMG_MapRealmOtherDimensions.UMG_MapRealmOtherDimensions_C",
}
local REALM_VALUE = 4
local experiment = { enum = false, watched = false, ticks = 0 }

-- Adds mission numbers of our own (200, 201, ...) to the game's ELevelNames, once. Returns the numbers that now exist.
local NEW_FIRST = 200
local newSlotsMade = nil
local function newSlots(count)
    if newSlotsMade then return newSlotsMade end
    local made = {}
    local enum = StaticFindObject("/Script/Dungeons.ELevelNames")
    if not (enum and enum:IsValid()) then say("slots: ELevelNames was not found"); return made end
    local total, prefix = 0, "ELevelNames"
    enum:ForEachName(function(name) total = total + 1 end)
    for i = 0, count - 1 do
        local value = NEW_FIRST + i
        local back
        pcall(function() back = enum:GetNameByValue(value):ToString() end)
        if not back or back == "None" or back == "" then
            local name = prefix .. "::designer_slot_" .. (i + 1)
            -- argument order that worked on 17 December: (name, value, index, false). Index first (as before) always failed.
            local tries = {
                function() enum:InsertIntoNames(name, value, total, false) end,
            }
            for n, attempt in ipairs(tries) do
                local ok, why = pcall(attempt)
                pcall(function() back = enum:GetNameByValue(value):ToString() end)
                say("slots: add " .. name .. " = " .. value .. ", way " .. n .. ": " .. (ok and "no error" or tostring(why)) .. ", now reads " .. tostring(back))
                if back and back ~= "None" and back ~= "" then total = total + 1; break end
            end
        end
        if back and back ~= "None" and back ~= "" then made[#made + 1] = value end
    end
    if #made < count then
        say("slots: only " .. #made .. " of " .. count .. " new numbers could be added; the rest use numbers no map has a marker for")
        for _, spare in ipairs({ 8, 30, 31, 32 }) do
            if #made >= count then break end
            made[#made + 1] = spare
        end
    end
    newSlotsMade = made
    return made
end

local function mapList(text)
    local list = maps()
    if text:find("x6", 1, true) and list[1] then          -- test: pretend there are six maps
        local first = list[1]
        for i = #list + 1, 6 do
            list[i] = { name = first.name .. " " .. i, number = first.number, file = first.file, settings = {} }
        end
    end
    -- test: our maps use mission slots no realm shows a marker for ("slots 12,13,14,98,154,155")
    local wanted = text:match("slots%s*=?%s*([%d,]+)")
    if text:find("slots new", 1, true) then               -- mission numbers of our own, one per map
        local numbers = newSlots(#list)
        for i, one in ipairs(list) do one.number = numbers[i] or one.number end
    elseif wanted then
        local numbers = {}
        for n in wanted:gmatch("%d+") do numbers[#numbers + 1] = tonumber(n) end
        for i, one in ipairs(list) do one.number = numbers[i] or one.number end
    end
    return list
end

local function realmState(container, why)
    local function read(name)
        local ok, value = pcall(function() return container[name] end)
        return ok and tostring(value) or "?"
    end
    local visible = "?"
    pcall(function() visible = tostring(container:GetVisibility()) end)
    local active = "?"
    pcall(function() active = className(container.Switcher:GetActiveWidget()) end)
    say("realm4: state (" .. why .. "): currentRealm " .. read("currentRealm") .. ", desiredRealm " .. read("desiredRealm") ..
        ", blackout " .. read("blackout") .. ", visibility " .. visible .. ", active realm widget " .. active)
end

local function enterRealm4(made)
    if not (bar and made and made:IsValid()) then return false end
    if bar.populated == made:GetAddress() then return true end
    bar.populated = made:GetAddress()
    pcall(function()
        local was = made:GetVisibility()
        made:SetVisibility(4)                                 -- SelfHitTestInvisible: no longer covers the drag surface
        say("realm4: the realm widget's visibility was " .. tostring(was) .. ", set to 4 (clicks pass through it)")
    end)
    bar.holding, bar.pageRealm = true, REALM_VALUE
    local text = experiment.text or (readFile(folder .. "mode.txt") or ""):lower()
    local ok, put = pcall(pageOver, nil, mapList(text), "real4", made)
    say("realm4: put the diamonds in our realm: " .. (ok and (put and #put .. " widgets" or "nothing made") or tostring(put)))
    return ok
end

local function realmExperiment(text)
    local widget = FindFirstOf("UMG_MissionSelectMapWidget_C")
    if not (widget and widget:IsValid()) then return say("realm4: the map widget was not found") end
    local realms = widget.UMG_MapRealms
    if not (realms and realms:IsValid()) then return say("realm4: the realm container was not found") end

    -- 1. the enum
    if not experiment.enum then
        local enum = StaticFindObject("/Script/Dungeons.ERealmName")
        if not (enum and enum:IsValid()) then return say("realm4: ERealmName was not found") end
        local entries, has, prefix, last = {}, false, nil, 0
        enum:ForEachName(function(name, value)
            local text = name:ToString()
            entries[#entries + 1] = text .. "=" .. tostring(value)
            if value == REALM_VALUE then has = true end
            prefix = prefix or text:match("^(.-)::")
            last = last + 1
        end)
        say("realm4: ERealmName has " .. last .. " entries: " .. table.concat(entries, ", "))
        if not has then
            local name = (prefix and (prefix .. "::") or "") .. "CustomRealms"
            local tries = {
                function() enum:InsertIntoNames(last, name, REALM_VALUE, false) end,
                function() enum:InsertIntoNames(last, name, REALM_VALUE) end,
                function() enum:InsertIntoNames(last - 1, name, REALM_VALUE, false) end,
            }
            for n, attempt in ipairs(tries) do
                local ok, why = pcall(attempt)
                say("realm4: InsertIntoNames, way " .. n .. ": " .. (ok and "no error" or tostring(why)))
                local back
                pcall(function() back = enum:GetNameByValue(REALM_VALUE):ToString() end)
                say("realm4: value " .. REALM_VALUE .. " now reads as " .. tostring(back))
                if back and back ~= "None" and back ~= "" then has = true; break end
            end
        end
        experiment.enum = has
        if not has then return say("realm4: the enum did not take a new entry; stopping") end
    end

    -- 2. the realm container's class table
    local word = text:match("realm4%s+(%a+)")
    local path = REALM_CLASSES[word or "base"] or REALM_CLASSES.base
    local class = loaded(path)
    if not class then return say("realm4: the realm class was not found: " .. path) end
    if not bar.mapAdded then
        local map = realms.MapRealmClasses
        local count = 0
        pcall(function()
            map:ForEach(function(key, value)
                count = count + 1
                local k, v
                pcall(function() k = key:get() end)
                pcall(function() v = value:get():GetFullName() end)
                say("realm4: MapRealmClasses has " .. tostring(k) .. " -> " .. tostring(v))
            end)
        end)
        local ok, why = pcall(function() map:Add(REALM_VALUE, class) end)
        say("realm4: MapRealmClasses:Add(" .. REALM_VALUE .. ", " .. path:match("[^/]+$") .. "): " ..
            (ok and "no error" or tostring(why)))
        local found
        pcall(function() found = map:Find(REALM_VALUE) end)
        say("realm4: MapRealmClasses:Find(" .. REALM_VALUE .. ") gives " .. tostring(found))
        bar.mapAdded = ok
    end

    -- 3. what the container does when it creates and shows the realm
    if not experiment.watched then
        experiment.watched = true
        -- The container hands the realm's map widget to SetRealmMap when it shows it. This is watched BEFORE the call
        -- (the "after" side of these two never fired): the widget is made and in the container by then.
        hook("/Game/UI/MissionSelectMap/Realms/UMG_MapRealms.UMG_MapRealms_C:SetRealmMap", function(context, one)
            local made
            pcall(function() made = one:get() end)
            say("realm4: SetRealmMap: " .. (made and made:IsValid() and className(made) or tostring(made)))
            if bar and bar.fresh and bar.fresh:IsValid() then
                local want = className(made) == "UMG_MapRealmBase_C" and 4 or 1
                local fine, trouble = pcall(function() bar.fresh:SetVisibility(want) end)
                local now
                pcall(function() now = bar.fresh:GetVisibility() end)
                say("realm4: our canvas set to " .. want .. ": " .. (fine and "ok" or tostring(trouble)) .. ", reads " .. tostring(now))
                pcall(function()
                    local wid = FindFirstOf("UMG_MissionSelectMapWidget_C")
                    if wid and wid:IsValid() then markerLevels(wid, "realm change") end
                end)
            end
            if bar and made and made:IsValid() then
                local wid = FindFirstOf("UMG_MissionSelectMapWidget_C")
                if wid and wid:IsValid() then pcall(dragFree, wid, className(made) == "UMG_MapRealmBase_C") end
            end
            if made and made:IsValid() and className(made) == "UMG_MapRealmBase_C" then
                if bar then enterRealm4(made) else experiment.pending = made end   -- no tab bar record yet: add() will do it
            end
        end)
        hook("/Game/UI/MissionSelectMap/Realms/UMG_MapRealms.UMG_MapRealms_C:SetCurrentRealm", function(context)
            say("realm4: SetCurrentRealm")
        end, true)
    end
    realmState(realms, "before asking")
    experiment.text = text
    experiment.ticks = 0
    if not experiment.tickWatch then
        experiment.tickWatch = true
        hook("/Game/UI/MissionSelectMap/Realms/UMG_MapRealms.UMG_MapRealms_C:UpdateRealmSwitching", function(context)
            -- the hold on our realm: rewriting a request's value did not take, so the wish is written back each frame
            -- before the container reads it. A press on any tab clears the hold (see clicked), so tabs still work.
            pcall(followOwnDrag)
            pcall(fitRegion)
            if bar and bar.holding and bar.pageRealm then
                local container = context:get()
                local wish
                pcall(function() wish = container.desiredRealm end)
                if wish ~= bar.pageRealm then
                    pcall(function() container.desiredRealm = bar.pageRealm end)
                    bar.undone = (bar.undone or 0) + 1
                    if bar.undone <= 3 then say("realm: a request for " .. tostring(wish) .. " was undone (held on " .. bar.pageRealm .. ")") end
                end
            end
            if experiment.ticks >= 5 then return end
            experiment.ticks = experiment.ticks + 1
            realmState(context:get(), "UpdateRealmSwitching " .. experiment.ticks)
        end)
        hook("/Game/UI/MissionSelectMap/Realms/UMG_MapRealms.UMG_MapRealms_C:GetOrCreateRealmMap", function(context, realmParam)
            local asked
            pcall(function() asked = realmParam:get() end)
            say("realm4: GetOrCreateRealmMap(" .. tostring(asked) .. ")")
        end)
    end
    local ok, why = pcall(function() widget:SetDesiredRealm(REALM_VALUE) end)
    if ok then
        bar.holding, bar.pageRealm = true, REALM_VALUE
        pcall(highlight)                       -- asking for realm 4 lights no game tab: light ours
    end
    realmState(realms, "right after asking")
    say("realm4: SetDesiredRealm(" .. REALM_VALUE .. "): " .. (ok and "no error" or tostring(why)))
    local now
    pcall(function() now = widget.CurrentRealm end)
    say("realm4: the map widget's CurrentRealm reads " .. tostring(now))
    return ok
end

local function expand()
    if not (bar and bar.box:IsValid()) then return end
    sweepStale()
    local list = maps()
    local text = (readFile(folder .. "mode.txt") or ""):lower()
    if text:find("realm4", 1, true) then
        local ok, done = pcall(realmExperiment, text)
        if not ok then say("realm4 failed: " .. tostring(done)) end
        if ok and done then return end                       -- it went to the new realm; otherwise the page opens as before
    end
    local grid = text:find("grid", 1, true)
    if grid and text:find("x6", 1, true) then       -- test: pretend there are six maps
        local first = list[1]
        for i = #list + 1, 6 do
            list[i] = { name = first.name .. " " .. i, number = first.number, file = first.file, settings = {} }
        end
    end
    local cells = {}
    local real = grid and text:find("real", 1, true) and text:find("page", 1, true)
    for i = 1, real and 0 or math.min(#list, grid and MAX_GRID or MAX_SHOWN) do
        if grid then
            local ok, made = pcall(cell, list[i], true)
            if ok and made then cells[#cells + 1] = made else say("diamond failed: " .. tostring(made)) end
        else
            local button = newButton(bar.switcher, bar.box, list[i].name)
            ours[button:GetAddress()] = { kind = "map", map = list[i] }
            bar.shown[#bar.shown + 1] = button
        end
    end
    if grid and (#cells > 0 or real) and text:find("page", 1, true) then
        local choice = real and "real" or text:match("page%s+(%a+)")
        local ok, made = pcall(pageOver, (not real) and cells or nil, list, choice)
        if ok and made then
            for _, one in ipairs(made) do bar.shown[#bar.shown + 1] = one end
            cells = {}
            bar.page = true
            pcall(highlight)
            hook(SWITCHER .. ":OnRealmDesiredChanged", function()
                if bar and bar.page then pcall(highlight, true) end
            end, true)
        else
            if not ok then say("page failed: " .. tostring(made)) end
        end
    end
    if grid and #cells > 0 then
        local ok, over = pcall(gridOver, cells)
        if ok and over then
            bar.shown[#bar.shown + 1] = over
        else
            if not ok then say("grid failed: " .. tostring(over)) end
            for _, one in ipairs(cells) do         -- in the tab bar's row instead
                pcall(function() bar.box:AddChildToHorizontalBox(one) end)
                bar.shown[#bar.shown + 1] = one
            end
        end
    end
    if not grid and #list > 0 and text:find("diamond", 1, true) then
        local ok, problem = pcall(cell, list[1], false)
        if not ok then say("diamond failed: " .. tostring(problem)) end
    end
    if #list > MAX_SHOWN then say(#list .. " maps are listed; only the first " .. MAX_SHOWN .. " are shown") end
    say("showing " .. #bar.shown .. " map(s)")
end

local function clicked(context)
    if bar then
        if bar.holding and bar.tab then pcall(function() bar.tab:SetIsCurrent(false) end) end
        bar.selecting, bar.holding = nil, nil                 -- any tab press ends the hold on our own realm
    end
    local one = ours[context:get():GetAddress()]
    if not one then
        if bar and #bar.shown > 0 then collapse() end     -- one of the game's own tabs: leave our page first
        return
    end
    if one.kind == "tab" then
        if bar and #bar.shown > 0 then
            if not bar.page then collapse() end              -- a page stays: leave it by pressing one of the game's tabs
        else
            expand()
        end
    else
        collapse()
        start(one.map)
    end
end

-- The tab bar record is made again when the game rebuilds the bar; what the page saved (what it hid, what it added)
-- must survive that, or the page can never be put back.
local function newBar(fields)
    local old = bar
    bar = fields
    if old then
        for key, value in pairs(old) do
            if bar[key] == nil then bar[key] = value end
        end
    end
    bar.shown = bar.shown or {}
end

local function addTabs(switcher, why)
    local box = switcher.RealmButtonsBox
    if not box or not box:IsValid() then return end
    local count = box:GetChildrenCount()
    if count == 0 then return end                       -- not filled yet, or only the menu's pattern
    local mapNow = FindFirstOf("UMG_MissionSelectMapWidget_C")
    local mapAddress = (mapNow and mapNow:IsValid()) and mapNow:GetAddress() or nil
    if bar and bar.mapAddress and mapAddress and bar.mapAddress ~= mapAddress then
        -- a new map screen (after a mission, say): the old page's widgets are gone and their memory may be reused, so
        -- nothing about them is kept, not the hidden list, our markers, nor the addresses we knew
        say("a new map screen: the old page is forgotten")
        pcall(function() if bar.fresh and bar.fresh:IsValid() then bar.fresh:RemoveFromParent() end end)   -- our screen sits on the UI root, which stays
        bar = nil
        for key in pairs(ours) do ours[key] = nil end
    elseif bar and not (bar.box and bar.box:IsValid() and bar.box:GetAddress() == box:GetAddress()) then
        -- the same screen with its tab bar rebuilt: our page stays, only the buttons are new ones
        say("the tab bar was rebuilt; the page is kept")
        bar.tab = nil
    end
    local list = maps()
    local names = {}
    for _, one in ipairs(list) do names[one.name] = true end
    local found = nil
    for i = count - 1, 0, -1 do
        local child = box:GetChildAt(i)
        if ours[child:GetAddress()] then
            found = found or child
        else
            -- a button left by an earlier run of this script (Ctrl+R keeps the screen but forgets the script)
            local ok, text = pcall(function() return child.RealmName:GetText():ToString() end)
            if ok and text == "Custom Realms" then
                ours[child:GetAddress()] = { kind = "tab" }
                found = found or child
                say("took over a tab left by an earlier run of this script")
            elseif ok and names[text] then
                pcall(function() child:RemoveFromParent() end)
            end
        end
    end
    if found then
        if not (bar and bar.box and bar.box:IsValid() and bar.box:GetAddress() == box:GetAddress()) then
            newBar({ switcher = switcher, box = box, tab = found, mapAddress = mapAddress })
        else
            bar.switcher, bar.tab = switcher, found
        end
        hook(CLICK, clicked)
        return
    end
    if #list == 0 then return say("no maps listed (maps.txt is empty or missing): no tab") end
    local button = newButton(switcher, box, "Custom Realms")
    ours[button:GetAddress()] = { kind = "tab" }
    newBar({ switcher = switcher, box = box, tab = button, mapAddress = mapAddress })
    say("tab added (" .. why .. "), beside " .. count .. " tabs")
    hook(CLICK, clicked)
end

local function add(switcher, why)
    addTabs(switcher, why)
    -- a map screen that opens already in our realm (the game remembers the last realm): fill it now
    if bar and experiment.pending then
        local made = experiment.pending
        experiment.pending = nil
        pcall(enterRealm4, made)
    end
end

-- The menu's own functions can only be watched once the game has loaded the menu.
local function watchSwitcher()
    if not loaded(SWITCHER) then return end
    for _, name in ipairs({ "Construct", "SetMissionProgressComponent", "RefreshUnlockedRealms" }) do
        hook(SWITCHER .. ":" .. name, function(context) add(context:get(), name) end, true)
    end
end

hook("/Script/Dungeons.HintManager:OnMissionSelectOpened", function()
    disarm("the mission map was opened again")
    watchSwitcher()
end)
hook("/Game/UI/MissionSelectMap/Realms/UMG_MapRealms.UMG_MapRealms_C:Construct", function(context)
    if not (readFile(folder .. "mode.txt") or ""):lower():find("realm4", 1, true) then return end
    local container = context:get()
    local class = loaded(REALM_CLASSES.base)
    if not class then return end
    local ok, why = pcall(function() container.MapRealmClasses:Add(REALM_VALUE, class) end)
    say("realm4: class for realm " .. REALM_VALUE .. " registered when the container was made: " .. (ok and "ok" or tostring(why)))
end)

hook("/Script/Dungeons.HintManager:OnMissionSelectOpened", function()
    pcall(sweepStale)
    pcall(dumpLevels)
    pcall(spyHooks)
    pcall(rewardSpy)                    -- watch the reward steps on every map opening, so a real mission can be compared
    for _, switcher in ipairs(FindAllOf(SWITCHER_NAME) or {}) do pcall(add, switcher, "map opened") end
end, true)

hook("/Script/Dungeons.MissionSelectorComponent:ClientLevelStarting", function() disarm("a level is starting") end)

-- What the game itself passes when a mission is started from the map: kept, and used for our starts.
hook("/Script/Dungeons.MissionSelectorComponent:TryStartMissionSelection", function(_, selection)
    if armed then return end                            -- that is our own start
    local chosen = selection:get()
    local difficulty, threat = tonumber(chosen.difficulty), tonumber(chosen.threatLevel)
    say("a mission was started from the map: mission " .. tostring(chosen.levelName) .. ", difficulty " ..
        tostring(difficulty) .. ", threat " .. tostring(threat))
    if difficulty and difficulty >= 1 then last.difficulty = difficulty end
    if threat and threat >= 0 then last.threat = threat end
end)

NotifyOnNewObject("/Script/UMG.UserWidget", function(widget)
    if hooked[SWITCHER .. ":Construct#after"] then return end
    local ok, name = pcall(function() return widget:GetClass():GetFName():ToString() end)
    if ok and name == SWITCHER_NAME then
        say("the map's tab bar was made")
        watchSwitcher()
    end
end)

watchSwitcher()
say("ready")

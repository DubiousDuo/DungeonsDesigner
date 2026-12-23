-- Giga tests, on the F2 menu: ideas from the design doc that look possible from the game's functions but have not been
-- tried. One test per line, and nothing runs until you pick it.
-- Each test is written to "GigaTest results.txt" (beside the Scripts folder) before it starts, so if the game closes,
-- the last line says what was running. No loops and no hooks.
local UEHelpers = require("UEHelpers")
local util = require("util")
local spawn = require("spawn")

local gigatest = {}

local LAUNCHER = "/Game/Content_Parents/Decor/BP_ProjectileTrap_Parent.BP_ProjectileTrap_Parent_C"
local ZOMBIE = "/Game/Actors/Characters/Enemies/Zombie/BP_ZombieBtCharacter.BP_ZombieBtCharacter_C"
local FIREWORK = "/Game/Actors/Items/Arrow/Player/BP_PlayerFireworksArrow.BP_PlayerFireworksArrow_C"
local PILLAR = "/Game/Content_DLC6/Decor/Prefabs/_End/End_Pillar/BP_End_Pillar.BP_End_Pillar_C"
local ROOM = "/Game/Decor/Maps/CreeperWoods/SubLevels/cw_firstcreeper_alt"
local CREEPER_WOODS, HIGHBLOCK_HALLS = 2, 9     -- ELevelNames
local ARMOR, NO_SLOT = 16, 6        -- ESlotType, EEquipmentSlot
local RANGED = 4                    -- EEquipmentSlot
local DEFEATED = 7                  -- EEndPillarState
local LONER, HEROES = 0, 1          -- ETeamName: against everyone, and the players' side
local FROZEN = "FrozenSolidGameplayEffect"
local FIREBALL = "/Game/Content_DLC4/Actors/Characters/Enemies/Ghast/BP_GhastProjectile.BP_GhastProjectile_C"
local HUNTING_ICE = "/Game/Actors/Characters/Enemies/Illagers/Chillager/IceAttack/BP_TrackingFallingIceActor.BP_TrackingFallingIceActor_C"
local DROPPER = "/Script/Dungeons.ItemDropActor"
local LOBBY = "/Script/Dungeons.LobbyActor"

local folder = (package.searchpath("gigatest", package.path) or ""):gsub("\\", "/"):match("^(.*)/Scripts/")
local results = folder and (folder .. "/GigaTest results.txt")

-- ---- helpers ------------------------------------------------------------------
local function stop(why) error(why, 0) end

local function valid(object)
    return type(object) == "userdata" and object:IsValid()
end

local function me()
    return util.pawn() or stop("no character yet")
end

local function write(text)
    local file = results and io.open(results, "a")
    if not file then return false end
    file:write(text, "\n")
    file:close()
    return true
end

-- What was running when the game last closed, if a test never got to say how it went.
local function unfinished()
    local file = results and io.open(results, "r")
    if not file then return nil end
    local last = ""
    for line in file:lines() do
        if line:find("%S") then last = line end
    end
    file:close()
    return last:match("^START (.-) |")
end

local crashed = unfinished()

local function world()
    local found = UEHelpers.GetWorld()
    return valid(found) and found or stop("no world yet")
end

local function place()
    local ok, name = pcall(function() return world():GetFullName():match("([^./]+)$") end)
    return ok and tostring(name) or "?"
end

local function test(name, work)
    return { label = name, action = function()
        if not write("START " .. name .. " | in " .. place()) then return "not run: could not write the results file" end
        local ok, answer = pcall(work)
        answer = ok and (answer or "done") or ("failed: " .. tostring(answer))
        write(os.date("%H:%M:%S ") .. name .. ": " .. answer:gsub("\n", " / "))
        return answer
    end }
end

-- Does the work after this many seconds, on the game's own thread, and writes down the answer under this name.
local function later(seconds, name, work)
    if not ExecuteInGameThreadAfterFrames then stop("this UE4SS cannot wait") end
    local due = os.clock() + seconds
    local function step()
        if os.clock() < due then
            ExecuteInGameThreadAfterFrames(5, step)
        else
            write("START " .. name .. " | in " .. place())
            local ok, answer = pcall(work)
            answer = ok and tostring(answer or "done") or ("failed: " .. tostring(answer))
            write(os.date("%H:%M:%S ") .. name .. ": " .. answer:gsub("\n", " / "))
        end
    end
    ExecuteInGameThreadAfterFrames(5, step)
end

-- Copied out, because what the game hands over is only good for this moment.
local function spot(actor)
    local at = actor:K2_GetActorLocation()
    return { X = at.X, Y = at.Y, Z = at.Z }
end

local function apart(a, b)
    return math.sqrt((a.X - b.X) ^ 2 + (a.Y - b.Y) ^ 2)
end

-- A point this far ahead of you, and this far to the side.
local function ahead(distance, side)
    local pawn = me()
    local at, facing = spot(pawn), pawn:GetActorForwardVector()
    local fx, fy = facing.X, facing.Y
    return { X = at.X + fx * distance - fy * side, Y = at.Y + fy * distance + fx * side, Z = at.Z + 100 }
end

local function make(path, at, turn)
    local class = spawn.classFor({ path = path })
    if not class then stop("could not load " .. path:match("([^.]+)$")) end
    local actor = world():SpawnActor(class, at, turn or { Pitch = 0, Yaw = 0, Roll = 0 })
    return valid(actor) and actor or stop("the game did not make it")
end

local function attributes(character, set)
    local found = nil
    character.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local one = element:get()
        if valid(one) and one:GetClass():GetFName():ToString() == set then found = one end
    end)
    return found or stop("no " .. set .. " on it")
end

local function health(character) return attributes(character, "HealthAttributeSet") end

-- Every one of a kind in the map, without the game's own template of it.
local function present(class)
    local list = {}
    for _, one in pairs(FindAllOf(class) or {}) do
        if valid(one) and not one:GetFullName():find("Default__", 1, true) then list[#list + 1] = one end
    end
    return list
end

-- Values changed under a name, so they can be put back. "inside" is the block of settings the value sits in, if any.
local before = {}

local function fresh(name)
    for _, one in ipairs(before[name] or {}) do
        if valid(one.object) then stop("already on: put it back first") end
    end
    before[name] = {}
end

local function change(name, object, field, value, inside)
    local holder = inside and object[inside] or object
    local had = holder[field]
    table.insert(before[name], { object = object, inside = inside, field = field, value = had })
    holder[field] = value
    return string.format("%s %.2f, was %.2f", field, holder[field], had)
end

-- announce: one of the game's functions that tell everything else about a value, called after each value is back.
-- Not used for melee damage: announced with its own function, it read 0 again right after 1 was written (2026-12-22).
-- Likely the game then works the number out again from its own.
local function putBack(name, announce)
    return function()
        local count, now = 0, {}
        for _, one in ipairs(before[name] or {}) do
            if valid(one.object) then
                local holder = one.inside and one.object[one.inside] or one.object
                holder[one.field] = one.value
                if announce then one.object[announce](one.object) end
                count = count + 1
                local value = holder[one.field]
                now[#now + 1] = one.field .. " " .. (type(value) == "number" and string.format("%.2f", value) or "set")
            end
        end
        before[name] = nil
        return "put back " .. count .. (count > 0 and ". Now: " .. table.concat(now, ", ") or "")
    end
end

-- ---- look only ------------------------------------------------------------------
local function beaten()
    local progress = me().MissionProgressComponent
    local parts = {}
    for i, name in ipairs({ "Default", "Adventure", "Apocalypse" }) do
        parts[i] = name .. ": " .. (progress:IsDifficultyCompleted(i) and "beaten" or "not beaten")
    end
    return table.concat(parts, ", ")
end

-- The game keeps a count for each kind of mob, under the names the save uses: most zombies are "zombievariant0", not
-- "zombie". The first try (2026-12-22) asked for the wrong names. This says only what went up since the last press.
local KINDS = { "zombievariant0", "zombievariant1", "zombievariant2", "babyzombie", "zombie", "skeletonvariant0", "skeletonvariant1",
    "creeper", "spider", "cave_spider", "witch", "vindicatorvariant0", "pillagervariant0", "slimesmall", "enchanter" }
local counted = nil

local function kills()
    local counter = util.controller().LootUnlocker
    if not valid(counter) then stop("no counter on your controller") end
    local now = {}
    for i, name in ipairs(KINDS) do now[i] = { name, counter:GetNumMobKills(name) } end
    local state = present("DungeonsGameState")[1]
    if state then now[#now + 1] = { "all mobs on this map", state.HostileMobsKilled } end
    local last, parts = counted, {}
    counted = now
    if not last then return "noted. Kill about 5 mobs, then press this again" end
    for i, one in ipairs(now) do
        local change = one[2] - (last[i] and last[i][2] or 0)
        if change ~= 0 then parts[#parts + 1] = string.format("%s %+d", one[1], change) end
    end
    return #parts > 0 and ("since the last press: " .. table.concat(parts, ", ")) or "nothing went up since the last press"
end

-- Used on two Tower floors: the same map number on both means the floors share one map.
local function tower()
    local now, at = world(), spot(me())
    return string.format("map %s, number %X, %d parts loaded, you are at %.0f %.0f %.0f", place(), now:GetAddress(),
        now.StreamingLevels:GetArrayNum(), at.X, at.Y, at.Z)
end

-- ---- an extra gear slot: added, counted and taken away again in one go -------------
local function listed(gear)
    local list = {}
    gear.EquipmentSlots:ForEach(function(_, element) list[#list + 1] = element:get() end)
    return list
end

local function refill(gear)
    gear.EquipmentSlots:Empty()
    gear:GetSlotsOfType(ARMOR)          -- the game fills an empty list again when asked for a slot
    return gear.EquipmentSlots:GetArrayNum()
end

local function same(a, b)
    if #a ~= #b then return false end
    for i = 1, #a do
        if a[i]:GetAddress() ~= b[i]:GetAddress() then return false end
    end
    return true
end

local function extraSlot()
    local pawn = me()
    local gear = pawn.EquipmentComponent
    local before = listed(gear)
    if #before == 0 then stop("the gear list is empty, so nothing was tried") end
    local added = StaticConstructObject(StaticFindObject("/Script/Dungeons.ItemSlot"), pawn)
    if not valid(added) then stop("could not make a slot") end
    added.SlotTypeId, added.EquipmentSlotId = ARMOR, NO_SLOT
    local counted, with = pcall(refill, gear)
    pcall(function() added:K2_DestroyComponent(pawn) end)
    pcall(refill, gear)
    if not same(before, listed(gear)) then gear.EquipmentSlots = before end
    local safe = same(before, listed(gear))
    return string.format("%d slots, %s with ours, %d after taking it away%s", #before,
        counted and tostring(with) or ("error (" .. tostring(with) .. ")"), #listed(gear),
        safe and "" or "\nNOT put back as it was: close the game now, without changing your gear")
end

-- ---- the Blacksmith -----------------------------------------------------------------
local quests = {}           -- { slot, quest } taken off, to put back

local function upgrades()
    local list = {}
    for _, slot in pairs(FindAllOf("UpgraderItemSlot") or {}) do
        if valid(slot) and not slot:GetFullName():find("Default__", 1, true) then list[#list + 1] = slot end
    end
    if #list == 0 then stop("no Blacksmith slots found: be in camp, and talk to the Blacksmith once") end
    return list
end

local function smithShow()
    local lines = {}
    for i, slot in ipairs(upgrades()) do
        local quest = slot.mUpgradeQuest
        lines[i] = string.format("slot %d: %s, %s", i, slot:HasItem() and "has an item" or "empty",
            valid(quest) and string.format("quest %.0f%% done", quest:GetProgressFraction() * 100) or "no quest")
    end
    return table.concat(lines, "\n")
end

local handedIn = {}         -- { name, power } of what was in a slot when its quest was taken off
local hadBefore = {}        -- every item there was at that moment: "name power" = true

-- Calls work(name, power) for every item the game holds.
local function eachItem(work)
    for _, thing in ipairs(present("InventoryItem")) do
        work(thing.Item.ItemId.SerializedId:ToString(), string.format("%.3f", thing.Item.ItemPower))
    end
end

local function smithFinish()
    local count = 0
    handedIn, hadBefore = {}, {}
    pcall(eachItem, function(name, power) hadBefore[name .. " " .. power] = true end)
    for _, slot in ipairs(upgrades()) do
        local quest = slot.mUpgradeQuest
        if slot:HasItem() and valid(quest) then
            quests[#quests + 1] = { slot = slot, quest = quest }
            pcall(function()                -- only a note: if it can't be read, the upgrade is still finished
                local item = slot:GetItem()
                handedIn[#handedIn + 1] = { name = item.ItemId.SerializedId:ToString(), power = string.format("%.3f", item.ItemPower) }
            end)
            slot.mUpgradeQuest = nil
            count = count + 1
        end
    end
    if count == 0 then stop("no item is being upgraded: hand one in first") end
    return "took the quest off " .. count .. ". Talk to the Blacksmith: is it ready?\n" .. smithShow()
end

-- The Blacksmith raises an item's power to yours. So: is there an item of the same kind now, with a power nothing had before?
local function smithResult()
    if #handedIn == 0 then stop("no item was noted. Hand one in, then use finish the upgrade") end
    local lines = {}
    for i, one in ipairs(handedIn) do
        local fresh, seen = {}, {}
        eachItem(function(name, power)
            if name == one.name and power ~= one.power and not hadBefore[name .. " " .. power] and not seen[power] then
                seen[power] = true
                fresh[#fresh + 1] = power
            end
        end)
        lines[i] = string.format("%s: power %s when handed in, %s", one.name, one.power, #fresh > 0
            and "now " .. table.concat(fresh, " or ") or "and none with a new power now: not collected yet, or not upgraded")
    end
    return table.concat(lines, "\n")
end

local function smithBack()
    local count = 0
    for _, one in ipairs(quests) do
        if valid(one.slot) and valid(one.quest) then
            one.slot.mUpgradeQuest = one.quest
            count = count + 1
        end
    end
    quests = {}
    return "put back " .. count
end

-- ---- you: rewind, untouchable, blocking ------------------------------------------------
local memory = nil

local function remember()
    local pawn = me()
    local turn = pawn:K2_GetActorRotation()
    memory = { at = spot(pawn), turn = { Pitch = turn.Pitch, Yaw = turn.Yaw, Roll = turn.Roll }, health = health(pawn).Health }
    return string.format("remembered this place, health %.0f. Walk off, get hit, then go back", memory.health)
end

local function rewind()
    if not memory then stop("remember a place first") end
    local pawn = me()
    local moved = pawn:K2_TeleportTo(memory.at, memory.turn)
    health(pawn).Health = memory.health
    return string.format("%s, health %.0f", moved and "moved back" or "the game refused the move", health(pawn).Health)
end

local function untouchable()
    me():ServerApplyInvulnerability(10.0)
    return "10 seconds: let something hit you. Does your health drop?"
end

local function block(on)
    return function()
        local pawn = me()
        pawn:SetIsBlocking(on)
        return "blocking is " .. (pawn.bIsBlocking and "on: it stops projectiles, not melee" or "off")
    end
end

-- Blocking stops projectiles only; melee gets through (2026-12-22). This is the health setting for melee damage.
local unhurt = nil

local function meleeBlock()
    fresh("melee")
    local set = health(me())
    local said = change("melee", set, "TakeMeleeDamageMultiplier", 0)
    unhurt = set.Health
    return said .. ". Let a mob hit you, then press the result"
end

local function meleeResult()
    if not unhurt then stop("turn it on first") end
    local set = health(me())
    return string.format("health %.0f, was %.0f. The setting is %.2f now", set.Health, unhurt, set.TakeMeleeDamageMultiplier)
end

-- ---- firework arrows from any bow ---------------------------------------------------------
local arrows = {}           -- { address of the entry's list, index, the class it had }

-- Every arrow the held weapon can shoot: in what you shoot with now, and in the weapon itself.
local function eachArrow(work)
    local pawn = me()
    local holders = { pawn.AutoAimRangedAttack.RangedAttackDefinition }
    pawn.EquipmentComponent.EquipmentSlots:ForEach(function(_, element)
        local slot = element:get()
        if valid(slot) and slot.EquipmentSlotId == RANGED and valid(slot.Instance) then
            holders[2] = slot.Instance.AttackDefintion          -- the game's own spelling
        end
    end)
    for _, attack in pairs(holders) do
        for _, list in ipairs({ attack.ProjectileDefinition, attack.ChargedProjectileDefinition }) do
            local key = list:GetArrayDataAddress()
            list:ForEach(function(i, element) work(element:get(), key .. "|" .. i) end)
        end
    end
end

local function fireworks()
    local class = spawn.classFor({ path = FIREWORK })
    if not class then stop("could not load the firework arrow") end
    local names, count = {}, 0
    eachArrow(function(one, key)
        local had = one.Projectile
        if valid(had) and had:GetAddress() ~= class:GetAddress() then
            arrows[key] = had
            names[had:GetFName():ToString()] = true
            one.Projectile = class
            count = count + 1
        end
    end)
    local list = {}
    for name in pairs(names) do list[#list + 1] = name end
    return string.format("changed %d (were: %s). Shoot a normal arrow, and a charged one", count, table.concat(list, ", "))
end

local function arrowsBack()
    local count = 0
    eachArrow(function(one, key)
        if valid(arrows[key]) then
            one.Projectile = arrows[key]
            count = count + 1
        end
    end)
    arrows = {}
    return "put back " .. count .. " (changing weapon should also do it)"
end

-- ---- you: gravity, time, health, artifacts, draw speed ----------------------------------------
local function lowGravity()
    fresh("gravity")
    return change("gravity", attributes(me(), "MovementAttributeSet"), "Gravity", 0.3) .. ". Now throw yourself up again"
end

local function lowGravityAgain()
    fresh("gravity, second way")
    return change("gravity, second way", me().CharacterMovement, "GravityScale", 0.3) .. ". Now throw yourself up again"
end

local function gravityShow()
    return string.format("Gravity %.2f, GravityScale %.2f. Was the fall slow?", attributes(me(), "MovementAttributeSet").Gravity,
        me().CharacterMovement.GravityScale)
end

local function throwUp()
    me():LaunchCharacter({ X = 0, Y = 0, Z = 1200 }, false, true)
    return "up you go"
end

-- The engine keeps two clocks, the game's and the real one, so slow motion can be measured.
local clocks = nil

local function readClocks()
    local library, pawn = StaticFindObject("/Script/Engine.Default__GameplayStatics"), me()
    return { game = library:GetTimeSeconds(pawn), real = library:GetRealTimeSeconds(pawn) }
end

local function timeSpeed(speed)
    return function()
        StaticFindObject("/Script/Engine.Default__GameplayStatics"):SetGlobalTimeDilation(me(), speed)
        clocks = readClocks()
        return "asked for time at x " .. speed .. ". Move around for 5 seconds, then use Slow motion: result"
    end
end

local function timeResult()
    if not clocks then stop("turn slow motion on first") end
    local now = readClocks()
    local real, game = now.real - clocks.real, now.game - clocks.game
    return string.format("in %.1f real seconds the game moved on %.1f: x %.2f", real, game, real > 0 and game / real or 0)
end

local function healthNow()
    local you = me()
    local set, hearts = health(you), {}
    for _, heart in ipairs(present("UMG_HealthbarHeart_C")) do
        if valid(heart.PlayerCharacter) and heart.PlayerCharacter:GetFullName() == you:GetFullName() then
            hearts[#hearts + 1] = string.format("%.0f%%", heart.healthPercentage * 100)
        end
    end
    return string.format("health %.0f of %.0f, heart on screen: %s", set.Health, set.MaxHealth,
        #hearts > 0 and table.concat(hearts, " and ") or "not found")
end

-- The heart only redraws when the health number itself is different from the last time it looked. A new maximum alone
-- changes nothing on screen, so this takes 1 health along with it. Tested 2026-12-22: 1130 of 2393, and the heart at 47%.
-- Announcing the maximum (OnRep_MaxHealth) looks the same but is not: the game put its own maximum back and halved the health.
local function moreHealth()
    local set = health(me())
    if set.Health <= 2 then stop("you have almost no health left. Heal first") end
    fresh("health")
    local first = healthNow()
    change("health", set, "MaxHealth", set.MaxHealth * 2)
    change("health", set, "Health", set.Health - 1)
    set:OnRep_Health()
    later(1, "Double health: a second later", healthNow)
    return "before: " .. first .. "\nnow: " .. healthNow() .. "\nDid your heart drop to about half of what it was?"
end

local function healthBack()
    if health(me()).Health <= 0 then stop("you are at 0 health. Get up first, then press this again") end
    local said = putBack("health", "OnRep_Health")()
    later(1, "Double health, put back: a second later", healthNow)
    return said .. "\nIs your heart back to how it was?"
end

local function quickItems()
    fresh("items")
    return change("items", attributes(me(), "ItemAttributeSet"), "ItemCooldownMultiplier", 0.2) .. ". Use an artifact: is it back sooner?"
end

local function itemsReady()
    util.controller():ResetAllSlotCooldowns()
    return "asked. Are your artifacts and potion ready?"
end

local function quickDraw()
    fresh("draw")
    local pawn = me()
    local places = { { pawn.AutoAimRangedAttack, "RangedAttackDefinition" } }
    pawn.EquipmentComponent.EquipmentSlots:ForEach(function(_, element)
        local slot = element:get()
        if valid(slot) and slot.EquipmentSlotId == RANGED and valid(slot.Instance) then
            places[2] = { slot.Instance, "AttackDefintion" }    -- the game's own spelling
        end
    end)
    local said = nil
    for _, one in ipairs(places) do
        said = change("draw", one[1], "ChargeTimeSecond", one[1][one[2]].ChargeTimeSecond * 0.2, one[2])
        change("draw", one[1], "AttackRateSeconds", one[1][one[2]].AttackRateSeconds * 0.5, one[2])
    end
    return said .. ". Shoot normal and charged: faster?"
end

-- Looks straight up from your head. Two of the engine's ways of looking, as it is not known which one sees roofs here.
local function roof()
    local pawn, clear = me(), { R = 0, G = 0, B = 0, A = 0 }
    local from = spot(pawn)
    from.Z = from.Z + 100
    local to = { X = from.X, Y = from.Y, Z = from.Z + 5000 }
    local library, parts = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary"), {}
    for channel = 0, 1 do
        local found = {}
        local hit = library:LineTraceSingle(pawn, from, to, channel, false, {}, 0, found, true, clear, clear, 0.0)
        local ok, far = pcall(function() return string.format(" %.0f up", found.Distance) end)
        parts[channel + 1] = "look " .. (channel + 1) .. ": " .. (hit and ("something" .. (ok and far or "") .. " above you") or "nothing above you")
    end
    return table.concat(parts, "\n")
end

-- ---- mobs: damage taken, and orders ----------------------------------------------------------
local small, big, walker, goal = nil, nil, nil, nil

local function zombie(at)
    local mob = make(ZOMBIE, at)
    mob:SpawnDefaultController()            -- gives it its AI
    return mob
end

local function twoZombies()
    small, big = zombie(ahead(600, -200)), zombie(ahead(600, 200))
    big:SetActorScale3D({ X = 1.5, Y = 1.5, Z = 1.5 })
    return "one small, one big. Now mark the big one"
end

local function markBig()
    if not valid(big) then stop("make the two zombies first") end
    local set = health(big)
    local was = set.TakeDamageMultiplier
    set.TakeDamageMultiplier = 10
    return string.format("big one takes x %.1f damage (was %.1f). Hit both once with the same weapon, then show", set.TakeDamageMultiplier, was)
end

local function showBoth()
    local parts = {}
    for i, one in ipairs({ { "small", small }, { "big", big } }) do
        local name, mob = one[1], one[2]
        if valid(mob) then
            local set = health(mob)
            parts[i] = string.format("%s: health %.0f of %.0f, damage x %.1f", name, set.Health, set.MaxHealth, set.TakeDamageMultiplier)
        else
            parts[i] = name .. ": gone"
        end
    end
    return table.concat(parts, "\n")
end

local function brain()
    local controller = valid(walker) and walker.Controller
    return valid(controller) and controller or stop("spawn the walker first")
end

local asleep = false

local function spawnWalker()
    walker = zombie(ahead(500, 0))
    asleep = false
    return "one zombie. Let it come at you, then press Stop its thinking"
end

-- Each mob has its own switch: a stun asks its thinking to pause, and the end of the stun lets it go on. This flips only
-- that, without the stun itself. (2026-12-22: BehaviorSystemActor, tried before this, was not there in a mission.)
local function thinking(mob, on)
    mob.Behavior:OnStun({ TagName = FName("None") }, on and 0 or 1)
end

-- Pausing seems to stop its walk as well, so it has to come before sending it away.
local function sleep()
    brain()
    thinking(walker, false)
    asleep = true
    return "asked it to stop thinking. Wait 2 seconds, then press Stop its stun pose"
end

-- The game plays the stun animation on every mob it pauses. Walk orders were refused every time while
-- paused and accepted every time otherwise (2026-12-22). Probably that animation: it can hold a mob where it is.
local function unpose()
    brain()
    local playing = walker:GetCurrentMontage()
    if not valid(playing) then stop("no animation is playing on it") end
    local holds = walker:IsPlayingRootMotion()
    walker:StopAnimMontage(playing)
    return string.format("stopped %s, which %s move the mob by itself. Now press Send away", playing:GetFName():ToString(), holds and "did" or "did not")
end

local left = nil            -- where the walker stood when it was sent

local function send()
    local controller, from, you = brain(), spot(walker), spot(me())
    local far = math.max(apart(from, you), 1)
    goal = { X = from.X + (from.X - you.X) / far * 1200, Y = from.Y + (from.Y - you.Y) / far * 1200, Z = from.Z }
    left = from
    controller:K2_SetFocalPoint(goal)               -- look where it is going
    local filter = StaticFindObject("/Script/NavigationSystem.NavigationQueryFilter")       -- the plain one: no limits
    -- how near is near enough, stop when touching, find a path, fit it to the ground, may sidestep, filter, part way is fine
    local answer = controller:MoveToLocation(goal, 50.0, true, true, true, true, filter, true)
    return string.format("order %s, thinking %s. Wait 5 seconds, then use Where is it",
        ({ [0] = "refused", "already there", "accepted" })[tonumber(answer)] or tostring(answer), asleep and "stopped" or "on")
end

local function where()
    brain()
    if not goal then stop("send it away first") end
    local at = spot(walker)
    return string.format("it moved %.0f, and has %.0f of 1200 left to go. %.0f from you", apart(at, left), apart(at, goal), apart(at, spot(me())))
end

local function wake()
    local controller = brain()
    thinking(walker, true)
    asleep = false
    controller:K2_ClearFocus()
    return "told it to think again. Does it come back at you?"
end

-- ---- mobs: sides, speed, health layers ------------------------------------------------------------
local others, subject = {}, nil

-- The side is chosen before the mob gets its AI, so it thinks for that side from the start.
local function sided(at, team)
    local mob = make(ZOMBIE, at)
    mob.TeamName = team
    mob:SpawnDefaultController()
    others[#others + 1] = mob
    return mob
end

local match = nil           -- { name, mob, health at the start } for each one in the last fight

local function versus(nameOne, one, nameTwo, two)
    match = { { nameOne, one, health(one).Health }, { nameTwo, two, health(two).Health } }
end

local function fightResult()
    if not match then stop("spawn a pair first") end
    local parts = {}
    for i, one in ipairs(match) do
        local now = valid(one[2]) and health(one[2]).Health or nil
        parts[i] = string.format("%s: %s (started with %.0f)", one[1], now and string.format("health %.0f", now) or "gone", one[3])
    end
    return table.concat(parts, "\n")
end

local function ally()
    local friend = sided(ahead(400, -150), HEROES)
    local foe = zombie(ahead(900, 150))
    others[#others + 1] = foe
    friend:SetActorScale3D({ X = 1.4, Y = 1.4, Z = 1.4 })
    versus("the big one, on your side", friend, "the small one", foe)
    return string.format("the big one is on your side. Against you: %s, against the small one: %s\nHit neither. Wait 10 seconds, then use Who got hurt",
        tostring(friend:IsHostileTowards(me())), tostring(friend:IsHostileTowards(foe)))
end

local function rivals()
    local one, two = sided(ahead(600, -150), LONER), sided(ahead(600, 150), LONER)
    versus("the left one", one, "the right one", two)
    return "two zombies on nobody's side. Against each other: " .. tostring(one:IsHostileTowards(two)) ..
        "\nHit neither. Wait 10 seconds, then use Who got hurt"
end

local function spawnSubject()
    if valid(subject) then stop("there is one already: remove these mobs first") end
    subject = zombie(ahead(600, 0))
    return "one zombie"
end

local function theSubject()
    return valid(subject) and subject or stop("spawn the test zombie first")
end

local function subjectShow()
    local set, moving = health(theSubject()), attributes(theSubject(), "MovementAttributeSet")
    return string.format("health %.0f of %.0f, barrier %.0f of %.0f, resist death %.1f, speed x %.2f, frozen solid: %s", set.Health, set.MaxHealth,
        set.Barrier, set.MaxBarrier, set.ResistDeath, moving.SpeedMultiplier, subject:IsFrozenSolid() and "yes" or "no")
end

local function subjectSpeed(speed)
    return function()
        attributes(theSubject(), "MovementAttributeSet").SpeedMultiplier = speed
        return subjectShow()
    end
end

local function subjectLayer()
    local set = health(theSubject())
    set.MaxBarrier, set.Barrier = set.MaxHealth, set.MaxHealth
    return "hit it once with a weak hit, then use What did the hit take\n" .. subjectShow()
end

local function layerResult()
    if not valid(subject) then return "the zombie is gone, so the barrier did not save it (or was used up)" end
    local set = health(subject)
    local barrier, own = set.MaxBarrier - set.Barrier, set.MaxHealth - set.Health
    local said = barrier > 0 and own <= 0 and "only the barrier went down" or barrier > 0 and "both went down"
        or own > 0 and "only its health went down" or "nothing went down"
    return said .. "\n" .. subjectShow()
end

local function subjectStays()
    health(theSubject()).ResistDeath = 1
    return "keep hitting it: does it die?\n" .. subjectShow()
end

-- The first try (2026-12-22) used the slowing freeze, which takes its strength from the weapon. Without one it is only a look.
-- This is the game's own frozen solid. It wants to be told how long, so its template is given a length for a moment.
local function subjectFreeze()
    local mob = theSubject()
    local class = StaticFindObject("/Script/Dungeons." .. FROZEN)
    local template = StaticFindObject("/Script/Dungeons.Default__" .. FROZEN)
    if not valid(class) or not valid(template) then stop("could not find the freeze effect") end
    local system, length = mob.AbilitySystem, template.DurationMagnitude
    local way, seconds = length.MagnitudeCalculationType, length.ScalableFloatMagnitude.Value
    length.MagnitudeCalculationType, length.ScalableFloatMagnitude.Value = 0, 5.0        -- 0: a plain number
    local ok, why = pcall(function() system:BP_ApplyGameplayEffectToSelf(class, 1.0, system:MakeEffectContext()) end)
    length.MagnitudeCalculationType, length.ScalableFloatMagnitude.Value = way, seconds
    if not ok then stop(tostring(why)) end
    return "frozen for 5 seconds, if it works. Use Test zombie: show now, and again after 5 seconds\n" .. subjectShow()
end

local function nearby()
    local list, you = {}, spot(me())
    for _, mob in ipairs(present("MobCharacter")) do
        local far = apart(spot(mob), you)
        if far < 3000 then list[#list + 1] = { mob = mob, far = far } end
    end
    table.sort(list, function(a, b) return a.far < b.far end)
    local lines = { #list .. " mobs near you" }
    for i = 1, math.min(#list, 6) do
        local mob = list[i].mob
        local ok, text = pcall(function()
            local set, gear = health(mob), mob.EnchantmentComponent
            return string.format("health %.0f of %.0f, %d enchantments%s", set.Health, set.MaxHealth,
                valid(gear) and gear.Enchantments:GetArrayNum() or 0, mob:IsRaidCaptain() and ", raid captain" or "")
        end)
        lines[#lines + 1] = mob:GetClass():GetFName():ToString():gsub("^BP_", ""):gsub("Character_C$", "") .. ": " .. (ok and text or "cannot read it")
    end
    return table.concat(lines, "\n")
end

local function removeMobs()
    local count = 0
    others[#others + 1] = small
    others[#others + 1] = big
    others[#others + 1] = walker
    others[#others + 1] = subject
    for _, mob in pairs(others) do
        if valid(mob) then
            mob:K2_DestroyActor()
            count = count + 1
        end
    end
    small, big, walker, goal, others, subject, match, left = nil, nil, nil, nil, {}, nil, nil, nil
    asleep = false
    return "removed " .. count
end

-- ---- things that fall ---------------------------------------------------------------------------
local DOWN = { Pitch = -90, Yaw = 0, Roll = 0 }

local function above(distance, side, height)
    local at = ahead(distance, side)
    at.Z = at.Z + height
    return at
end

-- A projectile we make ourselves can never do damage: the game's own launcher sets a flag for that, which scripts cannot
-- reach (2026-12-22: ours fell, popped, and hurt nothing). The game's trap block has that launcher. Its SpawnProjectiles
-- only gets balls ready in storage (0 of 6 came out that day); FireProjectiles is the one that launches.
local iceblock, target, full, mine, aimed = nil, nil, nil, nil, nil     -- aimed: where a ball was dropped, on the zombie

local function underneath(at)
    target = zombie(at)
    others[#others + 1] = target
    full = health(target).Health
    mine = health(me()).Health
end

local DOWN = { X = 0, Y = 0, Z = -1 }

-- What the game has removed can still be asked things for a while. It then says it is at height 0.
local function gone(object) return not valid(object) or object.bActorIsBeingDestroyed end

local function launched(at, kind)
    for _, ball in ipairs(present(kind)) do
        if not gone(ball) and apart(spot(ball), at) < 150 and math.abs(spot(ball).Z - at.Z) < 300 then return ball end
    end
end

-- One shot by the game's own launcher, from this place, in this direction (1 long). Gives back the shot, if it came out.
local function shoot(path, at, way, shooter)
    -- Without exactly one storage for projectiles, the launcher would call itself forever.
    local storages = #present("ProjectileActorManager")
    if storages ~= 1 then stop("this map has " .. storages .. " projectile storages, it needs 1. Nothing was fired") end
    local class = spawn.classFor({ path = path })
    if not class then stop("could not load the projectile") end
    local trap = make(LAUNCHER, at)
    trap.ProjectileSpawn:FireProjectiles({ Projectile = class, NumberOfProjectiles = 1, DelaySecondsPerProjectile = 0.0,
        AngleSpan = 0.0, pitchMode = 0, Instigator = shooter }, way, { X = 0, Y = 0, Z = 0 })
    local ball = launched(at, path:match("([^.]+)$"))
    if ball then
        local moving = ball.ProjectileMovementComponent
        local speed = moving.Velocity
        if speed.X * way.X + speed.Y * way.Y + speed.Z * way.Z < 500 then
            moving.Velocity = { X = way.X * 2000, Y = way.Y * 2000, Z = way.Z * 2000 }
        end
    end
    trap:K2_DestroyActor()
    return ball
end

-- With ignoreFriendlyFire on, as the Ghast's ball has it, a mob asks whose side the damage is on, and refuses this ball's.
-- With it off the damage carries the mark Damage.Friends, and is always taken. You and your friends are still skipped:
-- that is asked before. The game uses the same balls again, so this gives back how to undo it.
local function hurtsMobs(ball)
    local was = ball.ignoreFriendlyFire
    ball.ignoreFriendlyFire = false
    return function() if valid(ball) then ball.ignoreFriendlyFire = was end end
end

local function fallResult()
    if not target then stop("drop the fireballs or the ice first") end
    local fires, flying = 0, 0
    for _, fire in ipairs(present("BP_GhastFire_C")) do if not gone(fire) then fires = fires + 1 end end
    for _, ball in ipairs(present("BP_GhastProjectile_C")) do
        -- used balls go back into storage, far below the map
        if not gone(ball) and not ball.bHidden and math.abs(spot(ball).Z - spot(me()).Z) < 2000 then flying = flying + 1 end
    end
    local lines = { gone(target) and "zombie: gone, so probably dead" or string.format("zombie: health %.0f, was %.0f", health(target).Health, full),
        string.format("you: health %.0f, was %.0f", health(me()).Health, mine),
        string.format("patches of fire: %d, balls still there: %d", fires, flying) }
    if aimed and not gone(target) then lines[#lines + 1] = string.format("the zombie is %.0f from where the ball was aimed", apart(spot(target), aimed)) end
    if iceblock then lines[#lines + 1] = gone(iceblock) and "ice: broke or ran out" or "ice: still there" end
    iceblock, aimed = nil, nil
    return table.concat(lines, "\n")
end

-- Whose ball it is decides who it can hurt. The game asks if the one who fired it may hurt the target, and if not, the ball
-- skips that target. It asks even with the ball's ignoreFriendlyFire off, so a zombie's ball never hurts zombies.
-- One on nobody's side should be allowed to hurt everyone.
local function fireballs(yours)
    local name = yours and "Fireballs of yours" or "Fireballs of nobody's side"
    return function()
        local loner = not yours and sided(ahead(1500, 700), LONER) or nil
        underneath(ahead(1000, 0))
        -- A second later its thinking is running and can be paused. Awake, it would walk out from under the ball.
        later(1, name .. ": fired", function()
            if gone(target) then stop("the zombie is gone already") end
            thinking(target, false)
            if loner then thinking(loner, false) end
            local shooter, you, count, said, undo = loner or me(), me(), 0, {}, {}
            aimed = spot(target)
            local drops = { { X = aimed.X, Y = aimed.Y, Z = aimed.Z + 1000 }, above(1500, 0, 900), above(1750, 0, 900) }
            if loner then drops[#drops + 1] = above(0, 0, 900) end
            for i, at in ipairs(drops) do
                local ball = shoot(FIREBALL, at, DOWN, shooter)
                if ball then
                    count = count + 1
                    undo[count] = hurtsMobs(ball)
                end
                if ball and i == 1 then
                    said = { "skips the zombie: " .. tostring(ball:ShouldIgnoreCollision(target)),
                        "skips you: " .. tostring(ball:ShouldIgnoreCollision(you)) }
                end
            end
            later(2, name .. ": what they hit", function()
                for _, back in ipairs(undo) do back() end
                return fallResult()
            end)
            return string.format("%d of %d were launched. May its shooter hurt the zombie: %s, you: %s. The ball itself: %s", count, #drops,
                tostring(shooter:CanDamageTarget(target)), tostring(shooter:CanDamageTarget(you)), table.concat(said, ", "))
        end)
        return "close this menu and stand still for 4 seconds. One ball comes down on the zombie in front of you"
            .. (loner and ", and one on YOU" or "") .. ". The result goes to the results file"
    end
end

-- Two zombies, one after another in the same place. The first gets a fireball that may hurt mobs, the second the game's own.
local function shotAt(at, name, change, after)
    local mob = zombie(at)
    others[#others + 1] = mob
    later(1, name .. ": hold it still", function()
        if not gone(mob) then thinking(mob, false) end
        later(1, name .. ": fired", function()
            if gone(mob) or health(mob).Health <= 0 or spot(mob).Z < spot(me()).Z - 300 then
                stop("the zombie died or fell, so the test stopped here. Stand where the ground in front of you is flat and dry, and start again")
            end
            local aim, before = spot(mob), health(mob).Health
            local ball = shoot(FIREBALL, { X = aim.X, Y = aim.Y, Z = aim.Z + 700 }, DOWN, me())
            if not ball then stop("it did not come out, so the test stopped here. Start again") end
            local undo = change and change(ball)
            later(2, name, function()
                if undo then undo() end
                local now = gone(mob) and "gone, so probably dead" or string.format("%.0f", health(mob).Health)
                if not gone(mob) then mob:K2_DestroyActor() end
                for _, fire in ipairs(present("BP_GhastFire_C")) do
                    if not gone(fire) and apart(spot(fire), aim) < 400 then fire:K2_DestroyActor() end     -- or it burns the next one
                end
                if after then after() end
                return string.format("zombie health %.0f, now %s", before, now)
            end)
        end)
    end)
end

local function twoFireballs()
    local at = ahead(700, 0)
    shotAt(at, "Fireball that may hurt mobs", hurtsMobs, function() shotAt(at, "The game's own fireball") end)
    return "close this menu and stay where you are for 10 seconds. Two zombies come up in front of you, one after the other, and each "
        .. "gets a fireball from above. The first should be hurt, the second not"
end

-- The Chillager's own ice: it follows a target, then drops. Its explosion does nothing if nobody owns the ice.
local function ice()
    local you = me()
    underneath(ahead(900, 0))
    iceblock = make(HUNTING_ICE, above(900, 0, 600))
    iceblock:SetOwner(you)
    iceblock.Instigator = you
    iceblock:SetTarget(target)
    return "one zombie, with the Chillager's ice after it. Wait until it has dropped, then press What did they hit"
end

local function drop(item, count)
    return function()
        local pawn = me()
        make(DROPPER, spot(pawn)):DropItems(ahead(300, 0), { SerializedId = FName(item) }, count, pawn, true)
        return "asked for " .. count .. " " .. item .. ". Is anything on the ground? Can you pick it up?"
    end
end

-- ---- the look of an area ------------------------------------------------------------------------
local looks = {}            -- { volume, the look it had }

local function ambienceShow()
    local ids, zones = {}, {}
    for _, one in ipairs(present("AmbienceVisualActor")) do ids[#ids + 1] = tostring(one.AmbienceID) end
    for _, one in ipairs(present("AmbienceVolume")) do zones[#zones + 1] = tostring(one.ambience) .. (one.EnableSetAmbience and " (on)" or " (off)") end
    return "looks in this map: " .. table.concat(ids, " ") .. "\nzones use: " .. table.concat(zones, " ")
end

local function ambienceChange()
    local have, zones = present("AmbienceVisualActor"), present("AmbienceVolume")
    if #zones == 0 then stop("this map has no ambience zones: try another mission") end
    if #looks > 0 then stop("already changed: put it back first") end
    local count = 0
    for _, zone in ipairs(zones) do
        for _, one in ipairs(have) do
            if one.AmbienceID ~= zone.ambience then
                looks[#looks + 1] = { zone = zone, had = zone.ambience, on = zone.EnableSetAmbience }
                zone.ambience = one.AmbienceID
                zone.EnableSetAmbience = true       -- off on every zone in the game's own maps, which then only change the sound
                count = count + 1
                break
            end
        end
    end
    return "changed " .. count .. " of " .. #zones .. " zones. Walk on into the next area: do the light and colours change?"
end

local function ambienceBack()
    for _, one in ipairs(looks) do
        if valid(one.zone) then one.zone.ambience, one.zone.EnableSetAmbience = one.had, one.on end
    end
    local count = #looks
    looks = {}
    return "put back " .. count
end

local suns = {}             -- { light, the colour it had }

local function sunRed()
    for _, one in ipairs(suns) do
        if valid(one.light) then stop("already red: put it back first") end
    end
    suns = {}
    for _, light in ipairs(present("DirectionalLightComponent")) do
        local had = light.LightColor
        suns[#suns + 1] = { light = light, had = { R = had.R / 255, G = had.G / 255, B = had.B / 255, A = 1 } }
        light:SetLightColor({ R = 1, G = 0.05, B = 0.05, A = 1 }, false)
    end
    if #suns == 0 then stop("no sun found in this map") end
    return "changed " .. #suns .. ". Is the light red, and does it stay red as you walk on?"
end

local function sunBack()
    local count = 0
    for _, one in ipairs(suns) do
        if valid(one.light) then
            one.light:SetLightColor(one.had, false)
            count = count + 1
        end
    end
    suns = {}
    return "put back " .. count
end

-- ---- an End Pillar ---------------------------------------------------------------------------------
local pillar = nil

local function pillarShow()
    if not valid(pillar) then stop("no pillar") end
    return string.format("pillar state %s, charge %.1f of %.1f", tostring(pillar:GetPillarState()), pillar.CurrentCharge, pillar.MaximumCharge)
end

local function pillarSpawn()
    if valid(pillar) then stop("there is one already: remove it first") end
    pillar = make(PILLAR, ahead(900, 0))
    return "made. Walk up to it, ready for a fight: it calls its own mobs. " .. pillarShow()
end

local function pillarDefeat()
    if not valid(pillar) then stop("no pillar") end
    pillar:SetPillarState(DEFEATED)
    return pillarShow()
end

local function pillarRemove()
    if not valid(pillar) then stop("no pillar") end
    pillar:K2_DestroyActor()
    pillar = nil
    return "removed"
end

-- ---- a piece of Creeper Woods, loaded into the map you are in ------------------------------------------
local room = nil

local function roomShow()
    if not valid(room) then stop("no extra room") end
    return "loaded: " .. tostring(room:IsLevelLoaded()) .. ", showing: " .. tostring(room:IsLevelVisible())
end

local function roomLoad()
    if valid(room) then stop("there is one already: remove it first") end
    local answer = {}
    room = StaticFindObject("/Script/Engine.Default__LevelStreamingDynamic"):LoadLevelInstance(me(), ROOM, ahead(800, 0),
        { Pitch = 0, Yaw = 0, Roll = 0 }, answer)
    if not valid(room) then stop("the game did not load it") end
    return "asked for it. Look around for mushrooms and a lantern, then use Extra room: show"
end

local function roomRemove()
    if not valid(room) then stop("no extra room") end
    room:SetShouldBeVisible(false)
    room:SetShouldBeLoaded(false)
    room = nil
    return "removed"
end

-- ---- another mission, from inside this one ---------------------------------------------------------------
-- The first try (2026-12-22) crashed: the mission selector keeps the request in a LobbyActor, which only the camp has,
-- and the game does not check that it is there. So this makes one first.
local function startMission(level, name) return function()
    local controller, pawn = util.controller(), me()
    local selector = controller.MissionSelector
    if not valid(selector) then stop("no mission selector on your character") end
    if not valid(selector.mLobbyActor) then
        selector.mLobbyActor = make(LOBBY, spot(pawn))
        if not valid(selector.mLobbyActor) then stop("could not give the game a stand-in for the camp's part, so nothing was started") end
    end
    local started = selector:TryStartMissionSelection(pawn, { levelName = level, difficulty = 1, threatLevel = 1,
        EndlessStruggle = { Value = 0 } })
    return "the game answered " .. tostring(started) .. ". Does " .. name .. " load?"
end end

-- ---- how fast the game runs ----------------------------------------------------------------------------------
-- The average hides a stutter, so the slowest 10 frames are written down too. The game counts the frames, so measuring
-- costs next to nothing.
local measuring = false
local function frameRate()
    if not ExecuteInGameThreadAfterFrames then stop("this UE4SS cannot count frames") end
    if measuring then stop("still measuring, wait a little") end
    local pressed, where = os.clock(), place()
    local began, last, frames, slowest = nil, nil, 0, math.huge
    local function step()
        local now = os.clock()
        if now - pressed >= 4 then                      -- time to close this menu
            if last then
                frames = frames + 10
                slowest = math.min(slowest, 10 / math.max(now - last, 0.001))
            end
            began, last = began or now, now
            if now - began >= 10 then
                measuring = false
                write(string.format("%s Frame rate in %s: %.0f on average, %.0f in the slowest 10 frames",
                    os.date("%H:%M:%S"), where, frames / (now - began), slowest))
                return
            end
        end
        ExecuteInGameThreadAfterFrames(10, step)
    end
    ExecuteInGameThreadAfterFrames(10, step)
    measuring = true
    return "close this menu within 4 seconds, then stand still for 10. The result goes to the results file"
end

-- ---- the menu ------------------------------------------------------------------------------------------------
function gigatest.page()
    local function page(title, items)
        return { label = title, page = function() return { title = title, items = items } end }
    end
    return { title = crashed and ("Giga tests (last time the game closed during: " .. crashed .. ")") or "Giga tests", items = {
        page("Frame rate", {
            test("Frame rate: measure", frameRate),
        }),
        page("1 In camp", {
            test("Difficulties beaten: show", beaten),
            test("Kill counts: press, kill 5, press again", kills),
            test("Gear slot: add, count, remove", extraSlot),
            test("Blacksmith: show", smithShow),
            test("Blacksmith: finish the upgrade", smithFinish),
            test("Blacksmith: what came back", smithResult),
            test("Blacksmith: put back", smithBack),
        }),
        page("2 You, in a mission", {
            test("Rewind: remember this place", remember),
            test("Rewind: go back", rewind),
            test("Untouchable for 10 seconds", untouchable),
            test("Blocking: on", block(true)),
            test("Blocking: off", block(false)),
            test("Firework arrows: on", fireworks),
            test("Firework arrows: put back", arrowsBack),
            test("No melee damage: on", meleeBlock),
            test("No melee damage: result", meleeResult),
            test("No melee damage: put back", putBack("melee")),
        }),
        page("3 You, part two", {
            test("Throw me up", throwUp),
            test("Low gravity: on", lowGravity),
            test("Low gravity: show", gravityShow),
            test("Low gravity: put back", putBack("gravity")),
            test("Low gravity, second way: on", lowGravityAgain),
            test("Low gravity, second way: put back", putBack("gravity, second way")),
            test("Slow motion: on", timeSpeed(0.3)),
            test("Slow motion: result", timeResult),
            test("Slow motion: off", timeSpeed(1.0)),
            test("Double health: on", moreHealth),
            test("Double health: put back", healthBack),
            test("Artifacts: all ready now", itemsReady),
            test("Artifacts: short cooldowns on", quickItems),
            test("Artifacts: put back", putBack("items")),
            test("Quick draw: on", quickDraw),
            test("Quick draw: put back", putBack("draw")),
            test("Is there a roof above me", roof),
        }),
        page("4 Mobs, in a mission", {
            test("Two zombies: spawn", twoZombies),
            test("Two zombies: mark the big one", markBig),
            test("Two zombies: show health", showBoth),
            test("Walker: spawn", spawnWalker),
            test("Walker: stop its thinking", sleep),
            test("Walker: stop its stun pose", unpose),
            test("Walker: send away", send),
            test("Walker: where is it", where),
            test("Walker: let it think again", wake),
            test("Remove these mobs", removeMobs),
        }),
        page("5 Mobs, part two", {
            test("Mobs near me: show", nearby),
            test("A zombie on your side: spawn", ally),
            test("Two rivals: spawn", rivals),
            test("Who got hurt", fightResult),
            test("Test zombie: spawn", spawnSubject),
            test("Test zombie: show", subjectShow),
            test("Test zombie: fast", subjectSpeed(2.5)),
            test("Test zombie: slow", subjectSpeed(0.3)),
            test("Test zombie: second health layer", subjectLayer),
            test("Test zombie: what did the hit take", layerResult),
            test("Test zombie: refuse to die", subjectStays),
            test("Test zombie: freeze solid", subjectFreeze),
            test("Remove these mobs", removeMobs),
        }),
        page("6 The map, in a mission", {
            test("Ambience: show", ambienceShow),
            test("Ambience: change the zones", ambienceChange),
            test("Ambience: put back", ambienceBack),
            test("Red sun: on", sunRed),
            test("Red sun: put back", sunBack),
            test("End Pillar: spawn", pillarSpawn),
            test("End Pillar: show", pillarShow),
            test("End Pillar: defeat it", pillarDefeat),
            test("End Pillar: remove", pillarRemove),
            test("Extra room: load", roomLoad),
            test("Extra room: show", roomShow),
            test("Extra room: remove", roomRemove),
        }),
        page("7 Things that fall", {
            test("Two fireballs, one zombie each", twoFireballs),
            test("Fireballs of yours", fireballs(true)),
            test("Fireballs of nobody's side, one on YOU", fireballs(false)),
            test("Ice after a zombie", ice),
            test("What did they hit", fallResult),
            test("Drop 10 emeralds", drop("Emerald", 10)),
            test("Drop Boots of Swiftness", drop("BootsOfSwiftness", 1)),
        }),
        page("8 In the Tower", {
            test("Note this floor (do it on two floors)", tower),
        }),
        page("9 Last: this leaves the mission you are in", {
            test("Start Creeper Woods from here", startMission(CREEPER_WOODS, "Creeper Woods")),
            test("Start Highblock Halls from here", startMission(HIGHBLOCK_HALLS, "Highblock Halls")),
        }),
    } }
end

return gigatest

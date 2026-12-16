-- Testing the emeralds that launch themselves into the sky.
--   Watch   : flight recorder, writes to the log, changes nothing
--   Lua fix : brings a launched emerald back to you
--   Urns    : a ring of emerald urns to break
local UEHelpers = require("UEHelpers")
local util = require("util")
local spawn = require("spawn")

local emeralds = {}

local SAMPLE_MS = 100
local HIGH = 500        -- units above its lowest point (100 = one block); 99% of normal drops stay near this
local FAR = 900         -- sideways distance; normal drops go up to about 700
local MAX_REPORTS = 40
local MAX_DROP_LINES = 300
local URNS = 20
local RING = 450
local URN = { name = "emerald urn", path = "/Game/Decor/Prefabs/_Urns/LootUrnsBlueprints/BP_LootUrn_Green.BP_LootUrn_Green_C" }

local watching, fixing = false, false
local running = 0       -- id of the active loop, 0 when off
local loops = 0
local busy = false
local hooked = false
local tracked = {}
local seen, flyers, caught, highest, dropLines = 0, 0, 0, 0, 0
local described = false
local lastSample = nil
local urns = {}

local function describe(actor)
    local groups = {
        ItemDropEffect = { "bEnableEffect", "DropConeRadius", "DropVelocityMin", "DropVelocityMax", "BumpAmplificationVelocity" },
        SimpleMovementComponent = { "bShouldBounce", "bShouldSlide", "bShouldAccelerate", "bSweepOnMove", "AccelerationMagnitude" },
        WalkPickup = { "CollisionDistance", "PullInSpeed", "PullAcceleration", "EnablePullDelay", "PullInItem" },
    }
    for component, fields in pairs(groups) do
        local parts = {}
        for _, field in ipairs(fields) do
            local ok, text = pcall(function()
                local value = actor[component][field]
                if type(value) == "userdata" then
                    return string.format("(%.0f, %.0f, %.0f)", value.X, value.Y, value.Z)
                end
                return tostring(value)
            end)
            parts[#parts + 1] = field .. "=" .. (ok and text or "?")
        end
        util.say("settings " .. component .. ": " .. table.concat(parts, " "))
    end
end

local function nameOf(param)
    local ok, name = pcall(function() return param:get():GetFullName() end)
    return ok and name or "?"
end

-- Log who threw each emerald. These only fire if the game calls them through Unreal's reflection.
local function installHooks()
    if hooked then return end
    hooked = true
    for _, path in ipairs({
        "/Script/Dungeons.ItemDropEffectComponent:Apply",
        "/Script/Dungeons.StorableItem:MulticastApplyDropEffect",
    }) do
        local ok, problem = pcall(RegisterHook, path, function(context, source)
            if not (watching or fixing) or dropLines >= MAX_DROP_LINES then return end
            local thrown = nameOf(context)
            if not thrown:find("Emerald") then return end
            dropLines = dropLines + 1
            util.say("drop " .. path:match("[^.]+$") .. " | " .. thrown .. " | from " .. nameOf(source))
        end)
        if not ok then util.say("could not hook " .. path .. ": " .. tostring(problem)) end
    end
end

-- The Lua fix: stop the emerald and put it on the player, who picks it up.
local function bringBack(actor, mover)
    local pawn = util.pawn()
    if not pawn then return false end
    local at = pawn:K2_GetActorLocation()
    if mover and mover:IsValid() then mover.Velocity = { X = 0, Y = 0, Z = 0 } end
    actor:K2_SetActorLocation({ X = at.X, Y = at.Y, Z = at.Z }, false, {}, true)
    return true
end

local function sample()
    -- a long gap between samples means the game itself froze for a moment
    local now = os.clock()
    if lastSample and now - lastSample > 0.3 then
        util.say(string.format("game stalled for %.0f ms", (now - lastSample) * 1000))
    end
    lastSample = now

    for _, actor in pairs(FindAllOf("BP_EmeraldStorable_C") or {}) do
        if actor:IsValid() then
            local key = actor:GetFullName()
            local at = actor:K2_GetActorLocation()
            local x, y, z = at.X, at.Y, at.Z
            local vx, vy, vz = 0, 0, 0
            local mover = actor.SimpleMovementComponent
            if mover and mover:IsValid() then
                local velocity = mover.Velocity
                vx, vy, vz = velocity.X, velocity.Y, velocity.Z
            end

            local e = tracked[key]
            -- moved far while standing still: the game reused this emerald for a new drop
            if e and math.abs(x - e.x) + math.abs(y - e.y) > 1500
                and math.abs(vx) + math.abs(vy) + math.abs(vz) < 500 then
                e = nil
            end
            if not e then
                e = { low = z, x0 = x, y0 = y, history = {}, follow = 0, age = 0, rise = 0, far = 0, top = 0 }
                tracked[key] = e
                seen = seen + 1
                if not described then
                    described = true
                    describe(actor)
                end
            end
            e.x, e.y = x, y
            e.low = math.min(e.low, z)
            local rise = z - e.low
            local far = math.sqrt((x - e.x0) ^ 2 + (y - e.y0) ^ 2)
            if far > 20 or rise > 20 then e.age = e.age + 1 end -- age counts from the first movement
            if e.age == 1 then
                local pawn = util.pawn()
                if pawn then e.faced = pawn:K2_GetActorRotation().Yaw end
            end
            -- measured early, before the pickup pull starts at 0.75 s
            if e.age == 4 then e.heading = math.deg(math.atan(y - e.y0, x - e.x0)) end
            e.rise = math.max(e.rise, rise)
            e.far = math.max(e.far, far)
            e.top = math.max(e.top, math.sqrt(vx * vx + vy * vy + vz * vz))
            -- one line per emerald after 1.5 s, to learn what a normal drop looks like
            if e.age == 15 then
                util.say(string.format("emerald: hop %.0f, travelled %.0f, heading %.0f, you faced %.0f, from (%.0f, %.0f, %.0f)", e.rise, e.far, e.heading or 999, e.faced or 999, e.x0, e.y0, e.low))
            end
            local launched = rise > HIGH or far > FAR

            local line = string.format("pos (%.0f, %.0f, %.0f) speed (%.0f, %.0f, %.0f)", x, y, z, vx, vy, vz)
            e.history[#e.history + 1] = line
            if #e.history > 10 then table.remove(e.history, 1) end

            if e.flew then
                if e.follow > 0 then
                    e.follow = e.follow - 1
                    util.say("  then " .. line)
                end
            elseif launched then
                e.flew = true
                flyers = flyers + 1
                if flyers <= MAX_REPORTS then
                    e.follow = 8
                    util.say(string.format("FLYER %d: %s rose %.0f, travelled %.0f, lua fix %s", flyers, key, rise, far, fixing and "on" or "off"))
                    for _, past in ipairs(e.history) do util.say("  " .. past) end
                    describe(actor)
                end
            else
                highest = math.max(highest, rise)
            end

            if launched and fixing and not e.caught and bringBack(actor, mover) then
                caught = caught + 1
                util.say("lua fix caught " .. key)
                e.caught = true -- once per drop
            end
        end
    end
end

local function summary()
    return string.format("seen %d emeralds, %d flew, %d caught, highest normal hop %.0f", seen, flyers, caught, highest)
end

-- Run the loop while either switch is on.
local function update()
    if not watching and not fixing then
        running = 0
        return
    end
    if running ~= 0 then return end
    tracked, described, busy, lastSample = {}, false, false, nil
    installHooks()
    seen, flyers, caught, highest, dropLines = 0, 0, 0, 0, 0
    loops = loops + 1
    local id = loops
    running = id
    LoopAsync(SAMPLE_MS, function()
        if running ~= id then return true end -- true ends the loop
        if not busy then
            busy = true
            util.onGame(function()
                local ok, problem = pcall(sample)
                busy = false
                if not ok then
                    watching, fixing, running = false, false, 0
                    util.say("emerald loop stopped on an error: " .. tostring(problem))
                end
            end)
        end
        return false
    end)
end

local function toggleWatch()
    watching = not watching
    if watching then
        installHooks()
        described = false
    end
    update()
    return watching and "watch ON" or ("watch off: " .. summary())
end

local function toggleFix()
    fixing = not fixing
    update()
    return fixing and "lua fix ON" or "lua fix off"
end

local function ring()
    local pawn = util.pawn()
    if not pawn then return "no character yet" end
    local class = spawn.classFor(URN)
    if not class then return "could not load the urn" end

    local at = pawn:K2_GetActorLocation()
    local ok, half = pcall(function() return pawn.CapsuleComponent:GetScaledCapsuleHalfHeight() end)
    local x, y, floor = at.X, at.Y, at.Z - (ok and half or 90)
    local world = UEHelpers.GetWorld()

    local made = 0
    for i = 1, URNS do
        local angle = 2 * math.pi * i / URNS
        local position = { X = x + math.cos(angle) * RING, Y = y + math.sin(angle) * RING, Z = floor }
        local urn = world:SpawnActor(class, position, { Pitch = 0, Yaw = 0, Roll = 0 })
        if urn and urn:IsValid() then
            urns[#urns + 1] = urn
            made = made + 1
        end
    end
    return string.format("placed %d of %d urns", made, URNS)
end

local function removeUrns()
    local removed = 0
    for _, urn in ipairs(urns) do
        if urn:IsValid() then
            urn:K2_DestroyActor()
            removed = removed + 1
        end
    end
    urns = {}
    return "removed " .. removed .. " urns"
end

util.say("emerald recorder 4 loaded: records whenever watch or lua fix is on")

function emeralds.page()
    return { title = "Emeralds", items = {
        { label = "Ring of 20 emerald urns", action = ring },
        { label = "Watch on / off", action = toggleWatch },
        { label = "Lua fix on / off", action = toggleFix },
        { label = "Count so far", action = summary },
        { label = "Remove urns", action = removeUrns },
    } }
end

return emeralds

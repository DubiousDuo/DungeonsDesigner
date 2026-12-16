-- Spawn enemies in front of your character.
local UEHelpers = require("UEHelpers")
local util = require("util")
local mobs = require("mobs")

local spawn = {}
local amount = 1
local spawned = {}

local function classFor(mob)
    local class = StaticFindObject(mob.path)
    if class and class:IsValid() then return class end
    LoadAsset(mob.path:sub(1, -3)) -- the path without "_C" names the asset
    class = StaticFindObject(mob.path)
    if class and class:IsValid() then return class end
end

spawn.classFor = classFor -- also used by other pages

local function place(mob)
    local pawn = util.pawn()
    if not pawn then return "no character yet" end
    local class = classFor(mob)
    if not class then return "could not load " .. mob.name end

    local at = pawn:K2_GetActorLocation()
    local x, y, z = at.X, at.Y, at.Z
    local facing = pawn:GetActorForwardVector()
    local fx, fy = facing.X, facing.Y
    local world = UEHelpers.GetWorld()

    local made = 0
    for i = 1, amount do
        local side = (i - (amount + 1) / 2) * 150
        local position = { X = x + fx * 600 - fy * side, Y = y + fy * 600 + fx * side, Z = z + 100 }
        local actor = world:SpawnActor(class, position, { Pitch = 0, Yaw = 0, Roll = 0 })
        if actor and actor:IsValid() then
            actor:SpawnDefaultController() -- gives it its AI
            spawned[#spawned + 1] = actor
            made = made + 1
        end
    end
    return string.format("spawned %d of %d %s", made, amount, mob.name)
end

local function mobPage(title, bosses)
    return function()
        local items = {}
        for _, mob in ipairs(mobs) do
            if mob.boss == bosses then
                items[#items + 1] = { label = mob.name, action = function() return place(mob) end }
            end
        end
        return { title = title, items = items }
    end
end

local function amountPage()
    local items = {}
    for _, n in ipairs({ 1, 3, 5, 10, 25 }) do
        items[#items + 1] = { label = tostring(n), action = function()
            amount = n
            return "spawn amount is now " .. n
        end }
    end
    return { title = "How many per spawn", items = items }
end

local function removeAll()
    local removed = 0
    for _, actor in ipairs(spawned) do
        if actor:IsValid() then
            actor:K2_DestroyActor()
            removed = removed + 1
        end
    end
    spawned = {}
    return "removed " .. removed .. " spawned mobs"
end

function spawn.page()
    return { title = "Spawn", items = {
        { label = "Enemies", page = mobPage("Enemies", false) },
        { label = "Bosses", page = mobPage("Bosses", true) },
        { label = "Amount", page = amountPage },
        { label = "Remove my spawns", action = removeAll },
    } }
end

return spawn

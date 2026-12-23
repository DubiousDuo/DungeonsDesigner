-- AmbushWatch: a test mod. In the "Ambush test" map it writes down where every mob, burst and reward chest appears,
-- and where the player stands, to results.txt beside this mod's Scripts folder. It changes nothing in the game.
-- It looks a few times a second on the game's own thread, and stops when the map ends. No key binds, no loops.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")
local MAP, LONGEST, EVERY = "my_ambush_test", 480, 8        -- the map, seconds at most, frames between looks

-- the floors: name, x, z, how wide, how deep (blocks)
local FLOORS = { { "RED", 6, 6, 7, 7 }, { "GREEN", 24, 6, 7, 7 }, { "BLUE", 24, 35, 7, 7 }, { "YELLOW", 6, 35, 7, 7 },
                 { "WHITE", 34, 21, 9, 7 } }
-- One kind is looked for each time, mobs every other time: they matter most.
local THINGS = { "BP_Ice_ArenaBattle_C", "BP_WoodenChest_Reward_C" }
local START = { 24.5, 24.5 }                                -- the middle of the Player start region

local ours, run = false, 0
local shiftX, shiftZ = 0, 0                                 -- the game puts the map some blocks over; known once the player stands

local function write(text)
    local file = io.open(folder .. "results.txt", "a")
    if not file then return end
    file:write(text, "\n")
    file:close()
end

local function valid(object) return object ~= nil and object:IsValid() end

local function blocks(actor)
    local at = actor:K2_GetActorLocation()
    return at.X / 100 - shiftX, at.Y / 100 - shiftZ, at.Z / 100
end

-- "x, z (height) on RED", or how far the nearest floor is
local function where(x, z, up)
    local name, best = "?", math.huge
    for _, floor in ipairs(FLOORS) do
        local dx = math.max(floor[2] - x, 0, x - floor[2] - floor[4])
        local dz = math.max(floor[3] - z, 0, z - floor[3] - floor[5])
        local far = math.sqrt(dx * dx + dz * dz)
        if far < best then name, best = floor[1], far end
    end
    return string.format("%.1f, %.1f (height %.1f) %s", x, z, up,
        best == 0 and ("on " .. name) or string.format("%.0f blocks from %s", best, name))
end

local function player()
    local found = FindFirstOf("PlayerCharacter")
    if not valid(found) then return "not found" end
    local ok, text = pcall(function() return where(blocks(found)) end)
    return ok and text or "not readable"
end

local function watch(mine)
    local began, look, known, following, floor = os.clock(), 0, {}, {}, nil
    local function since() return string.format("%6.1f s  ", os.clock() - began) end

    local function find(class)
        for _, one in pairs(FindAllOf(class) or {}) do
            if valid(one) then
                local name = one:GetFullName()
                if not known[name] and not name:find("Default__", 1, true) then
                    known[name] = true
                    local short = name:match("^(%S+)") or class
                    write(since() .. "NEW " .. short .. " at " .. where(blocks(one)) .. "   | player at " .. player())
                    if class == "MobCharacter" then
                        following[#following + 1] = { mob = one, name = short, due = { os.clock() + 1, os.clock() + 4 } }
                    end
                end
            end
        end
    end

    -- the same mob again after 1 and 4 seconds, to see whether it was moved
    local function follow()
        for index = #following, 1, -1 do
            local one = following[index]
            if #one.due == 0 or not valid(one.mob) then
                table.remove(following, index)
            elseif os.clock() >= one.due[1] then
                table.remove(one.due, 1)
                write(since() .. "    later: " .. one.name .. " is at " .. where(blocks(one.mob)))
            end
        end
    end

    local function step()
        if mine ~= run then return end                          -- the map ended, or another one began
        if os.clock() - began > LONGEST then return write("stopped after " .. LONGEST .. " seconds") end
        look = look + 1
        local ok, problem = pcall(function()
            find(look % 2 == 1 and "MobCharacter" or THINGS[(look // 2 - 1) % #THINGS + 1])
            follow()
            local now = player():match("on (%u+)$")
            if now ~= floor then
                floor = now
                if now then write(since() .. "PLAYER steps on " .. now) end
            end
        end)
        if not ok then write(since() .. "problem: " .. tostring(problem)) end
        ExecuteInGameThreadAfterFrames(EVERY, step)
    end
    shiftX, shiftZ = 0, 0
    local here = FindFirstOf("PlayerCharacter")
    if valid(here) then
        local x, z = blocks(here)
        shiftX, shiftZ = x - START[1], z - START[2]
    end
    write(string.format("\n==== %s  the map is ready, %.1f, %.1f blocks over, player at %s ====",
        os.date("%Y-%m-%d %H:%M:%S"), shiftX, shiftZ, player()))
    ExecuteInGameThreadAfterFrames(EVERY, step)
end

local function hook(name, work)
    local ok, problem = pcall(RegisterHook, name, function(_, ...)
        local fine, trouble = pcall(work, ...)
        if not fine then write("problem in " .. name .. ": " .. tostring(trouble)) end
    end)
    print("[AmbushWatch] " .. (ok and "watching " or "could not watch ") .. name .. (ok and "" or ": " .. tostring(problem)) .. "\n")
end

hook("/Script/Dungeons.MissionSelectorComponent:ClientLevelStarting", function(settings)
    run = run + 1
    ours = settings:get().levelFilename:ToString():find(MAP, 1, true) ~= nil
end)
hook("/Script/Dungeons.GameBP:OnLevelStarted", function()
    if not ours then return end
    ours = false
    run = run + 1
    watch(run)
end)
hook("/Script/Dungeons.MissionProgressHandler:MulticastMissionFinished", function()
    run = run + 1
end)

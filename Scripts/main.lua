-- DevKit: an in-game developer menu. F2 opens it.
-- To add a feature: make a file with a page() function and list it in the root page below.
local util = require("util")
local menu = require("menu")
local spawn = require("spawn")
local weapons = require("weapons")
local emeralds = require("emeralds")
local tests = require("tests")
local stamina = require("stamina")
local controls = require("controls")
local gild = require("gild")
require("jump")                        -- Space jumps
require("ultimate")                    -- enchantments that cost extra are shown as Ultimate
require("numerals")                    -- IV and V on enchantments above the game's top level

menu.setRoot({ title = "DevKit", items = {
    { label = "Spawn", page = spawn.page },
    { label = "Melee weapon", page = weapons.page },
    { label = "Emeralds", page = emeralds.page },
    { label = "Tests", page = tests.page },
    { label = "Gilding and levels", page = gild.page },
    { label = "Stamina: on / off", action = stamina.toggle },
    { label = "WASD: on / off", action = controls.toggleMove },
    { label = "Click-to-move: block / allow", action = controls.toggleStand },
} })

local function key(name, work)
    RegisterKeyBind(Key[name], function() util.onGame(work) end)
end

-- arrows in play, WASD while paused (see menu.lua)
-- A key press runs on a thread of its own, and W A S D are pressed all the time: nothing is sent to the game unless
-- the menu is open.
local function steer(arrow, letter, work)
    local function press(name, letters)
        RegisterKeyBind(Key[name], function()
            if menu.isOpen() then
                util.onGame(function() if menu.takes(letters) then work() end end)
            end
        end)
    end
    press(arrow, false)
    press(letter, true)
end

key("F2", menu.toggle)
steer("UP_ARROW", "W", function() menu.move(-1) end)
steer("DOWN_ARROW", "S", function() menu.move(1) end)
steer("RIGHT_ARROW", "D", menu.select)
steer("LEFT_ARROW", "A", menu.back)
key("RETURN", menu.select)
key("END", menu.again)

util.onGame(menu.removeOldOverlays)
util.say("ready: F2 opens the menu")

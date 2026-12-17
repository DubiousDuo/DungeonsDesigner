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

key("F2", menu.toggle)
key("UP_ARROW", function() menu.move(-1) end)
key("DOWN_ARROW", function() menu.move(1) end)
key("RIGHT_ARROW", menu.select)
key("RETURN", menu.select)
key("LEFT_ARROW", menu.back)
key("END", menu.again)

util.onGame(menu.removeOldOverlays)
util.say("ready: F2 opens the menu")

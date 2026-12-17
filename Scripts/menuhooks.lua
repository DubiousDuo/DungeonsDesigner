-- Hooks functions of the game's menus. One can only be hooked after the game has loaded its menu, so this keeps
-- looking until every one asked for is in place, then stops. One loop for the whole mod.
local util = require("util")

local menuhooks = {}
local waiting, looking = {}, false

local function hook(one)
    local told = false
    local ok, why = pcall(RegisterHook, one.path, function(context)
        local fine, trouble = pcall(one.work, context:get())      -- the very widget running the function
        if not fine and not told then
            told = true
            util.say(one.who .. ": error after " .. one.name .. ": " .. tostring(trouble))
        end
    end)
    util.say(one.who .. ": " .. (ok and "hooked " .. one.name or "could not hook " .. one.name .. ": " .. tostring(why)))
end

local function attempt()
    for i = #waiting, 1, -1 do
        local class = StaticFindObject(waiting[i].path:match("^(.-):"))
        if class and class:IsValid() then hook(table.remove(waiting, i)) end
    end
end

-- Run work(widget) after the menu function at path ("/Game/.../UMG_X.UMG_X_C:Function").
function menuhooks.add(who, path, work)
    waiting[#waiting + 1] = { who = who, path = path, work = work, name = path:match("([^./]+)$") }
    if looking then return end
    looking = true
    local done = false
    LoopAsync(2000, function()
        if done then return true end            -- true ends the loop
        util.onGame(function()
            if not done and util.pawn() then
                attempt()
                done = #waiting == 0
            end
        end)
        return false
    end)
end

return menuhooks

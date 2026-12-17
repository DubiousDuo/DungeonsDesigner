-- DesignerMaps: installed by Dungeons Designer. swap.txt (beside enabled.txt) holds "from=to" as the game's
-- mission numbers: picking mission "from" on the map starts "to", the spare mission your own level is packed under.
-- One hook, no key binds, no loops.

local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function say(text) print("[DesignerMaps] " .. text .. "\n") end

local function swap()
    local file = io.open(folder .. "swap.txt", "r")
    if not file then return nil end
    local text = file:read("*a")
    file:close()
    local from, to = text:match("^%s*(%d+)%s*=%s*(%d+)")
    return tonumber(from), tonumber(to)
end

local ok, problem = pcall(RegisterHook, "/Script/Dungeons.MissionSelectorComponent:TryStartMissionSelection",
    function(_, _, selection)
        local fine, trouble = pcall(function()
            local from, to = swap()
            local picked = selection:get()
            if from and picked.levelName == from then
                picked.levelName = to
                say("starting your map (mission " .. to .. " in place of " .. from .. ")")
            end
        end)
        if not fine then say("failed: " .. tostring(trouble)) end
    end)
say(ok and "ready" or "could not hook: " .. tostring(problem))

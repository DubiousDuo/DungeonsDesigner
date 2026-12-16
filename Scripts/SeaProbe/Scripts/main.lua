-- F7 in a mission: writes the player's height and every water, ocean or level-builder object to UE4SS.log.
local function say(text) print("[SeaProbe] " .. text .. "\n") end

local function try(work)
    local ok, result = pcall(work)
    if ok then return result end
    return nil
end

local function at(v) return v and string.format("x=%.0f y=%.0f z=%.0f", v.X, v.Y, v.Z) or "?" end

local function wet(name)
    name = name:lower()
    return name:find("water") or name:find("ocean") or name:find("lovika")
end

local function measure()
    say("---- measure ----")
    local player = try(function() return FindFirstOf("PlayerCharacter") end)
    say("player " .. at(try(function() return player:K2_GetActorLocation() end)))

    for _, actor in ipairs(try(function() return FindAllOf("Actor") end) or {}) do
        local name = try(function() return actor:GetFullName() end)
        if name and wet(name) then
            local middle, half = {}, {}
            try(function() actor:GetActorBounds(false, middle, half) end)
            say("actor " .. name .. " | at " .. at(try(function() return actor:K2_GetActorLocation() end))
                .. " | box middle " .. at(try(function() return middle.X and middle end))
                .. " half " .. at(try(function() return half.X and half end)))
        end
    end

    for _, kind in ipairs({ "StaticMeshComponent", "ProceduralMeshComponent" }) do
        local count = {}
        for _, part in ipairs(try(function() return FindAllOf(kind) end) or {}) do
            local material = try(function() return part:GetMaterial(0):GetFullName() end) or ""
            local name = try(function() return part:GetFullName() end) or ""
            if wet(material) or wet(name) then
                count[material] = (count[material] or 0) + 1
                if count[material] <= 12 then
                    say(kind .. " " .. name .. " | " .. material
                        .. " | at " .. at(try(function() return part:K2_GetComponentLocation() end))
                        .. " | scale " .. at(try(function() return part:K2_GetComponentScale() end)))
                end
            end
        end
        for material, n in pairs(count) do say(kind .. " count " .. n .. " of " .. material) end
    end
    say("---- done ----")
end

RegisterKeyBind(Key.F7, function() ExecuteInGameThread(measure) end)
say("ready: press F7 in a mission")

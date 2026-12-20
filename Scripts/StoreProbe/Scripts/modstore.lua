-- modstore: keeps a mod's text with a character.
--   1. in the character's name (proven to survive game saves and restarts, see Save test notes)
--   2. in a file of our own, Store\<character>.dat, as a backup
-- Both hold the same record: DDS1|revision|checksum|length|text. Reading takes the copy that checks out and is newest.
-- The name is only written when it is empty or already ours, so a name someone typed is never overwritten;
-- then the file alone keeps the text and write() says so.
-- Call it on the game thread, with a controller that has a character.
--
--   local store = require("modstore")
--   local text, info = store.read(controller)         -- text or nil; info.source = "name" | "file"
--   local ok, info = store.write(controller, text)    -- ok when at least one copy was kept
--   store.folder = "C:/somewhere/Store/"              -- optional: where the files go (default: Store next to Scripts)
--   store.skipName = true                             -- test only: act as if the name could not be used
--
-- UNTESTED in game when written. Open question: whether the cloud id used as the file name differs for every
-- character (StoreProbe logs it so it can be compared across two characters).

local store = {}

local PREFIX = "DDS1|"

local here = debug.getinfo(1, "S").source:sub(2):gsub("\\", "/")
store.folder = (here:gsub("[^/]*/[^/]*$", "")) .. "Store/"        -- one level above Scripts/modstore.lua

local function note(text) print("[modstore] " .. text .. "\n") end

local function plain(value)
    if type(value) == "string" then return value end
    if value == nil then return "" end
    return value:ToString()
end

-- Fletcher-style sum of the bytes: catches a cut-off or changed text
local function sum(text)
    local a, b = 1, 0
    for i = 1, #text, 4096 do
        for byte in text:sub(i, i + 4095):gmatch(".") do
            a = (a + byte:byte()) % 65521
            b = (b + a) % 65521
        end
    end
    return b * 65536 + a
end

local function pack(rev, text)
    return string.format("%s%d|%d|%d|%s", PREFIX, rev, sum(text), #text, text)
end

-- record -> rev, text; or nil when it is not ours or does not check out
local function unpack(record)
    if type(record) ~= "string" or record:sub(1, #PREFIX) ~= PREFIX then return nil end
    local rev, check, len, at = record:match("^DDS1|(%d+)|(%d+)|(%d+)|()")
    if not rev then return nil end
    local text = record:sub(at, at + tonumber(len) - 1)
    if #text ~= tonumber(len) or sum(text) ~= tonumber(check) then return nil end
    return tonumber(rev), text
end

local function keeper(controller)
    if not controller or not controller:IsValid() then return nil end
    local part = controller.mCharacterSerializeComponent
    if not part or not part:IsValid() then return nil end
    return part
end

-- The name of this character's file: its cloud id, if the game gives one. Several of the struct's fields are
-- joined, because we do not know which of them is set.
function store.key(controller)
    local part = keeper(controller)
    if not part then return nil end
    local ok, id = pcall(function() return part:GetCloudPlayerId() end)
    if not ok or id == nil then return nil end
    local pieces = {}
    for _, field in ipairs({ "A", "B", "C", "D" }) do
        local got, value = pcall(function() return id[field] end)
        if got and value ~= nil then pieces[#pieces + 1] = string.format("%x", tonumber(value) or 0) end
    end
    if #pieces == 0 then return nil end
    return table.concat(pieces, "-")
end

local function filename(key)
    return store.folder .. "char_" .. key .. ".dat"
end

local function readFile(key)
    if not key then return nil end
    local file = io.open(filename(key), "rb")
    if not file then return nil end
    local record = file:read("*a")
    file:close()
    return record
end

local function writeFile(key, record)
    if not key then return false, "no character id" end
    local file, why = io.open(filename(key), "wb")
    if not file then return false, "cannot open " .. filename(key) .. " (is the Store folder there?) " .. tostring(why) end
    file:write(record)
    file:close()
    return true
end

-- Reads both copies. Returns text (or nil) and info {source, rev, nameOk, fileOk, key}.
function store.read(controller)
    local info = { key = store.key(controller) }
    local part = keeper(controller)
    local nrev, ntext, frev, ftext
    if part then
        local got, name = pcall(function() return plain(part:ReadName()) end)
        if got then nrev, ntext = unpack(name) end
    end
    frev, ftext = unpack(readFile(info.key))
    info.nameOk, info.fileOk = nrev ~= nil, frev ~= nil
    if nrev and (not frev or nrev >= frev) then
        info.source, info.rev = "name", nrev
        return ntext, info
    elseif frev then
        info.source, info.rev = "file", frev
        return ftext, info
    end
    return nil, info
end

-- Writes both copies with the next revision number. save = false leaves the game's own save for later.
function store.write(controller, text, save)
    local part = keeper(controller)
    if not part then return false, { why = "no character" } end
    local _, old = store.read(controller)
    local rev = (old.rev or 0) + 1
    local record = pack(rev, text)
    local info = { key = old.key, rev = rev }

    local got, name = pcall(function() return plain(part:ReadName()) end)
    if store.skipName then
        info.nameKept, info.nameWhy = false, "skipped on purpose (test)"
    elseif got and (name == "" or name:sub(1, #PREFIX) == PREFIX) then
        local set = pcall(function() part:SetName(record) end)
        local back = set and select(2, pcall(function() return plain(part:ReadName()) end)) or nil
        info.nameKept = (back == record)
        if info.nameKept and save ~= false then
            local controllerOk = pcall(function() controller:SaveCharacterData() end)
            info.saveAsked = controllerOk
        end
    else
        info.nameKept, info.nameWhy = false, got and "the name is someone's own text" or "name unreadable"
    end

    info.fileKept, info.fileWhy = writeFile(info.key, record)
    if not info.nameKept then note("name copy not kept: " .. tostring(info.nameWhy or "read-back differed")) end
    if not info.fileKept then note("file copy not kept: " .. tostring(info.fileWhy)) end
    return info.nameKept or info.fileKept, info
end

return store

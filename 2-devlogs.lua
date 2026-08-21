-- 2-devlogs.lua
--
-- Per-channel dev log for KOReader patches.
-- Writes to <data_dir>/devlogs/<channel>.log — one file per channel, separate
-- from crash.log.
--
-- This is an independent module that other patches can require:
--
--   local devlogs = require("2-devlogs")
--   devlogs.debug("my_channel", "something happened")
--   devlogs.info("my_channel", "something noteworthy")
--   devlogs.warn("my_channel", "something suspicious")
--   devlogs.error("my_channel", "something failed")
--
-- Channels are registered by consumer patches via registerChannel();
-- each patch instruments its own channel. See docs/feat-ob1-debug-log.md
-- for full documentation.
--
-- INSTALLATION:
--   Copy this file into koreader/patches/2-devlogs.lua
--   (create the "patches" folder if it doesn't exist), then restart KOReader.
--   This file must load BEFORE any patch that uses it (natsort: 2-devlogs.lua < 2-highlight-styles.lua).

local DataStorage = require("datastorage")

-- ─────────────────────────────────────────────────────────────────────────
-- 📝 DEV LOGS -- per-channel log with levels (debug/info/warn/error).
--     Each channel writes to its own file under <data_dir>/devlogs/.
--     If the patch is loaded, logging is active — no enable flag needed.
--
--     channels: canales activos (cada patch registra el suyo con registerChannel).
--     dir:      directorio base. <data_dir>/devlogs/
-- ─────────────────────────────────────────────────────────────────────────
local LOGGING = {
  channels = {},
  dir = DataStorage:getDataDir() .. "/devlogs",
}

os.execute("mkdir -p " .. LOGGING.dir)

-- ── Handles abiertos por canal (hash) ────────────────────────────────────
local HANDLES = {}

local function getHandle(channel)
  if HANDLES[channel] then return HANDLES[channel] end
  local path = LOGGING.dir .. "/" .. channel .. ".log"
  local h = io.open(path, "a")
  HANDLES[channel] = h
  return h
end

-- ── Función interna de escritura ─────────────────────────────────────────
-- Acepta valores o thunks (funciones): lo costoso se pasa como
-- function() ... end y solo se evalúa si el canal está activo.
local function writeLog(level, channel, ...)
  if not LOGGING.channels[channel] then return end
  local h = getHandle(channel)
  if not h then return end
  local parts = {}
  for i = 1, select("#", ...) do
    local v = select(i, ...)
    if type(v) == "function" then v = v() end
    parts[#parts + 1] = tostring(v)
  end
  local tag = level and ("[" .. level .. "] ") or ""
  h:write(tag .. table.concat(parts, " ") .. "\n")
  h:flush()
end

-- ── Funciones de nivel ───────────────────────────────────────────────────
local function debug(channel, ...) writeLog("DEBUG", channel, ...) end
local function info(channel, ...) writeLog("INFO", channel, ...) end
local function warn(channel, ...) writeLog("WARN", channel, ...) end
local function error(channel, ...) writeLog("ERROR", channel, ...) end

-- ── Registro de canales ────────────────────────────────────────────────
local function registerChannel(name) LOGGING.channels[name] = true end

-- ── Serializadores (formato en docs/feat-ob1-debug-log.md) ──────────────
local function debugRect(x, y, w, h) return string.format("rect{x=%d,y=%d,w=%d,h=%d}", x, y, w, h) end

local function debugBorder(bx, by, bw, bh, thick)
  return string.format("border{x=%d,y=%d,w=%d,h=%d,thick=%d}", bx, by, bw, bh, thick)
end

-- ── Expose via package.loaded so other patches can require("2-devlogs") ──
package.loaded["2-devlogs"] = {
  registerChannel = registerChannel,
  debug = debug,
  info = info,
  warn = warn,
  error = error,
  debugRect = debugRect,
  debugBorder = debugBorder,
}

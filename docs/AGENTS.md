# AGENTS.md

## What this is

A single-file KOReader patch (`2-highlight-styles.lua`) that adds 8
highlight/underline styles (wavy, squiggly, dash, dot, double underline,
zig-zag, circle, rectangle) plus per-style adjustable thickness to KOReader.
Supporting docs live in `docs/` (`REFERENCIA-TECNICA.md`,
`ESPECIFICACIONES-TECNICAS.md`, `ToDo.md`, `OB1_DEBUG_LOG.md`).

## No build/test/lint exists

There is no tooling, test framework, CI, or standalone runner in the repo.
The Lua file is **not** executable code on its own: it is loaded by
KOReader's patch loader at startup and must be copied to a real install as
`koreader/patches/2-highlight-styles.lua`, then the reader restarted.

Local pre-device verification (used for Fix-1 and Ob1, keep using it):
- Syntax: `luac -p 2-highlight-styles.lua` (also
  `lua5.1 -e "assert(loadfile('2-highlight-styles.lua'))"`).
- Formatting: `stylua --check 2-highlight-styles.lua` (config in
  repo-level `stylua.toml`; `stylua` binary lives under
  `~/.local/share/nvim/mason/bin/stylua`).
- A throwaway stub harness in `/tmp/opencode/` that preloads
  `package.loaded` with stub KOReader modules (`readerview`,
  `readerhighlight`, `blitbuffer`, `size`, `uimanager`, `spinwidget`,
  `gettext`, `logger`, `datastorage`, `readerui`) and defines
  `G_reader_settings`, then runs the real patch and asserts behavior
  (e.g. nominal registration, nil/missing `getHighlightStyles`, drawing
  smoke test, debug-log format).
Final verification is manual on-device.

## How it works (keep these in sync)

- The patch monkey-patches KOReader internals by `require(...)` at load time:
  `ReaderView.drawHighlightRect`, `ReaderHighlight.saveHighlight`,
  `ReaderHighlight.writePdfAnnotation`, and `ReaderUI.init` (for the
  Tools > More Tools > Highlight Style Thickness menu). It also mutates
  `ReaderHighlight.getHighlightStyles()`.
- A new style is two coupled changes: (1) a `{ key, label, thickness_key }`
  entry in `STYLE_OPTIONS` so it shows in the picker, and (2) a branch in the
  custom `drawHighlightRect` for key in `custom_drawers` that actually paints
  it. Adding a style in only one place breaks it.
- Only styles in `custom_drawers` are handled; everything else falls through
  to the original `drawHighlightRect`.
- Thickness is persisted in `G_reader_settings` under
  `fancy_highlight_thickness`; the last-used style under `highlight_drawer`.
  Max thickness is 12 (`value_max = 12`), min 1.
- The patch has a per-channel debug log (Ob1, see `OB1_DEBUG_LOG.md`): the
  `DEBUG` block at the top of the file (master switch + `channels` map)
  writes `[HS-DEBUG][<channel>] ...` lines to `<data_dir>/hs-debug.log`
  via `debugLog(channel, ...)`. The `draw` channel instruments
  `drawHighlightRect` (style/rect on entry, every `paint` as `rect{...}`,
  native `bb.paintBorder` as `border{...}`). Disable via
  `DEBUG.enabled = false` or `highlight_styles_debug = false` in settings.
  Cheap arguments can be passed as thunks (`function() ... end`) so they are
  only evaluated when the channel is active.
- The debug workflow is automated by the project-level opencode skill
  `hs-debug` (`.opencode/skills/hs-debug/`): parse the log, render the
  expected drawing program and pixel-diff it against a screenshot
  (Hyprland: `grim` + `hyprctl clients`). All Python goes through `uv run`
  (the script is a uv/PEP 723 script, stdlib only).

## Compatibility constraints

- The patch targets KOReader's internal API and was developed against one
  specific device/fork. If internals move (e.g. `drawHighlightRect`
  signature, `paintRect`/`paintRectRGB32`), the patch silently breaks.
  Keep the `pcall` guards and feature checks (`if bb.paintBorder then`),
  and don't assume APIs the original code didn't already rely on.
- Keep the file self-contained: no external files or dependencies.
  README: "This is a single, self-contained patch."
- Keep the filename prefix `2-` (KOReader patch loader picks up numbered
  `patches/*.lua` files).

## Style notes

- The file uses decorative `───` comment banner dividers and emoji markers
  in comments; keep that style when editing.
- No external Lua libraries beyond what the patch already requires.
- Formatting is enforced by repo-level `stylua.toml` (2-space indent,
  `call_parentheses = "Input"`); run `stylua` before committing.
- Commit messages are written in Spanish with conventional prefixes
  (`feat:`, `docs:`, `style:`, `fix:`).

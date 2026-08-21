# AGENTS.md

## What this is

A KOReader patch that adds 8 highlight/underline styles (wavy, squiggly,
dash, dot, double underline, zig-zag, circle, rectangle) plus per-style
adjustable thickness to KOReader. Consists of two files:

- `2-devlogs.lua` — per-channel dev log infrastructure (reusable module)
- `2-highlight-styles.lua` — highlight style definitions and drawing

Supporting docs live in `docs/` (`REFERENCIA-TECNICA.md`,
`ESPECIFICACIONES-TECNICAS.md`, `ToDo.md`, `DEBUG.md`, `feat-ob1-debug-log.md`).

## No build/test/lint exists

There is no tooling, test framework, CI, or standalone runner in the repo.
The Lua files are **not** executable code on their own: they are loaded by
KOReader's patch loader at startup and must be copied to a real install as
`koreader/patches/2-devlogs.lua` and `koreader/patches/2-highlight-styles.lua`,
then the reader restarted. Use `./bin/install-patches.sh` to automate this.
See `docs/DEBUG.md` for the complete debugging workflow.

Local pre-device verification (used for T1 and Ob1, keep using it):
- Syntax: `luac -p 2-devlogs.lua && luac -p 2-highlight-styles.lua` (also
  `lua5.1 -e "assert(loadfile('2-devlogs.lua'))"`).
- Formatting: `stylua --check 2-devlogs.lua && stylua --check 2-highlight-styles.lua`
  (config in repo-level `stylua.toml`; `stylua` binary lives under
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

- `2-devlogs.lua` provides the per-channel dev log infrastructure: the
  `registerChannel()` function, level functions `debug/info/warn/error`,
  and serializers `debugRect`/`debugBorder`. It registers itself in
  `package.loaded["2-devlogs"]` so other patches can `require("2-devlogs")`.
  See `docs/feat-ob1-debug-log.md` for details.
- `2-highlight-styles.lua` monkey-patches KOReader internals by `require(...)`
  at load time: `ReaderView.drawHighlightRect`, `ReaderHighlight.saveHighlight`,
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
- The patch has a per-channel dev log (Ob1, see `feat-ob1-debug-log.md`):
  `2-devlogs.lua` writes `[<LEVEL>] ...`
  lines to `<data_dir>/devlogs/<channel>.log` via `debug(channel, ...)`.
  Each patch registers its own channel with `registerChannel()`.
  The `draw` channel instruments `drawHighlightRect` (style/rect on entry,
  every `paint` as `rect{...}`, native `bb.paintBorder` as `border{...}`).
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
- Keep both files self-contained: no external dependencies beyond KOReader
  internals. `2-devlogs.lua` only requires `datastorage`.
- Keep the filename prefix `2-` (KOReader patch loader picks up numbered
  `patches/*.lua` files). `2-devlogs.lua` must sort before
  `2-highlight-styles.lua` (natsort: d < h).

## Style notes

- The file uses decorative `───` comment banner dividers and emoji markers
  in comments; keep that style when editing.
- No external Lua libraries beyond what the patch already requires.
- Formatting is enforced by repo-level `stylua.toml` (2-space indent,
  `call_parentheses = "Input"`); run `stylua` before committing.
- Commit messages are written in Spanish with conventional prefixes
  (`feat:`, `docs:`, `style:`, `fix:`).

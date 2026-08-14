# AGENTS.md

## What this is

A single-file KOReader patch (`2-fancy-highlight-styles.lua`) that adds 8
highlight/underline styles (wavy, squiggly, dash, dot, double underline,
zig-zag, circle, rectangle) plus per-style adjustable thickness to KOReader.
The README and the Lua file's header comment are the only docs.

## No build/test/lint exists

There is no tooling, test framework, CI, or standalone runner in the repo.
The Lua file is **not** executable code on its own: it is loaded by
KOReader's patch loader at startup and must be copied to a real install as
`koreader/patches/2-fancy-highlight-styles.lua`, then the reader restarted.

Local pre-device verification (used for T1, keep using it):
- Syntax: `luac -p 2-fancy-highlight-styles.lua` (also
  `lua5.1 -e "assert(loadfile('2-fancy-highlight-styles.lua'))"`).
- A throwaway stub harness in `/tmp/opencode/` that preloads
  `package.loaded` with stub KOReader modules (`readerview`,
  `readerhighlight`, `blitbuffer`, `size`, `uimanager`, `spinwidget`,
  `gettext`, `logger`, `readerui`) and defines `G_reader_settings`, then
  runs the real patch and asserts behavior (e.g. nominal registration,
  nil/missing `getHighlightStyles`, drawing smoke test).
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

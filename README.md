# 2-highlight-styles.lua

This single-file patch adds 8 new highlight/underline styles to KOReader:

- Wavy
- Squiggly
- Dash
- Dot
- Double Underline
- Zig-Zag
- Circle
- Rectangle

> [!NOTE]
> KOReader already ships with "Lighten" (shade), "Invert", "Underline" (underscore), and "Strikethrough" built in. You don't need any extra code for those; they're already in the style picker whenever you highlight text and tap the underline/style icon.

## Installation

#### 1. Copy this file into the "patches" folder inside your KOReader install
    e.g. koreader/patches/2-highlight-styles.lua
            (create the "patches" folder if it doesn't exist yet)

#### 2. Restart *KOReader*.

## To Use

#### 1. Select text (or tap an existing highlight) -> tap the underline/style icon -> you'll now see the new styles alongside the stock ones.
#### 2. To adjust line thickness, tap TOP menu, tap Tools icon > More Tools > Highlight Style Thickness.
#### 3. You can adjust each style individually, but maximum is 12px.

## Documentation

Technical documentation lives in `docs/`:

| File | Contents |
|---|---|
| [`docs/ESPECIFICACIONES-TECNICAS.md`](docs/ESPECIFICACIONES-TECNICAS.md) | Requirements, dependencies and KOReader internal APIs (verified against KOReader master) |
| [`docs/REFERENCIA-TECNICA.md`](docs/REFERENCIA-TECNICA.md) | Variables, functions and patch mechanics, plus the functionality needed for each fix |
| [`docs/ToDo.md`](docs/ToDo.md) | Known issues (ordered by complexity) and planned objectives |
| [`docs/AGENTS.md`](docs/AGENTS.md) | Guidance for agents working on this repo |
| [`docs/OB1_DEBUG_LOG.md`](docs/OB1_DEBUG_LOG.md) | Per-channel debug log (Ob1): records exactly what the patch paints to `<data_dir>/hs-debug.log`, useful for debugging and implementing the other objectives |

## Known issues and limitations

- The native "Underline" thickness override targets `Size.line.medium`, but KOReader master draws the underscore with `Size.line.thick`, so the override currently has no effect there (ToDo T3).
- With the custom styles, the note mark is only drawn for the "underline" note-marker variant; "sideline" and "sidemark" are dropped (ToDo T2).
- Custom styles cannot be represented in the PDF format and don't survive a PDF round-trip (ToDo T9).
- The patch was developed against a specific KOReader fork: internal APIs may differ in other versions, and some behaviors (screen coordinates, `Size.line`) depend on the installed version (ToDo T7).
- Pixel-by-pixel rendering loops (wavy/squiggly/zigzag/circle) can be slow on wide highlights (ToDo T8).

## Planned work

High-priority objectives tracked in [`docs/ToDo.md`](docs/ToDo.md):

- Rework the `circle` style (requirement analysis + implementation).
- Rework the `rectangle` style (requirement analysis + implementation).
- New styles: `parrafo` and `parrafo_z` (paragraph markers).

To debug and develop these objectives, the patch ships a per-channel debug log
(Ob1) that records exactly what it paints to `<data_dir>/hs-debug.log` (see
[`docs/OB1_DEBUG_LOG.md`](docs/OB1_DEBUG_LOG.md)). The opencode skill
`hs-debug` (`.opencode/skills/hs-debug/`) automates that workflow: parse the
log, render the expected drawing program, and pixel-diff it against a
screenshot.

## Screenshots

<img width="50%" height="50%" alt="highlightstylesscreenshot1" src="https://github.com/user-attachments/assets/a8f58756-226f-4d79-ac93-facd05bf6556" />
<img width="50%" height="50%" alt="highlightstylesscreenshot2" src="https://github.com/user-attachments/assets/e26e2d5d-9727-4202-8440-77868c0239f4" />
<img width="50%" height="50%" alt="highlightstylesscreenshot3" src="https://github.com/user-attachments/assets/b97543f8-7059-4aa2-be2b-934bcd14f2cf" />
<img width="50%" height="50%" alt="highlightstylesscreenshot4" src="https://github.com/user-attachments/assets/12d11454-64e8-4d81-b370-15d730dcdf54" />
<img width="50%" height="50%" alt="highlightstylesscreenshot5" src="https://github.com/user-attachments/assets/f12af090-02e5-46d7-a596-548118e654d8" />

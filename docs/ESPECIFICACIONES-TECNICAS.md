# Especificaciones Técnicas — `2-highlight-styles.lua`

> Este documento está contrastado contra el código real de KOReader. La
> **sección 6** recoge las APIs internas **verificadas contra el master de
> `koreader/koreader`** (`frontend/apps/reader/modules/readerview.lua`,
> `frontend/apps/reader/modules/readerhighlight.lua`,
> `frontend/ui/size.lua`) y sirve de base para corregir los errores
> documentados en `ToDo.md` y para correcciones futuras.

## 1. Descripción general

Patch de un solo archivo para KOReader que añade 8 estilos de
resaltado/subrayado — **wavy, squiggly, dash, dot, double underline,
zig-zag, circle, rectangle** — además de los ya integrados (Lighten, Underline,
Strikethrough, Invert), y permite ajustar el grosor (1–12 px) por estilo.

El patch **no es una aplicación**: es un archivo Lua que KOReader carga en
el arranque y que modifica (`monkey-patch`) los módulos internos de KOReader
en memoria. No tiene build, test, lint, CI ni runner propio; la verificación
es manual en el dispositivo.

## 2. Requisitos

| Requisito | Detalle |
|---|---|
| Plataforma | KOReader en un dispositivo e-ink (u otra plataforma soportada) |
| Runtime | LuaJIT / Lua 5.1, el que embebe KOReader |
| Entorno | Se ejecuta **dentro** de KOReader: requiere los globales `G_reader_settings`, `package.path` con las rutas `apps/`, `ui/`, `ffi/` |
| Dispositivo/fork | Desarrollado contra **un fork/dispositivo concreto**; el API verificado en este documento corresponde al master de KOReader y puede diferir del fork (ver §8) |
| Instalación | Copiar como `koreader/patches/2-highlight-styles.lua` (crear la carpeta `patches` si no existe) y reiniciar KOReader, o ejecutar `./bin/install-patches.sh` |
| Nombre de archivo | Debe conservar el prefijo `2-` (el cargador de patches de KOReader solo procesa `patches/*.lua` numerados) |

No hay requisitos de compilación ni dependencias externas: es autocontenido.

## 3. Dependencias (módulos internos de KOReader)

El patch hace `require(...)` de estos módulos en tiempo de carga (líneas 27-36
y 428). Depende de sus APIs internas; si KOReader las cambia, el patch se
rompe en silencio o con error.

| Módulo | Uso actual | Uso previsto para correcciones |
|---|---|---|
| `apps/reader/modules/readerview` | Sobrescribe `ReaderView.drawHighlightRect` | `pageToScreenTransform`, `setupNoteMarkPosition`, campos `self.highlight.*`, `self.note_mark_pos_x1/x2`, `self.note_mark_line_w`, `self.note_mark_sign` (§6.1) |
| `apps/reader/modules/readerhighlight` | `getHighlightStyles()`, hooks de `saveHighlight` y `writePdfAnnotation` | `editHighlightStyle`, `onCycleHighlightStyle`, `getHighlightColor`, tabla `highlight_style` (§6.2-6.6) |
| `apps/reader/readerui` | `ReaderUI.init` para registrar el menú (dentro de `pcall`) | `self.menu:registerToMainMenu` |
| `ffi/blitbuffer` | `paintRect`, `paintRectRGB32`, `paintBorder`, `isColor8`, `COLOR_BLACK` | `darkenRect`, `invertRect`, `blendRectRGB32`, `multiplyRectRGB`, `COLOR_GRAY_4` (`COLOR_BLACK` usado activamente en underline + sideline grayscale) |
| `ui/size` | `Size.line.medium` (se altera temporalmente) | `Size.line.thick` es el que usa el `underscore` nativo (§6.7) — corrección Fix-3 |
| `ui/uimanager` | `UIManager:show`, `UIManager:setDirty` | — |
| `ui/widget/spinwidget` | Diálogo numérico para el grosor | — |
| `gettext` | Función `_()` de traducción | — |
| `logger` | Requerido al inicio del archivo (desde Fix-1) para los `pcall` de registro y del menú | `warn`/`info` bajo `[HighlightStyles]` |
| `device` | `Screen` (`getWidth()`, `night_mode`) — nota de marca (corregido Fix-2) | — |

Globales de KOReader usados:

| Global | Uso |
|---|---|
| `G_reader_settings` | Persistencia: `readSetting` / `saveSetting` |

## 4. Persistencia de configuración

Claves que escribe el patch en `G_reader_settings`:

| Clave | Contenido | Dónde se usa |
|---|---|---|
| `fancy_highlight_thickness` | Tabla `{ <thickness_key> = <n> }` con el grosor de cada estilo | Líneas 128, 131-136, 138 |
| `highlight_drawer` | Último estilo (`drawer`) usado por el usuario | Líneas 129, 357, 359-361 |

Los grosores se cargan al arrancar y se re-aplican a `LINE_THICKNESS`
(validando que la clave exista y el valor sea numérico). La tabla se persiste
completa con cada cambio (línea 95).

Claves de KOReader relacionadas que conviene conocer:

| Clave | Dónde la usa KOReader | Relación con el patch |
|---|---|---|
| `highlight_drawer` | `ReaderHighlight:onReadSettings`/`onSaveSettings` (docsettings del documento) | El patch usa el **mismo nombre**; KOReader lo lee para restaurar `saved_drawer` |
| `highlight_drawing_style` | Menú principal (hold) — estilo **global** por defecto | Coexiste con `highlight_drawer`; ver coherencia en ToDo Fix-10 |
| `highlight_note_marker` | `ReaderView:init` → `self.highlight.note_mark` | Valores: `underline`, `sideline`, `sidemark`, `nil` — el patch cubre las 3 variantes (corregido en Fix-2) |
| `highlight_height_pct` | `drawHighlightRect` para `lighten`/`invert` | Los drawers custom no lo aplican (no aplica a subrayados) |

## 5. Ciclo de vida de carga

1. KOReader arranca y su cargador de patches ejecuta `2-highlight-styles.lua`.
2. El código de nivel superior hace `require(...)` de los módulos (los carga si no estaban).
3. Los `require` devuelven las **tablas singletons** de KOReader; asignar `ReaderView.drawHighlightRect = ...` muta esas mismas tablas, de modo que **todas** las referencias internas de KOReader ven los cambios.
4. Se registran los estilos nuevos en la lista que devuelve `getHighlightStyles()` y se conectan los hooks de guardado y el menú.
5. A partir de ahí, cada vez que KOReader dibuja/guarda un resaltado pasa por el código del patch.

> El paso 4 está protegido con `pcall` desde la corrección Fix-1 (branch
> `fix/t1-style-registration-pcall`): si `getHighlightStyles()` falla o no
> devuelve tabla, se loguea un warning y el patch continúa.

## 6. APIs internas de KOReader verificadas (master)

Hechos verificados en el código fuente de `koreader/koreader@master`. Son la
referencia de terreno para las correcciones de `ToDo.md`.

### 6.1 `ReaderView.drawHighlightRect(bb, _x, _y, rect, drawer, color, draw_note_mark)`

- En master, los parámetros `_x`, `_y` están **intencionalmente sin usar**
  (prefijo `_`). `rect` llega **ya transformado a coordenadas de pantalla**
  (los callers usan `pageToScreenTransform`). Dibujar con `rect.x/y`
  directamente es correcto **en master**; en versiones antiguas el original
  sumaba `x + px, y + py` (offsets de margen) — de ahí la corrección Fix-7.
- Callers: `drawTempHighlight`, `drawPageSavedHighlight`,
  `drawXPointerSavedHighlight`. Pasan `draw_note_mark = item.note and true or
  nil` y, en resaltados multi-línea, solo se marca la **primera línea**
  (`draw_note_mark = draw_note_mark and false` en el bucle de boxes).
- Drawers nativos (comportamiento de referencia):
  - **`lighten`**: gris → `bb:darkenRect(x, y, w, h, lighten_factor)`; color → `bb:multiplyRectRGB` o `bb:blendRectRGB32`. Antes, si `highlight_height_pct` está definido, recorta `h` y centra `y`.
  - **`invert`**: `bb:invertRect(x, y, w, h)`. Aplica también `highlight_height_pct`.
  - **`underscore`**: dibuja en `(x, y + h - 1, w, Size.line.thick, color)` usando **`Size.line.thick`** (¡no `medium`!). Gris → `color = Blitbuffer.COLOR_GRAY_4`; RGB32 → `Screen.night_mode and color:invert() or color`.
  - **`strikeout`**: `Size.line.medium`, en `y + math.floor(h / 2) + 1` (+2 en paging).
- Estado del `ReaderView` implicado (`self.highlight`, creado en `init`):
  `lighten_factor`, `note_mark`, `temp_drawer = "lighten"`, `saved_drawer =
  "lighten"`, `temp`, `saved_color`, `page_boxes`, `visible_boxes`, y los
  campos de marca de nota `self.note_mark_pos_x1`, `self.note_mark_pos_x2`,
  `self.note_mark_line_w = 3`, `self.note_mark_sign` (IconWidget creado en
  `setupNoteMarkPosition`, llamada desde `recalculate`).

### 6.2 `ReaderHighlight.getHighlightStyles()` y la tabla `highlight_style`

- En `readerhighlight.lua`:

  ```lua
  local highlight_style = {
      {_("Lighten"), "lighten"},
      {_("Underline"), "underscore"},
      {_("Strikethrough"), "strikeout"},
      {_("Invert"), "invert"},
  }

  function ReaderHighlight.getHighlightStyles()
      return highlight_style
  end
  ```

- Es una función **estática** (`.` y sin `self`). Devuelve la **misma tabla
  local** que recorren todos los menús de estilos (menú principal,
  `editHighlightStyle`, selector de aviso, `onCycleHighlightStyle`), por lo
  que `table.insert` del patch alcanza a todos los puntos de la UI.
- `getHighlightStyleString(style)` recorre la misma tabla para la lista de
  marcadores/libro de notas.
- Peligro: si en el fork no existe la función, `getHighlightStyles()` devuelve
  `nil` y el `ipairs` actual (líneas 100-112) falla en el arranque → Fix-1.

### 6.3 `ReaderHighlight:saveHighlight(extend_to_sentence)`

- Construye `item` con `drawer = self.selected_text.drawer or
  self.view.highlight.saved_drawer` y `color = self.selected_text.color or
  self.view.highlight.saved_color`.
- En la rama `paging` llama `self:writePdfAnnotation("save", item)`.
- Añade el item a las anotaciones, emite `AnnotationsModified` y **retorna
  `index`, o `nil` si no había selección válida**.
- Implicaciones para el hook del patch: el drawer "real" puede estar en
  `selected_text.drawer` (Fix-4) y el popup solo debe aparecer si hubo resaltado
  (Fix-5).

### 6.4 `ReaderHighlight:writePdfAnnotation(action, item, content)`

- Firma exacta: `(self, action, item, content)`. El tercer argumento es
  `content` (no un vararg). El patch lo captura como `...` y lo reenvía:
  funcionalmente correcto, pero conviene ajustar la firma para legibilidad.
- Guarda inicial: `if not (self.document.is_pdf and self.highlight_write_into_pdf
  and item.drawer) then return end` — **solo actúa en PDF**.
- Acciones: `"save"` → `self.document:saveHighlight(page, item,
  self:getHighlightColor(item.color))`; `"delete"` → `deleteHighlight`;
  `"content"` → `updateHighlightContents`.
- En EPUB (rolling) no se invoca: el estilo se guarda solo por `saveHighlight`.
- `editHighlightStyle` (cambiar estilo de un resaltado existente) llama a
  `writePdfAnnotation("delete", item)` → `item.drawer = value` →
  `writePdfAnnotation("save", item)` → (si hay nota) `writePdfAnnotation("content", ...)`.
  Es el flujo por el que el hook ve un `"save"` al editar un estilo existente.

### 6.5 Ciclo de vida de `self.view.highlight.saved_drawer`

Asignaciones en master:

| Punto | Código |
|---|---|
| `ReaderView:init` | `saved_drawer = "lighten"`, `temp_drawer = "lighten"` |
| Menú principal (`addToMainMenu`) | `self.view.highlight.saved_drawer = style` |
| `onCycleHighlightStyle` | `self.view.highlight.saved_drawer = highlight_style[next_style_num][2]` (ciclo numérico, depende del tamaño de `highlight_style`) |
| `onReadSettings` | `config:readSetting("highlight_drawer") or G_reader_settings:readSetting("highlight_drawing_style") or self.view.highlight.saved_drawer` |
| `onSaveSettings` | `doc_settings:saveSetting("highlight_drawer", self.view.highlight.saved_drawer)` |

Consecuencia: `highlight_drawer` (docsettings) y `highlight_drawing_style`
(global) son fuentes distintas del estilo; el patch escribe `highlight_drawer`
en `G_reader_settings`, que KOReader sí lee — ver coherencia en Fix-10.

### 6.6 Estilos y PDF: `ANNOT_TYPE_DRAWER` (round-trip)

```lua
local ANNOT_TYPE_DRAWER = {
    [8]  = "lighten",    -- PDF_ANNOT_HIGHLIGHT
    [9]  = "underscore", -- PDF_ANNOT_UNDERLINE
    [10] = "underscore", -- PDF_ANNOT_SQUIGGLY (closest equivalent)
    [11] = "strikeout",  -- PDF_ANNOT_STRIKE_OUT
}
```

Al importar anotaciones PDF, el drawer se deduce del tipo de anotación. El PDF
estándar **no puede representar** wavy/squiggly/dash/...; al escribir en el
PDF, KOReader guarda el tipo de anotación, no el drawer custom. Los estilos
custom solo persisten en los docsettings de KOReader. → Fix-9.

### 6.7 `ui/size.lua` — `Size.line`

```lua
line = {
    thin = Screen:scaleBySize(0.5),
    medium = Screen:scaleBySize(1),
    thick = Screen:scaleBySize(1.5),
    focus_indicator = Screen:scaleBySize(5),
    progress = Screen:scaleBySize(7),
},
```

- `underscore` usa **`thick`**; `strikeout` y la marca de nota `underline` usan
  **`medium`**.
- El envoltorio actual del patch altera solo `Size.line.medium` → en master no
  afecta al `underscore` (Fix-3).

## 7. Restricciones y límites

- Grosor por estilo: mínimo **1**, máximo **12** (`value_min = 1`, `value_max = 12`).
- Valores de geometría fijos: `DOUBLE_UNDERLINE_GAP = 3`, `WAVY_SIZE = {w=12,h=3}`, `SQUIGGLY_SIZE = {w=7,h=4}`, `ZIGZAG_SIZE = {w=5,h=5}`, `DASH_SIZE = {dash=8,gap=4}`, `DOT_SIZE = {dot=3,gap=3}`.
- Solo los estilos presentes en `custom_drawers` son gestionados por el patch; el resto cae al `drawHighlightRect` original.
- La marca de nota solo se pinta en la **primera línea** de un resaltado multi-línea (comportamiento heredado de master).
- Los estilos custom no sobreviven a un round-trip con el PDF (§6.6).
- El ciclo de estilos de KOReader recorre ahora toda la tabla `highlight_style` (9+ entradas) — Fix-10.
- No introduce archivos externos ni dependencias fuera de los módulos internos de KOReader.

## 8. Riesgos de compatibilidad y divergencias detectadas

| # | Divergencia detectada | Impacto | Referencia |
|---|---|---|---|
| D1 | Registro de estilos sin `pcall` (líneas 100-112) | Si `getHighlightStyles()` no existe en el fork, error al arrancar | ✅ Corregido en Fix-1 (`pcall` + validación de tipo; warning y continuar) |
| D2 | Marca de nota solo para `underline`; `sideline`/`sidemark` no se dibujan con estilos custom | Marca de nota perdida con los estilos del patch | ✅ Corregido en Fix-2 (underline + sideline + sidemark) |
| D3 | Grosor del `underscore` altera `Size.line.medium`, pero el original usa `Size.line.thick` | El ajuste de grosor del subrayado nativo **no tiene efecto** en master | Fix-3 |
| D4 | El patch dibuja con `rect.x/y` e ignora `_x/_y` | Correcto en master; desplazado en forks con el comportamiento antiguo (offsets `x,y`) | Fix-7 |
| D5 | Hook de `saveHighlight` lee solo `saved_drawer` | Popup con estilo equivocado si el usuario eligió estilo puntual (`selected_text.drawer`) | Fix-4 |
| D6 | Popup sin comprobar que hubo resaltado | Popup "fantasma" en intentos fallidos | Fix-5 |
| D7 | `saveHighlight` (paging) llama a `writePdfAnnotation("save")` internamente | Posible doble popup si ambos drawers difieren | Fix-6 |
| D8 | Firma de `writePdfAnnotation` capturada con `...` | Funcional pero no coincide con `(action, item, content)` | Fix-6 (de paso) |
| D9 | Bucles por píxel en wavy/squiggly/zigzag/circle | Rendimiento pobre en resaltados anchos en e-ink | Fix-8 |
| D10 | Estilos custom no representables en PDF (`ANNOT_TYPE_DRAWER`) | Pérdida de estilo al recargar desde el PDF | Fix-9 |
| D11 | `onCycleHighlightStyle` y global `highlight_drawing_style` no integrados | Coherencia del estilo tras reinicio / ciclo con estilos nuevos | Fix-10 |
| D12 | Dependencia de una versión/fork concreta de KOReader | Fallos silenciosos si cambian firmas, nombres de campos o el tamaño de `highlight_style` | §2, §6 |

Reglas generales: conservar los `pcall`, el `if bb.paintBorder then` y el
chequeo `Blitbuffer.isColor8`; no asumir APIs que el código original de
KOReader no use; verificar siempre contra la versión real instalada.

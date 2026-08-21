# Referencia Técnica — variables, funciones y mecánica del patch

> Documenta `2-highlight-styles.lua` (487 líneas). Los números de línea
> se refieren a la versión actual del archivo.
>
> Contraste con el código real de KOReader (master) en
> `ESPECIFICACIONES-TECNICAS.md` §6. La sección **5** de este documento detalla
> las correcciones pendientes (`ToDo.md`) y las **funcionalidades necesarias**
> para cada una. La sección **6** reproduce el comportamiento original de
> KOReader que hay que imitar.

## 1. Variables y constantes

### 1.1 Constantes de geometría (líneas 52-57)

| Constante | Valor | Descripción |
|---|---|---|
| `DOUBLE_UNDERLINE_GAP` | `3` | Separación entre las dos líneas del subrayado doble |
| `WAVY_SIZE` | `{ w = 12, h = 3 }` | Período (`w`) y amplitud (`h`) de la onda sinusoidal del estilo wavy |
| `SQUIGGLY_SIZE` | `{ w = 7, h = 4 }` | Período y amplitud de squiggly (onda más corta y alta) |
| `ZIGZAG_SIZE` | `{ w = 5, h = 5 }` | Ancho y alto del diente del zig-zag |
| `DASH_SIZE` | `{ dash = 8, gap = 4 }` | Largo de cada trazo y del hueco del estilo dash |
| `DOT_SIZE` | `{ dot = 3, gap = 3 }` | Largo de cada punto y del hueco del estilo dot |

### 1.2 Configuración de estilos

- **`LINE_THICKNESS`** (líneas 88-98): tabla con el grosor por defecto de cada
  estilo (todos a `2`). Se **muta en tiempo de carga** con los valores
  guardados y en cada cambio desde los diálogos. Claves:
  `underline, wavy, squiggly, dash, dot, double_underline, zigzag, circle, rectangle`.
- **`STYLE_OPTIONS`** (líneas 109-119): lista de entradas `{ key, label,
  thickness_key }`. `key` es el identificador interno del estilo en KOReader;
  `label` (traducida con `_()`) es el nombre mostrado; `thickness_key`
  indica la clave de `LINE_THICKNESS` asociada. Esta tabla **registra** los
  estilos en el selector de KOReader.
- **`THICKNESS_BY_DRAWER`** (líneas 121-124): mapa `drawer key → thickness_key`,
  construido automáticamente a partir de `STYLE_OPTIONS`. Se usa para saber si
  un estilo tiene grosor ajustable.
- **`custom_drawers`** (líneas 164-173): conjunto de los 8 estilos que el
  patch dibuja él mismo. Todo lo que no esté aquí **cae** al
  `drawHighlightRect` original.

### 1.3 Claves de persistencia (líneas 128-129)

| Variable | Valor | Nota |
|---|---|---|
| `THICKNESS_SETTINGS_KEY` | `"fancy_highlight_thickness"` | Propia del patch |
| `DRAWER_SETTINGS_KEY` | `"highlight_drawer"` | Mismo nombre que KOReader persiste en docsettings (`onSaveSettings`) y lee en `onReadSettings` — ver Fix-10 |

### 1.4 Referencias y estado

| Variable | Línea | Descripción |
|---|---|---|
| `Screen` | 36 | `require("device").screen` — usado para `getWidth()` (lógica de posición x en nota de marca) y `night_mode` (inversión de color en sideline RGB) |
| `is_gray` | 183 | `not color or Blitbuffer.isColor8(color)` — usado en la rama sideline de la nota de marca para decidir `paintRect` vs `paintRectRGB32` |
| `saved_thickness` | 131 | Tabla leída de settings al arrancar; se mezcla sobre `LINE_THICKNESS` validando claves y tipos |
| `orig_drawHighlightRect` | 162 | El `drawHighlightRect` **original** de `ReaderView` (antes del 1er reemplazo) |
| `orig_drawHighlightRect2` | 335 | El método ya parcheado (referencia para el 2º envoltorio, que gestiona el grosor del `underscore` nativo). ⚠️ En master el `underscore` usa `Size.line.thick`, no `medium` → el ajuste actual no surte efecto (Fix-3) |
| `last_seen_drawer` | 357 | Último estilo usado (para no abrir el popup de grosor repetidamente). Solo se actualiza vía los hooks; inicializado desde settings |
| `orig_saveHighlight` | 398 | `saveHighlight` original de `ReaderHighlight` |
| `orig_writePdfAnnotation` | 411 | `writePdfAnnotation` original de `ReaderHighlight` |
| `THICKNESS_MENU_ORDER` | 430-440 | Orden y etiquetas del submenú de grosor en Tools > More Tools |
| `orig_ReaderUI_init` | 475 | `ReaderUI.init` original |
| `ok_menu`, `menu_err` | 427, 487 | Resultado del `pcall` del registro del menú |

## 2. Funciones

### 2.1 Internas del patch

| Función | Línea | Descripción |
|---|---|---|
| `persistThicknessSettings()` | 138 | Guarda `LINE_THICKNESS` completo en `G_reader_settings` bajo `fancy_highlight_thickness` |
| `persistDrawer(drawer)` | 359-361 | Guarda el último estilo usado bajo `highlight_drawer` |
| `maybeOfferThicknessPicker(drawer, dirty_target)` | 363-396 | Si el estilo cambió respecto a `last_seen_drawer` y tiene `thickness_key`, muestra un `SpinWidget` (1-12) cuyo `callback` actualiza `LINE_THICKNESS`, persiste y marca la pantalla como sucia (`UIManager:setDirty`). ⚠️ `last_seen_drawer` se actualiza aquí, pero el drawer que recibe depende de los hooks (Fix-4/Fix-5/Fix-6) |
| `showThicknessPickerFromMenu(thickness_key, label)` | 442-456 | Igual que el anterior pero sin persistencia de drawer ni redibujado; se invoca desde el menú |
| `ThicknessMenu:addToMainMenu(menu_items)` | 459-473 | Registra la entrada `Highlight Style Thickness` en el menú principal (Tools > More Tools) |

### 2.2 Closures de dibujo (dentro de `drawHighlightRect`)

| Closure | Línea | Descripción |
|---|---|---|
| `paint(px, py, pw, ph)` | 187-194 | Dibuja un rectángulo relleno usando `bb:paintRect` (color 8-bit) o `bb:paintRectRGB32` (resto), según `Blitbuffer.isColor8(color)`. ⚠️ No aplica offsets `_x/_y` (correcto en master; ver Fix-7) |
| `paintBorder(bx, by, bw, bh, thick)` | 196-206 | Borde: usa `bb.paintBorder` si existe; si no, dibuja 4 rectángulos (superior, inferior, izquierdo, derecho) |

### 2.3 Hooks sobre KOReader (monkey-patches)

| Hook | Línea | Qué hace | Corrección asociada |
|---|---|---|---|
| `ReaderView.drawHighlightRect(self, bb, _x, _y, rect, drawer, color, draw_note_mark)` (1º) | 175-332 | Dibuja los estilos custom. Firma **debe** coincidir con la de KOReader (en master `_x, _y` se ignoran y `rect` llega en coords. de pantalla). Los estilos no custom delegan en `orig_drawHighlightRect`. Al final dibuja la marca de nota completa: `underline` (COLOR_BLACK), `sideline` (color del highlight, grayscale usa COLOR_BLACK) y `sidemark` (icono de lápiz). ✅ Fix-2 implementado | Fix-2 (marca completa), Fix-7 (coords) |
| `ReaderView.drawHighlightRect` (2º envoltorio) | 334-346 | Para `drawer == "underscore"`, ajusta temporalmente `Size.line.medium` al grosor elegido, llama al método parcheado con `pcall` y restaura el valor. ⚠️ Debe apuntar a `Size.line.thick` (el que usa el `underscore` nativo) y restaurar también `medium` | Fix-3 |
| `ReaderHighlight.saveHighlight` | 398-409 | Llama al original; si el resaltado guardado tiene `saved_drawer`, persiste el estilo y ofrece el selector de grosor. ⚠️ Ignora `selected_text.drawer`; dispara aunque no se haya creado resaltado | Fix-4, Fix-5 |
| `ReaderHighlight.writePdfAnnotation` | 411-421 | Llama al original; si `item.drawer` existe y `action == "save"`, persiste el estilo y ofrece el selector. ⚠️ `saveHighlight` lo invoca internamente en paging → posible doble popup | Fix-6 |
| `ReaderUI.init` | 475-484 | Llama al original y registra `ThicknessMenu` con `self.menu:registerToMainMenu(...)` si está disponible | — |

## 3. Cómo aplica el patch los cambios

### 3.1 Registro de estilos en el selector (líneas 145-158)
Obtiene la lista viva `highlight_styles = ReaderHighlight.getHighlightStyles()`
y, para cada entrada de `STYLE_OPTIONS` cuyo `key` aún no exista, inserta
`{ opt.label, opt.key }`. Como la lista es la misma tabla local
`highlight_style` que leen los menús (verificado: `getHighlightStyles()`
devuelve esa tabla), los estilos aparecen en todos los selectores de la UI.

✅ Desde Fix-1 (branch `fix/t1-style-registration-pcall`) el registro va envuelto
en `pcall` con validación `type(highlight_styles) == "table"`; ante fallo se
loguea `logger.warn("[HighlightStyles] Could not register highlight
styles: ...")` y el patch continúa cargando. `logger` se requiere al inicio
del archivo (junto a los demás `require`), y se eliminaron los
`require("logger")` duplicados del bloque del menú.

### 3.2 Dibujo de los estilos (líneas 175-332)
Cada estilo custom es un branch en el `drawHighlightRect` parcheado:

- **wavy** / **squiggly** (208-223): pinta columna a columna, desplazando `dy =
  floor(sin(i/wave_w·π)·wave_h + 0.5)` desde `cy = y + h - 2`.
- **dash** / **dot** (224-237): barrido `for i = 0, w, dash_len+gap_len`
  pintando trazos de longitud limitada (`math.min`) en `y + h - thick`.
- **double_underline** (238-241): dos rectángulos horizontales separados por
  `DOUBLE_UNDERLINE_GAP`.
- **zigzag** (242-256): onda triangular: `phase = i % (zig_w*2)`, sube en la
  primera mitad y baja en la segunda, centrado con `- floor(zig_h/2)`.
- **circle** (257-278): elipse parametrizada (`steps = max(24, floor(w/3))`)
  con interpolación lineal entre puntos consecutivos para evitar huecos; pinta
  manchas `thick × thick`. El rectángulo completo (`w,h` del resaltado) hace
  que abarque todo el alto de línea y tape texto; coste alto (Fix-8, Refactor-11).
- **rectangle** (279-281): `paintBorder(x, y, w, h, thick)` — borde completo,
  con el borde superior sobre el texto (Refactor-12).

### 3.3 Grosor del subrayado nativo (líneas 334-346)
El 2º envoltorio sobrescribe temporalmente el global `Size.line.medium` con
`LINE_THICKNESS.underline` mientras dibuja el `underscore`, y lo restaura con
`pcall`. **Problema verificado:** en master el `underscore` dibuja con
`Size.line.thick` (y la marca de nota con `Size.line.medium`), así que alterar
solo `medium` no cambia el grosor del subrayado (Fix-3). La funcionalidad
correcta debe sobrescribir **`Size.line.thick`** (y `medium`, para la nota)
dentro del `pcall` y restaurar ambos.

### 3.4 Auto-popup de grosor al cambiar de estilo (líneas 348-421)
En vez de rastrear el menú (frágil), el patch engancha los **dos puntos
donde KOReader realmente confirma un estilo**: `saveHighlight` (resaltado
nuevo) y `writePdfAnnotation` (actualización de uno existente). Solo abre el
`SpinWidget` si el estilo **cambió** respecto al último usado, evitando molestar
en cada resaltado.

Flujo real (verificado): en paging+PDF, `saveHighlight` llama internamente a
`writePdfAnnotation("save", item)`. El hook de esta última se dispara primero
con `item.drawer`; después el hook de `saveHighlight` con `saved_drawer`. Si
ambos difieren → **dos popups** (Fix-6). Además `saved_drawer` no refleja un
estilo puntual elegido en el selector de aviso (`selected_text.drawer`) → popup
con estilo equivocado (Fix-4).

### 3.5 Menú de respaldo (líneas 427-487)
Un `pcall` intenta registrar `Tools > More Tools > Highlight Style Thickness`
enganchando `ReaderUI.init`. Si el menú no está disponible (`self.menu`), solo
escribe un `logger.warn`; si el `pcall` falla, loguea el error y el resto del
patch sigue funcionando.

## 4. Consideraciones para modificar el patch

### 4.1 Añadir un nuevo estilo (lista de comprobación)
Un estilo nuevo necesita **dos cambios acoplados**; añadirlo solo en un lugar
lo rompe:

1. Entrada `{ key, label, thickness_key }` en `STYLE_OPTIONS` (visible en el selector).
2. Clave en `custom_drawers` + rama en el `drawHighlightRect` parcheado que pinte el estilo.
3. (Opcional) Valor por defecto en `LINE_THICKNESS`.
4. (Opcional) Entrada en `THICKNESS_MENU_ORDER` para el menú de grosor.

El picker de grosor aparece automáticamente si el estilo tiene `thickness_key`
(por la construcción de `THICKNESS_BY_DRAWER`). Al añadir estilos, el ciclo de
estilos de KOReader (`onCycleHighlightStyle`) recorrerá la tabla completa (Fix-10).

### 4.2 No romper la compatibilidad
- **No** asumir APIs que KOReader no usara ya: conservar los `pcall`, el
  `if bb.paintBorder then` y el chequeo `Blitbuffer.isColor8`.
- No cambiar la firma de `drawHighlightRect`; KOReader la invoca con esos
  argumentos exactos (y en master espera que `rect` ya esté en coords. de
  pantalla).
- Mantener el archivo autocontenido y el prefijo `2-` en el nombre.
- El grosor debe mantenerse en el rango 1-12.

### 4.3 Verificación
No hay test runner: ejecutar `./bin/install-patches.sh`, reiniciar KOReader y
probar en el dispositivo (dibujado de cada estilo, cambio de grosor, persistencia
tras reiniciar, subrayado nativo, marcas de nota). Con fallos silenciosos,
revisar el log de KOReader (el patch escribe `logger.info`/`logger.warn` bajo
el prefijo `[HighlightStyles]`).

### 4.4 Riesgo principal
El parche sobreescribe APIs internas de KOReader desarrolladas contra un
fork/dispositivo concreto. Si KOReader cambia firmas, nombres de campos
(`saved_drawer`, `item.drawer`, `note_mark`) o el comportamiento de
`getHighlightStyles()`, el patch falla silenciosamente o deja de dibujar.
Antes de tocar nada, verificar contra la versión real de KOReader instalada
(ver `ESPECIFICACIONES-TECNICAS.md` §6 para el estado verificado en master).

## 5. Correcciones requeridas y funcionalidades necesarias

> Mapa entre los objetivos de `ToDo.md` y los cambios funcionales concretos.
> Cada corrección indica qué funcionalidad hay que implementar y las piezas
> del patch afectadas.
>
> Convención de nombres: los objetivos `T1`–`T10` se referencian como
> `Fix-1`–`Fix-10`, `T11`–`T12` como `Refactor-11`/`Refactor-12` y
> `T13`–`T14` como `Feat-13`/`Feat-14`. `Ob1` conserva su nombre; el canal
> de depuración `t11` del código tampoco cambia.

### Fix-1 — Proteger el registro de estilos con `pcall` (robustez al arranque) — ✅ IMPLEMENTADO
**Estado (branch `fix/t1-style-registration-pcall`):**
- `logger` se requiere al inicio del archivo (junto a los demás `require`).
- El registro (antes líneas 100-112) está envuelto en `pcall` con validación
  `type(highlight_styles) == "table"`; ante fallo se loguea
  `logger.warn("[HighlightStyles] Could not register highlight styles: ", err)`
  y el resto del patch (hooks y menú) sigue activo.
- Se eliminaron los `require("logger")` duplicados del bloque del menú.
- Verificación: `luac -p` + harness de stubs (`/tmp/opencode/test_t1.lua`) en
  tres escenarios — nominal (12 estilos, 0 warnings), `getHighlightStyles()`
  devuelve `nil`, y función ausente (warning + patch vivo). El harness falla
  contra la versión pre-fix con el error real de `ipairs`.

### Fix-2 — Marca de nota completa (underline + sideline + sidemark) — ✅ IMPLEMENTADO
**Estado:**
- Añadido `local Screen = require("device").screen` (línea 36).
- Añadido `local is_gray = not color or Blitbuffer.isColor8(color)` (línea 183).
- El bloque de 3 líneas (solo underline en `color`) se reemplazó por el bloque
  completo de ~48 líneas (líneas 284-331) con las 3 variantes:
  - `underline`: siempre `COLOR_BLACK` en la parte inferior del rectángulo.
  - `sideline`: `COLOR_BLACK` en grayscale (e-ink), color del highlight en RGB
    con `night_mode` invert.
  - `sidemark`: `self.note_mark_sign:paintTo(bb, ...)` solo en la primera línea.
- Bloque con comentarios descriptivos explicando cada variante y la semántica
  de `draw_note_mark` (true en primera línea, false en siguientes, nil sin nota).

### Fix-3 — Grosor del `underscore` nativo (apuntar a `Size.line.thick`)
**Funcionalidades necesarias:**
- En el 2º envoltorio (líneas 334-346), sobrescribir **`Size.line.thick`**
  (usado por el drawer `underscore`) además de `Size.line.medium` (usado por
  la marca de nota), y restaurar ambos tras el `pcall`.
- Antes de la corrección, confirmar en el fork instalado qué constante usa su
  drawer `underscore` (`grep "underscore" frontend/apps/reader/modules/readerview.lua`).
- Mantener el `pcall` para garantizar la restauración incluso con error.

### Fix-4 — Drawer real para el popup (`selected_text.drawer`)
**Funcionalidades necesarias:**
- En el hook de `saveHighlight` (líneas 398-409), derivar el drawer como KOReader:
  `local drawer = (self.selected_text and self.selected_text.drawer) or self.view.highlight.saved_drawer`.
- Persistir y ofrecer el picker con **ese** drawer, no solo `saved_drawer`.

### Fix-5 — Popup solo si se creó un resaltado
**Funcionalidades necesarias:**
- Guardar el resultado del original: `local result = orig_saveHighlight(self, ...)`.
- Solo ejecutar `persistDrawer`/`maybeOfferThicknessPicker` cuando `result ~= nil`
  (en master `saveHighlight` retorna `index` o `nil`).

### Fix-6 — Evitar el doble popup (paging + PDF)
**Funcionalidades necesarias:**
- Reconocer que `saveHighlight` (paging) llama internamente a
  `writePdfAnnotation("save", item)`, así que ambos hooks pueden disparar.
- Centralizar el disparo: p. ej. que solo el hook de `writePdfAnnotation`
  ofrezca el picker (cubre tanto el resaltado nuevo en PDF como el cambio de
  estilo de uno existente vía `editHighlightStyle`), o añadir un flag
  "popup ya ofrecido en este ciclo de guardado" que descarte el segundo.
- De paso, ajustar la firma del hook a `function(self, action, item, content)`
  (reemitir `content`) para coincidir con la real (verificada).

### Fix-7 — Coordenadas de pantalla según el fork (`_x`, `_y`)
**Funcionalidades necesarias:**
- Verificar en el fork si su `drawHighlightRect` original suma `x, y` a `rect`
  (comportamiento antiguo) o usa `rect` directamente (comportamiento master,
  donde `_x, _y` están sin usar).
- Si el fork suma offsets: modificar el closure `paint` (línea 187) para
  pintar en `x + px, y + py` usando los `_x, _y` recibidos, y ajustar también
  la marca de nota y `paintBorder`.
- Documentar la decisión (master vs. fork) en el README/ESPECIFICACIONES.

### Fix-8 — Rendimiento de los bucles por píxel
**Funcionalidades necesarias:**
- `wavy`/`squiggly`/`zigzag`: precomputar la tabla de desplazamientos `dy` por
  período y reutilizarla (en vez de `math.sin` por columna), o restringir el
  bucle al período repetido.
- `circle`: reducir `steps` (hoy `max(24, floor(w/3))`) y/o los sub-pasos de
  interpolación; validar visualmente que no aparezcan huecos.
- Medir el efecto con un resaltado a ancho completo de página y varias notas.

### Fix-9 — Round-trip de estilos custom en PDF
**Funcionalidades necesarias:**
- Confirmar en el fork si el drawer se pierde al guardar/recargar el PDF
  (en master el PDF solo guarda el tipo de anotación; `ANNOT_TYPE_DRAWER`
  mapea al recargar).
- Decidir estrategia: (a) aceptar y documentar la limitación; (b) persistir el
  estilo en los docsettings del documento (KOReader ya guarda `highlight_drawer`
  por documento) y verificar que `onReadSettings` lo restaura; (c) alternativa
  de sidecar/metadata (más complejo, salir del alcance de "self-contained").

### Fix-10 — Ciclo de estilos y estilo global
**Funcionalidades necesarias:**
- Revisar `onCycleHighlightStyle`: recorre `highlight_style` numéricamente;
  con 9+ entradas ahora cicla por todos los estilos nuevos (comprobar que el
  wrap-around es por tamaño de tabla, no por índice fijo 4).
- Decidir la relación entre `highlight_drawer` (que escribe el patch en
  `G_reader_settings`) y el global `highlight_drawing_style` de KOReader, para
  que el estilo se conserve coherentemente tras reiniciar.

### Refactor-11 — Estilo `circle`: revisar requisito, modificarlo e implementar
**Funcionalidades necesarias:**
- **Identificación del requisito actual:** elipse inscrita en todo el
  `rect` (`cx, cy = x + w/2, y + h/2`, `rx = w/2, ry = h/2`, líneas 257-278);
  abarca todo el alto de línea (tapa texto) y es el dibujo más costoso.
- **Redefinir el requisito:** elegir y fijar una especificación (p. ej.
  circunferencia de tamaño fijo proporcional al cuerpo de texto situada al
  inicio de la línea, o solo arco inferior). Decidir interacción con el
  grosor (1-12) y con resaltados altos/cortos.
- **Implementar:** nueva rama en `drawHighlightRect`, `LINE_THICKNESS`,
  `custom_drawers`, `STYLE_OPTIONS`, `THICKNESS_MENU_ORDER` si aplica;
  optimizar coste (Fix-8); documentar en README y REFERENCIA.

### Refactor-12 — Estilo `rectangle`: revisar requisito, modificarlo e implementar
**Funcionalidades necesarias:**
- **Identificación del requisito actual:** `paintBorder(x, y, w, h, thick)`
  (líneas 279-281) pinta un borde completo; el lado **superior queda encima
  del texto** y con grosor máximo invade la línea.
- **Redefinir el requisito:** p. ej. solo borde inferior + esquinas, o caja
  alineada a la línea de base sin tapa sobre el texto. Revisar el fallback de
  `paintBorder` cuando `bb.paintBorder` no existe.
- **Implementar:** actualizar la rama y la documentación; verificar con
  grosores extremos (1 y 12) y líneas de distintas alturas.

### Feat-13 — Nuevo estilo `parrafo` (marcador de párrafo)
**Funcionalidades necesarias:**
- Definir el requisito visual del marcador de párrafo (p. ej. barra vertical
  al inicio del resaltado, corchete, o recuadro del párrafo).
- Implementar siguiendo el checklist de §4.1 completo: `STYLE_OPTIONS`,
  `custom_drawers`, rama de dibujo, `LINE_THICKNESS`, `THICKNESS_MENU_ORDER`,
  con grosor ajustable (1-12).
- Añadir las entradas de documentación (README, REFERENCIA, ESPECIFICACIONES).

### Feat-14 — Nuevo estilo `parrafo_z` (variante de marcador de párrafo)
**Funcionalidades necesarias:**
- Definir la variante (p. ej. patrón en "z"/zig-zag de párrafo o marcador en
  ambas esquinas) y su relación con `parrafo`.
- Implementar con el mismo checklist completo de §4.1, con grosor ajustable, y
  documentar.

## 6. Comportamiento de referencia del código original de KOReader (master)

Fragmentos verificados que el patch debe imitar o no contradecir.

### 6.1 `drawHighlightRect` — drawers nativos

```lua
-- (firma real en master: _x/_y sin usar; rect ya en coords. de pantalla)
local x, y, w, h = rect.x, rect.y, rect.w, rect.h

-- height_pct se aplica SOLO a lighten/invert:
if drawer == "lighten" or drawer == "invert" then
    local pct = G_reader_settings:readSetting("highlight_height_pct")
    if pct ~= nil then
        h = math.floor(h * pct / 100)
        y = y + math.ceil((rect.h - h) / 2)
    end
end

-- underscore: usa Size.line.thick y gris → COLOR_GRAY_4
elseif drawer == "underscore" then
    if is_gray then color = Blitbuffer.COLOR_GRAY_4 end
    if Blitbuffer.isColor8(color) then
        bb:paintRect(x, y + h - 1, w, Size.line.thick, color)
    else
        bb:paintRectRGB32(x, y + h - 1, w, Size.line.thick,
            Screen.night_mode and color:invert() or color)
    end

-- strikeout: usa Size.line.medium
elseif drawer == "strikeout" then
    local line_y = y + math.floor(h / 2) + 1
    if self.ui.paging then line_y = line_y + 2 end
    -- paintRect / paintRectRGB32 con Size.line.medium en line_y
```

### 6.2 Bloque de marca de nota completo (a replicar en la rama custom, Fix-2)

```lua
if self.highlight.note_mark ~= nil and draw_note_mark ~= nil then
    if self.highlight.note_mark == "underline" then
        bb:paintRect(x, y + h - 1, w, Size.line.medium, Blitbuffer.COLOR_BLACK)
    else
        local note_mark_pos_x
        if self.ui.paging or
                (self.document:getVisiblePageCount() == 1) or -- one-page mode
                (x < Screen:getWidth() / 2) then -- page 1 in two-page mode
            note_mark_pos_x = self.note_mark_pos_x1
        else
            note_mark_pos_x = self.note_mark_pos_x2
        end
        if self.highlight.note_mark == "sideline" then
            if is_gray then
                bb:paintRect(note_mark_pos_x, y, self.note_mark_line_w, rect.h, Blitbuffer.COLOR_BLACK)
            else
                bb:paintRectRGB32(note_mark_pos_x, y, self.note_mark_line_w, rect.h,
                    Screen.night_mode and color:invert() or color)
            end
        elseif self.highlight.note_mark == "sidemark" then
            if draw_note_mark then
                self.note_mark_sign:paintTo(bb, note_mark_pos_x, y)
            end
        end
    end
end
```

### 6.3 Lista de estilos y ciclo

```lua
local highlight_style = {
    {_("Lighten"), "lighten"},
    {_("Underline"), "underscore"},
    {_("Strikethrough"), "strikeout"},
    {_("Invert"), "invert"},
}
function ReaderHighlight.getHighlightStyles() return highlight_style end
-- onCycleHighlightStyle: saved_drawer = highlight_style[next_style_num][2]
```

### 6.4 Guardado de estilo real (en `saveHighlight`)

```lua
drawer = self.selected_text.drawer or self.view.highlight.saved_drawer,
color = self.selected_text.color or self.view.highlight.saved_color,
```

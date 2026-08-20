# ToDo — Correcciones y objetivos del patch `2-highlight-styles.lua`

> Lista de problemas detectados, ordenados de **menor a mayor complejidad**, y
> los objetivos de desarrollo solicitados. Cada ítem se describe como un
> objetivo a realizar.
>
> **Prioridades:** `[ALTA]` · `[MEDIA]` · `[BAJA]` — **Dificultad:** complejidad
> estimada de implementación.
>
> Los números de línea del patch corresponden a la versión actual
> (487 líneas). La documentación de apoyo está en
> `REFERENCIA-TECNICA.md`, `ESPECIFICACIONES-TECNICAS.md` y
> `OB1_DEBUG_LOG.md`.
>
> **Convención de nombres:**
> - **Fix-N** (N = 1–10): bugs y correcciones puntuales.
> - **Refactor-N** (N = 11–12): revisión y reimplementación de estilos existentes.
> - **Feat-N** (N = 13–14): nuevos estilos.
> - **Ob1**: infraestructura de debug (independiente).
>
> En el código Lua, el canal de debug para Refactor-11 se mantiene como
> `t11` por compatibilidad con la infraestructura de Ob1.

---

## Dificultad BAJA — correcciones puntuales y robustez al arranque

### ~~Fix-1. Proteger el registro de estilos con `pcall`~~ `[ALTA]` — COMPLETADO
- **Problema:** Las líneas 100-112 llamaban a `ReaderHighlight.getHighlightStyles()` y recorrían el resultado con `ipairs` **sin ninguna guarda**. Si en el fork la función devuelve `nil` o una estructura distinta, el patch lanza un error en tiempo de carga y puede impedir que KOReader arranque. Era el único punto de arranque sin protección (el menú de Tools sí está envuelto en `pcall`).
- **Solución aplicada:** El registro se envuelve ahora en `pcall` con validación de tipo (`type(highlight_styles) == "table"`); ante fallo se loguea `logger.warn("[HighlightStyles] Could not register highlight styles: ...")` y el resto del patch sigue activo. `logger` se requiere al inicio del archivo y se eliminaron los `require("logger")` duplicados del bloque del menú. Verificado con un harness de stubs (nominal / `nil` / función ausente) y `luac -p`. Firma: `fix/t1-style-registration-pcall`.

### ~~Fix-2. Marca de nota (note_mark) incompleta en estilos custom~~ `[MEDIA]` — COMPLETADO
- **Problema:** El bloque de las líneas 233-237 solo dibuja la marca de nota cuando `note_mark == "underline"`. El `drawHighlightRect` original de KOReader también soporta **`sideline`** (línea lateral) y **`sidemark`** (símbolo), usando `note_mark_pos_x`/`note_mark_line_w`. Con los estilos custom, esas dos marcas simplemente desaparecen. Además el patch dibuja la marca en `color`, mientras el original la dibuja siempre en negro.
- **Solución aplicada:** Añadido `local Screen = require("device").screen` (línea 36) y `local is_gray` (línea 183). El bloque de 3 líneas (solo underline en color) se reemplazó por el bloque completo de ~48 líneas (líneas 284-331) con las 3 variantes: `underline` (COLOR_BLACK siempre), `sideline` (COLOR_BLACK en grayscale, color del highlight en RGB con night_mode invert), `sidemark` (`self.note_mark_sign:paintTo` solo en primera línea). Bloque con comentarios descriptivos explicando cada variante.

### Fix-3. El grosor del subrayado nativo apunta a la constante equivocada `[ALTA]`
- **Problema:** El envoltorio de las líneas 240-252 ajusta temporalmente `Size.line.medium` para aplicar el grosor al estilo `underscore`. En el KOReader actual (master) el drawer `underscore` dibuja con **`Size.line.thick`** (`scaleBySize(1.5)`), no `Size.line.medium` (`scaleBySize(1)`); por tanto el ajuste **no tiene ningún efecto** en master. En el fork donde se desarrolló puede que usara `Size.line.medium`, pero contra master queda roto en silencio. Además, el `medium` alterado sí afecta a otras cosas (p. ej. la marca de nota).
- **Objetivo:** Detectar qué constante usa realmente el drawer `underscore` del fork instalado (revisar `frontend/ui/size.lua` y el `drawHighlightRect` local) y ajustar **esa** constante (o ambas) dentro del `pcall`, restaurándola siempre.

### Fix-4. El estilo elegido por resaltado (`selected_text.drawer`) no se refleja en el popup `[MEDIA]`
- **Problema:** El hook de `saveHighlight` (líneas 310-319) lee únicamente `self.view.highlight.saved_drawer`. En master, `saveHighlight` usa `self.selected_text.drawer or self.view.highlight.saved_drawer`: si el usuario eligió un estilo puntual desde el selector de aviso (al crear el resaltado), `saved_drawer` no cambió y el popup de grosor se ofrece para el estilo equivocado.
- **Objetivo:** En el hook, derivar el drawer como `self.selected_text.drawer or self.view.highlight.saved_drawer` (misma prioridad que master) y persistir ese valor.

### Fix-5. El popup puede abrirse sin que se haya creado ningún resaltado `[BAJA]`
- **Problema:** El hook de `saveHighlight` dispara el popup aunque `orig_saveHighlight` no haya creado nada (en master, `saveHighlight` retorna `nil` si no hay `selected_text.pos0`). El popup aparece "de la nada" en un intento de resaltado fallido.
- **Objetivo:** Solo llamar a `persistDrawer`/`maybeOfferThicknessPicker` si el resultado del original no es `nil`.

### Fix-6. Posible doble popup en PDF al guardar `[BAJA]`
- **Problema:** Al resaltar en un PDF, `saveHighlight` llama internamente a `writePdfAnnotation("save", item)`, que a su vez está hookeada (líneas 321-331). Si `item.drawer` (el del resaltado puntual) difiere de `saved_drawer`, se pueden encadenar **dos popups seguidos** (uno por cada hook).
- **Objetivo:** Deduplicar: p. ej. que el hook de `writePdfAnnotation` no ofrezca el popup si acaba de dispararse desde `saveHighlight`, o centralizar el disparo en un único punto con guarda de "popup pendiente".

### Fix-7. Verificar coordenadas `_x`, `_y` (rect en coords. de pantalla vs. de página) `[ALTA]`
- **Problema:** El patch dibuja usando `rect.x/rect.y` y **ignora** `_x`/`_y` (línea 122). En master esto es correcto: `rect` llega ya transformado a coordenadas de pantalla y el original también ignora `x, y`. Pero en versiones antiguas de KOReader el original **sumaba** `x, y` a `rect` (offsets de margen); en ese caso el patch dibujaría todo desplazado. Como el patch fue desarrollado contra un fork, hay que confirmar qué hace el fork.
- **Objetivo:** Comparar con el `drawHighlightRect` del fork instalado: si el original usa `x + px, y + py`, añadir esos offsets en el closure `paint` (línea 131). Documentar la conclusión en el README/ESPECIFICACIONES.

---

## Dificultad MEDIA — rendimiento, persistencia e integración

### Fix-8. Rendimiento: bucles por píxel en wavy/squiggly/zigzag/circle `[MEDIA]`
- **Problema:** wavy/squiggly/zigzag recorren cada columna del resaltado (`for i = 0, w - 1`) y circle añade pasos + interpolación (líneas 150-231). En un resaltado ancho (centenares de px) y con muchas notas por página, son decenas de miles de llamadas FFI de pintado en Lua en cada repintado → lentitud perceptible en e-ink.
- **Objetivo:** Optimizar sin cambiar la estética: precomputar la onda, reducir `steps` en circle, o reemplazar los bucles por primitivas de `Blitbuffer` (p. ej. tramos rectos por línea). Medir el impacto con un resaltado a ancho de página.

### Fix-9. Los estilos custom no sobreviven a un round-trip en PDF `[MEDIA]`
- **Problema:** Al escribir en el PDF, KOReader mapea el drawer a un tipo de anotación estándar (`ANNOT_TYPE_DRAWER`: highlight/underline/strikeout). Al recargar, el estilo custom se pierde (vuelve a lighten/underscore/strikeout); el drawer solo queda en los docsettings de KOReader.
- **Objetivo:** Verificar el comportamiento real en el fork y decidir una estrategia (p. ej. preservar el estilo en la nota/metadata del resaltado, o aceptar la limitación y documentarla).

### Fix-10. Coherencia con `onCycleHighlightStyle` y el estilo global `[BAJA]`
- **Problema:** El ciclo de estilos (`onCycleHighlightStyle`) recorre `highlight_style` por índice asumiendo 4 entradas; al añadir estilos, ahora cicla por todos. Además KOReader persiste un estilo global en `highlight_drawing_style`, mientras el patch persiste el último usado en `highlight_drawer`; pueden quedar incoherentes tras un reinicio.
- **Objetivo:** Decidir cómo integran los nuevos estilos el ciclo y el estilo global, y unificar la lectura/persistencia para que tras reiniciar el estilo se conserve.

---

## Dificultad ALTA — objetivos de desarrollo `[ALTA]`

> Los 4 objetivos siguientes son los solicitados y tienen **prioridad alta**.
> Para implementar un estilo nuevo hay que tocar **todos** los puntos del
> checklist de `REFERENCIA-TECNICA.md` §4.1 (STYLE_OPTIONS, custom_drawers,
> rama de dibujo en `drawHighlightRect`, LINE_THICKNESS, THICKNESS_MENU_ORDER),
> manteniendo los guards de compatibilidad.

### Refactor-11. Estilo `circle` → `rounded_box`: revisar requisito, modificarlo e implementarlo
- **Contexto/identificación del requisito actual:** `circle` dibuja una elipse inscrita en el rectángulo completo del resaltado (`cx, cy` = centro de `x,y,w,h`, líneas 205-226), es decir abarca **todo el alto de línea** y puede tapar el texto; además el coste de dibujo es el peor de todos (pasos + interpolación).
- **Objetivo:** 1) Analizar el comportamiento actual (qué se ve, cuándo falla: resaltados altos, cortos, multi-línea). 2) Redefinir el requisito (p. ej. circunferencia pequeña al inicio/fin de línea, tamaño relativo al cuerpo de texto, o clip al área visible). 3) Implementar el nuevo requisito y actualizar la documentación (README, REFERENCIA-TECNICA).
- **Nota:** El canal de debug en el código se denomina `t11` por compatibilidad con la infraestructura de Ob1.

### Refactor-12. Estilo `rectangle`: revisar requisito, modificarlo e implementarlo
- **Contexto/identificación del requisito actual:** `rectangle` pinta un borde completo (`paintBorder`, líneas 228-231) sobre el rectángulo completo; el borde **superior cae encima del texto** y con grosor máximo (12) invade el cuerpo de la línea. Depende del fallback de `paintBorder` (4 rectángulos) cuando `bb.paintBorder` no existe.
- **Objetivo:** 1) Analizar el comportamiento actual y los casos límite (grosor alto, altura de línea pequeña). 2) Redefinir el requisito (p. ej. solo borde inferior + esquinas, margen superior sobre el texto, o caja alineada a la línea de base). 3) Implementarlo y actualizar la documentación.

### Feat-13. Nuevo estilo `parrafo` (marcador de párrafo)
- **Objetivo:** Definir el requisito visual (qué es "subrayado de párrafo": p. ej. barra vertical al inicio, corchete, o recuadro del párrafo), implementarlo como estilo custom con grosor ajustable (entrada en `STYLE_OPTIONS` con `thickness_key`, rama en `drawHighlightRect`, `LINE_THICKNESS`, `THICKNESS_MENU_ORDER` y `custom_drawers`) y documentar el resultado.

### Feat-14. Nuevo estilo `parrafo_z` (variante del marcador de párrafo)
- **Objetivo:** Definir la variante (p. ej. patrón en forma de "z"/zig-zag de párrafo, o marcador en ambas esquinas), implementarla como estilo custom con grosor ajustable siguiendo el mismo checklist que Feat-13, y documentar el resultado.

---

## Criterios de verificación comunes

- No existe test harness: validar copiando el patch a `koreader/patches/`,
  reiniciando KOReader y probando en el dispositivo (dibujado de cada estilo,
  grosor 1-12, persistencia tras reinicio, marcas de nota, subrayado nativo).
- Revisar el log de KOReader (el patch loguea bajo `[HighlightStyles]`).
- Tras cada cambio, confirmar que el arranque no falla (los `pcall` y guards
  deben seguir cubriendo los puntos frágiles).

---

## Ob1. Log de depuración por canales (independiente) `[ALTA]` — EN PROGRESO
- **Contexto/razón:** Objetivo **independiente** de los demás, para depurarlos
  a todos. Refactor-11 necesita medir la geometría real que dibuja el patch
  (rectángulos pintados) para corregir el offset/separación del `rounded_box`;
  sin un log no se puede contrastar contra capturas de pantalla. Ob1
  proporciona esa medición por canales para cualquier objetivo.
- **Objetivo:** Infraestructura de log a un archivo dedicado
  (`<data_dir>/hs-debug.log`), organizada por canales y deshabilitable, más la
  instrumentación del canal `draw` (los estilos Fix-1 a Fix-10 ya presentes en kmain)
  que vuelca lo que realmente se pinta.
- **Estado:** Implementado en la rama `feat/ob1-debug-log` (infraestructura +
  canal `draw` + documentación + skill de opencode `hs-debug` para
  automatizar el proceso de debug). Pendiente: verificación en el dispositivo;
  después continuar el objetivo Refactor-11 (el canal `t11` se añadirá en la rama de
  Refactor-11 al absorber Ob1).
- **Documentación:** `OB1_DEBUG_LOG.md`. Formato parseable:
  `[HS-DEBUG][<canal>] <mensaje>` con serializadores `rect{...}`/`border{...}`.
- **Deshabilitado:** `DEBUG.enabled = false` en el patch, o
  `highlight_styles_debug = false` en `settings.reader.lua`.

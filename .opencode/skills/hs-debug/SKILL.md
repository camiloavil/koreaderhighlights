---
name: hs-debug
description: Parse, render and pixel-diff the KOReader patch dev log (devlogs/, Ob1). Use when debugging or implementing the highlight-style objectives (T11, T12, ...): parse the log into the exact drawing program, render the expected geometry as an image, diff it against a screenshot, and propose a fix. Triggers: "devlogs", "Ob1", depurar/implementar estilos de resaltado, diff por píxel, test.png, comparar geometría con captura.
---

# hs-debug — depurar los objetivos del patch con el log por canales (Ob1)

El módulo `2-devlogs.lua` (infraestructura de log) y el patch
`2-highlight-styles.lua` escriben exactamente lo que pinta en
`<data_dir>/devlogs/<channel>.log` (objetivo Ob1, ver `docs/feat-ob1-debug-log.md`). Este
skill convierte ese log en el "programa de dibujo" esperado y lo contrasta
con una captura de pantalla real para diagnosticar y corregir los objetivos
del patch (T11, T12, ...).

El canal `draw` registra: entrada `style=<estilo> color=<color> rect{...}`,
cada pintado real como `rect{x,y,w,h}`, y `bb.paintBorder` nativo como
`border{x,y,w,h,thick}`. Los objetivos futuros instrumentan sus propios
canales (p. ej. `t11`) con el mismo formato.

## Invocación

Todo Python va con `uv`. Ejecutar desde la raíz del repo:

```sh
uv run .opencode/skills/hs-debug/scripts/hs_debug.py <subcomando> ...
```

El script es un *uv script* (metadatos PEP 723, stdlib puro, sin descargas).

## Ubicación del log

| Entorno     | Ruta típica                                |
|-------------|--------------------------------------------|
| Escritorio  | `~/.config/koreader/devlogs/<channel>.log` |
| Dispositivo | `<koreader_dir>/devlogs/<channel>.log` (`$KO_HOME` si está definido) |

`data_dir = DataStorage:getDataDir()`. Los archivos se abren en modo append
y hacen `flush()` por línea, así que **están al día mientras KOReader corre**;
para empezar de cero, borrar el directorio `devlogs/` antes de reproducir.

## Flujo de trabajo

1. **Reproducción mínima**: borrar `devlogs/`, hacer **una** selección con
   el estilo del objetivo y (si aplica) capturar la pantalla. Los estilos por
   píxel generan cientos de líneas por resaltado; una sola selección basta.
2. **Ingesta**: `summary <log>` → canales, estilos, colores, nº de bloques.
   Ignorar los repintados duplicados (bloques idénticos); usar `--block last`.
3. **Render esperado**: `render <log> <out.png> --block last --style <s>
   --canvas <WxH>` (el canvas debe coincidir con el tamaño de la captura).
4. **Diff por píxel**: `diff <out.png> <captura.png>` → cobertura de trazos
   (con mejor desplazamiento), bbox, celdas 4×4 para localizar huecos, y
   overlay opcional.
5. **Diagnóstico**: 
   - Cobertura ~100 % con offset 0 → geometría correcta.
   - Cobertura alta solo con un desplazamiento (dx,dy) → bug de posición/offset
     (el caso T11).
   - Cobertura baja con huecos localizados → trazos que no se pintan (gap de
     separación, hipótesis T11) o error de forma.
   - Red sobre texto/espacio en el overlay = donde el log esperaba trazo y no
     está pintado.
6. **Fix**: cambiar el patch, repetir (harness local si aplica, luego repro +
   diff). La cobertura debe tender a 100 % con offset 0.

## Captura de pantalla (Hyprland)

`omarchy capture screenshot` es interactivo (slurp/clipboard/editor) — para
automatizar usar `grim` directamente:

```sh
# 1. Geometría de la ventana (clase koreader; ajustar el filtro si difiere)
hyprctl clients -j | jq -r '.[] | select(.class == "koreader")
  | "\(.at[0]),\(.at[1]) \(.size[0])x\(.size[1]) \(.monitor)"'

# 2. Capturar esa región (coords lógicas; grim maneja el scale)
grim -o <monitor> -g "<x>,<y> <w>x<h>" /tmp/opencode/actual.png
```

- La ventana debe estar **visible y sin tapar** (grim captura el compositor,
  no contenido oculto).
- Las coordenadas del log son 1:1 con el contenido de la ventana; el borde/
  sombra de Hyprland añade 1-2 px → `diff --search` lo absorbe.
- El tamaño de la captura (`identify`/`magick identify actual.png`) es el
  `--canvas` para el render.

## Referencia de subcomandos

```sh
summary <log> [--channel c] [--style s]
render  <log> <out.png> [--channel c] [--style s] [--block last|all|N]
        [--canvas WxH] [--color r,g,b]
diff    <a.png> <b.png> [--search N] [--tolerance T] [--out overlay.png]
```

- `summary`: líneas por canal; por estilo: nº de bloques, tamaño de bloque
  (min/med/max), rects únicos, bordes.
- `render`: reconstruye el bloque elegido (default `last`) sobre fondo blanco;
  `border{...}` se expande a sus 4 rectángulos; color desde `color=...`
  (`ColorRGB32(r,g,b,a)`, `0xRRGGBB` o entero). Sin `--canvas`, el canvas es
  el extento exacto de lo pintado.
- `diff`: métrica principal = **cobertura de los trazos esperados** sobre la
  captura (píxel de `a` no blanco que encuentra su color en `b` con el
  desplazamiento aplicado); reporta mejor `(dx,dy)` dentro de `--search`,
  celdas 4×4 de cobertura y diff bruto con offset 0. `--out` escribe un PNG
  con los trazos esperados que NO matchean en rojo (para `img2txt`).

## Formato del log (resumen)

```
^\[(\w+)\] (.*)$
rect{x=<x>,y=<y>,w=<w>,h=<h>}       border{x=<x>,y=<y>,w=<w>,h=<h>,thick=<t>}
style=<estilo> color=<color> rect{...}   # línea de entrada de un bloque
```

Un bloque = la línea de entrada + los `rect{...}`/`border{...}` siguientes
hasta la próxima entrada. Los repintados de la misma página generan bloques
idénticos (usar `--block last`).

## Consejos

- El patch `2-devlogs.lua` debe estar cargado para que el logging funcione;
  si no está en `koreader/patches/`, no hay logs.
- Al añadir un canal nuevo (p. ej. `t11`): llamar a
  `devlogs.registerChannel("t11")` y loguear `devlogs.debug("t11", ...)`; el mismo flujo aplica.
- Verificación local del script: `uv run ... summary <log>` y
  `uv run ... render ... --block last --style wavy` sobre el log real; probar
  `diff` contra sí mismo (debe dar cobertura 100 %, offset 0).

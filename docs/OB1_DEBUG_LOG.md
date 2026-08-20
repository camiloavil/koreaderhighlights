# OB1 — Log de depuración por canales

> Objetivo **independiente** para depurar los demás objetivos del patch
> (`2-highlight-styles.lua`, p. ej. Refactor-11, Refactor-12, ...). Añade una infraestructura
> de log que escribe en un archivo dedicado, organizada por **canales** (un
> canal por objetivo).
>
> Rama: `feat/ob1-debug-log` (basada en `kmain`). Estado: **EN PROGRESO**
> (pendiente de verificación en el dispositivo).

---

## Por qué existe

El objetivo Refactor-11 (y los futuros Refactor-12, Feat-13, Feat-14) necesita medir la **geometría
real** que dibuja el patch para poder contrastarla contra capturas de
pantalla. Sin un log, solo se puede observar el resultado visual y deducir;
con el log se obtiene el "programa de dibujo" exacto (qué rectángulos se
pintaron, en qué orden y con qué tamaño) directamente desde el código en
ejecución. Ob1 es la pieza que habilita esa medición para **cualquier**
objetivo: cada objetivo instrumenta su propio canal.

## Ubicación del log

- El módulo `logger` de KOReader escribe por `io.write` (stdout). El launcher
  de la plataforma redirige ese stdout a `crash.log` dentro del directorio de
  KOReader (`./reader.lua "$@" >>crash.log 2>&1`), truncado a 500 KB por
  arranque. En escritorio, el stdout va a la terminal.
- El log de depuración del patch es un **archivo dedicado** y no se mezcla con
  `crash.log`:

  ```
  <data_dir>/hs-debug.log
  ```

  donde `data_dir = DataStorage:getDataDir()`:

  | Entorno   | Ruta típica                                        |
  |-----------|----------------------------------------------------|
  | Dispositivo | directorio de instalación de KOReader (o `$KO_HOME` si está definido) |
  | Escritorio | `~/.config/koreader` (Linux) o `.` según plataforma |

  El archivo se abre en modo *append*; para empezar de cero hay que borrarlo
  (o el log acumula toda la sesión).

## Cómo funciona

El bloque `DEBUG` está en la cabecera del patch, junto al `require` de
`logger`:

| Campo      | Descripción                                                                 |
|------------|-----------------------------------------------------------------------------|
| `enabled`  | Interruptor maestro. `true` en desarrollo; a `false` apaga todo.            |
| `channels` | Mapa canal → bool. `draw` instrumenta `drawHighlightRect`.                  |
| `file`     | Ruta del archivo (`<data_dir>/hs-debug.log` por defecto).                   |

`debugLog(channel, ...)` escribe una línea `[HS-DEBUG][<canal>] <mensaje>` y
hace `flush()` tras cada línea:

- Acepta **valores o thunks** (funciones). Lo costoso se pasa como
  `function() ... end` y solo se evalúa si el canal está activo: en Lua los
  argumentos de una llamada siempre se evalúan, así que con thunks no hay
  coste cuando el log está apagado.
- Si el canal está apagado o el archivo no se pudo abrir, no hace nada.

### Serializadores (formato estable y parseable)

```
rect{x=<x>,y=<y>,w=<w>,h=<h>}
border{x=<x>,y=<y>,w=<w>,h=<h>,thick=<t>}
```

## Cómo deshabilitarlo

1. `DEBUG.enabled = false` en el archivo (cambio en código), **o**
2. `highlight_styles_debug = false` en `settings.reader.lua` (sin tocar
   código). El patch lo lee al cargar: si es `false` ni siquiera abre el
   archivo y `debugLog` retorna de inmediato.

## Canal `draw` (estilos existentes Fix-1 a Fix-10)

Instrumenta `ReaderView.drawHighlightRect`:

- **Entrada** del estilo custom: registra el estilo, el color y el rectángulo
  del resaltado:
  ```
  [HS-DEBUG][draw] style=wavy color=0 rect{x=16,y=245,w=340,h=30}
  ```
- **Cada pintado real** (`paint`): registra el rectángulo que realmente se
  manda a `paintRect`/`paintRectRGB32`:
  ```
  [HS-DEBUG][draw] rect{x=16,y=260,w=1,h=2}
  ```
- **`paintBorder` nativo**: si el blitbuffer lo soporta, se registra un solo
  `border{...}` en lugar de los cuatro rectángulos que dibujaría el fallback:
  ```
  [HS-DEBUG][draw] border{x=10,y=10,w=200,h=60,thick=2}
  ```

Solo se registra **lo que realmente se pinta**, para poder comparar la
geometría contra capturas de pantalla sin ambigüedad.

> **Volumen:** los estilos por píxel (wavy, squiggly, zigzag, circle) generan
> una línea por columna/píxel; con un resaltado de 340 px son ~340-800 líneas
> por repintado. Para probar conviene una **reproducción mínima** (una sola
> selección) y borrar el log antes de cada prueba.

## Formato (para automatización)

Cada línea tiene el formato:

```
[HS-DEBUG][<canal>] <mensaje>
```

Parseable con `^\[HS-DEBUG\]\[(\w+)\] (.*)$`. El mensaje es una secuencia de
tokens separados por espacios: `clave=valor` y serializadores `tipo{...}`.
La automatización de ese proceso (parsear el log → regenerar la geometría
esperada → renderizar → diff por píxel contra la captura → proponer el fix)
está implementada en el skill de opencode **`hs-debug`**
(`.opencode/skills/hs-debug/`, script `scripts/hs_debug.py`, invocado con
`uv run`).

## Añadir un canal nuevo (futuro objetivo, p. ej. `t11`)

1. Añadir la clave al mapa `DEBUG.channels` (p. ej. `t11 = true`).
2. Llamar a `debugLog("t11", ...)` desde los puntos del código del objetivo.
3. Documentar el canal en este archivo.

El canal `t11` (instrumentar `flushRoundedRects`/`drawChainOutline`) se
añadirá en la rama del objetivo Refactor-11 cuando esta absorba Ob1.

## Verificación

- `stylua --check 2-highlight-styles.lua` (config en `stylua.toml`).
- `luac -p 2-highlight-styles.lua` y
  `lua5.1 -e "assert(loadfile('2-highlight-styles.lua'))"`.
- Harness de stubs de un solo uso en `/tmp/opencode/test_ob1.lua` (no se
  commitea), que dispara cada estilo y valida el formato de las líneas
  `[HS-DEBUG][draw] ...`.
- Skill `hs-debug` (`.opencode/skills/hs-debug/`):
  `uv run .../hs_debug.py summary|render|diff` sobre un log real reproduce la
  geometría esperada y la contrasta con una captura (ver `SKILL.md`).
- **En dispositivo:** copiar el patch a `koreader/patches/`, reiniciar,
  reproducir un resaltado y revisar `<data_dir>/hs-debug.log`.

## Historial de la rama

```
style: aplicar formato stylua mediante stylua.toml de nivel de repositorio
feat:  añadir infraestructura de log de depuración por canales (Ob1)
feat:  instrumentar el dibujado de estilos existentes en el canal draw (Ob1)
docs:  documentar el objetivo Ob1 (log de depuración por canales)
docs:  mencionar el log de depuración Ob1 en el README
feat:  añadir skill hs-debug para depurar objetivos del patch (Ob1)
chore: ignorar __pycache__ y retirar el .pyc accidental del skill hs-debug
```

# feat-ob1-debug-log — Log de depuración por canales

> Objetivo **independiente** para depurar los demás objetivos del patch
> (`2-highlight-styles.lua`, p. ej. T11, T12, ...). Añade una infraestructura
> de log que escribe en archivos dedicados, organizada por **canales** (un
> canal por objetivo, un archivo por canal).
>
> Rama: `feat/ob1-debug-log` (basada en `kmain`). Estado: **EN PROGRESO**
> (pendiente de verificación en el dispositivo).

---

## Por qué existe

El objetivo T11 (y los futuros T12, T13, T14) necesita medir la **geometría
real** que dibuja el patch para poder contrastarla contra capturas de
pantalla. Sin un log, solo se puede observar el resultado visual y deducir;
con el log se obtiene el "programa de dibujo" exacto (qué rectángulos se
pintaron, en qué orden y con qué tamaño) directamente desde el código en
ejecución. Ob1 es la pieza que habilita esa medición para **cualquier**
objetivo: cada objetivo instrumenta su propio canal.

## Arquitectura: `2-devlogs.lua`

La infraestructura de log vive en un módulo independiente `2-devlogs.lua`,
separado del patch principal `2-highlight-styles.lua`. Esto permite que
otros patches y plugins reutilicen el sistema de log sin dependencias.

### Por qué `2-devlogs.lua`

KOReader carga patches por tiers de prioridad (`userpatch.lua`):

| Prioridad | Tier | Cuándo carga |
|---|---|---|
| `0` | `early_once` | Una vez tras actualización |
| `1` | `early` | Siempre, antes de UIManager |
| `2` | `late` | Siempre, después de UIManager |
| `3-7` | Reservado | **Nunca se ejecuta** |

Dentro de un tier, los archivos se ordenan con natsort: `2-devlogs.lua`
sortea antes que `2-highlight-styles.lua` (d < h). Esto garantiza que la
infraestructura de log esté disponible cuando se carga el patch principal.

### API del módulo

`2-devlogs.lua` se expone vía `package.loaded["2-devlogs"]`:

```lua
local devlogs = require("2-devlogs")

-- Registro de canales (cada patch registra el suyo)
devlogs.registerChannel("my_channel")

-- Funciones de nivel (4 niveles)
devlogs.debug(channel, ...)  -- escribe [DEBUG] ...
devlogs.info(channel, ...)   -- escribe [INFO] ...
devlogs.warn(channel, ...)   -- escribe [WARN] ...
devlogs.error(channel, ...)  -- escribe [ERROR] ...

-- Serializadores
devlogs.debugRect(x, y, w, h)  -- serializa "rect{x=...,y=...,w=...,h=...}"
devlogs.debugBorder(x, y, w, h, thick) -- serializa "border{x=...,y=...,w=...,h=...,thick=...}"
```

El patch principal desempaqueta así:

```lua
local devlogs = require("2-devlogs")
local debug = devlogs.debug
local debugRect = devlogs.debugRect
local debugBorder = devlogs.debugBorder

devlogs.registerChannel("draw")
```

### Registro en `package.loaded`

KOReader ejecuta patches con `dofile()`, no con `require()`. Para que el
segundo patch pueda acceder al primero, `2-devlogs.lua` registra
manualmente en `package.loaded`:

```lua
package.loaded["2-devlogs"] = {
  registerChannel = registerChannel,
  debug = debug,
  info = info,
  warn = warn,
  error = error,
  debugRect = debugRect,
  debugBorder = debugBorder,
}
```

## Instalación

Copiar ambos archivos a `koreader/patches/` (o ejecutar `./bin/install-patches.sh`):

```
koreader/patches/
  2-devlogs.lua            ← infraestructura de log (carga primero)
  2-highlight-styles.lua   ← estilos de resaltado (carga después)
```

Crear la carpeta `patches` si no existe, luego reiniciar KOReader.

## Ubicación de los logs

Cada canal escribe en su propio archivo bajo `<data_dir>/devlogs/`:

```
<data_dir>/devlogs/
  draw.log    ← canal draw (estilos de resaltado)
  t11.log     ← canal t11 (futuro)
  ...
```

donde `data_dir = DataStorage:getDataDir()`:

| Entorno   | Ruta típica                                        |
|-----------|----------------------------------------------------|
| Dispositivo | directorio de instalación de KOReader (o `$KO_HOME` si está definido) |
| Escritorio | `~/.config/koreader` (Linux) o `.` según plataforma |

El directorio se crea automáticamente al cargar el módulo. Los archivos
se abren en modo *append*; para empezar de cero hay que borrarlos.

## Cómo funciona

Cada patch registra sus canales con `registerChannel()` al cargar:

| Campo      | Descripción                                                                 |
|------------|-----------------------------------------------------------------------------|
| `channels` | Mapa canal → bool. Se llena dinámicamente vía `registerChannel()`.          |
| `dir`      | Directorio base (`<data_dir>/devlogs/`).                                    |

Si el parche está cargado, el logging está activo. No hay interruptor
maestro — para deshabilitarlo, simplemente no cargar `2-devlogs.lua`.

### Funciones de nivel

Cada función escribe una línea con el formato `[<NIVEL>] <mensaje>`:

| Función | Nivel | Ejemplo de salida |
|---|---|---|
| `debug(ch, ...)` | DEBUG | `[DEBUG] style=wavy color=0 rect{x=16,y=245,w=340,h=30}` |
| `info(ch, ...)` | INFO | `[INFO] thickness menu registered` |
| `warn(ch, ...)` | WARN | `[WARN] self.menu not available` |
| `error(ch, ...)` | ERROR | `[ERROR] could not register styles` |

- Aceptan **valores o thunks** (funciones). Lo costoso se pasa como
  `function() ... end` y solo se evalúa si el canal está activo.
- Si el canal no está registrado vía `registerChannel()`, no hace nada.

### Serializadores (formato estable y parseable)

```
rect{x=<x>,y=<y>,w=<w>,h=<h>}
border{x=<x>,y=<y>,w=<w>,h=<h>,thick=<t>}
```

## Canal `draw` (estilos existentes T1-T10)

Instrumenta `ReaderView.drawHighlightRect` en `2-highlight-styles.lua`:

- **Entrada** del estilo custom: registra el estilo, el color y el rectángulo
  del resaltado:
  ```
  [DEBUG] style=wavy color=0 rect{x=16,y=245,w=340,h=30}
  ```
- **Cada pintado real** (`paint`): registra el rectángulo que realmente se
  manda a `paintRect`/`paintRectRGB32`:
  ```
  [DEBUG] rect{x=16,y=260,w=1,h=2}
  ```
- **`paintBorder` nativo**: si el blitbuffer lo soporta, se registra un solo
  `border{...}` en lugar de los cuatro rectángulos que dibujaría el fallback:
  ```
  [DEBUG] border{x=10,y=10,w=200,h=60,thick=2}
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
[<NIVEL>] <mensaje>
```

Parseable con `^\[(\w+)\] (.*)$`. El mensaje es una secuencia de
tokens separados por espacios: `clave=valor` y serializadores `tipo{...}`.
La automatización de ese proceso (parsear el log → regenerar la geometría
esperada → renderizar → diff por píxel contra la captura → proponer el fix)
está implementada en el skill de opencode **`hs-debug`**
(`.opencode/skills/hs-debug/`, script `scripts/hs_debug.py`, invocado con
`uv run`).

## Añadir un canal nuevo (futuro objetivo, p. ej. `t11`)

1. Llamar a `devlogs.registerChannel("t11")` al inicio del patch.
2. Llamar a `devlogs.debug("t11", ...)` desde los puntos del código del objetivo.
3. Documentar el canal en este archivo.

El canal `t11` (instrumentar `flushRoundedRects`/`drawChainOutline`) se
añadirá en la rama del objetivo T11 cuando esta absorba Ob1.

## Verificación

- `luac -p 2-devlogs.lua && luac -p 2-highlight-styles.lua`
- `stylua --check 2-devlogs.lua && stylua --check 2-highlight-styles.lua`
- Harness de stubs de un solo uso en `/tmp/opencode/test_ob1.lua` (no se
  commitea), que dispara cada estilo y valida el formato de las líneas
  `[DEBUG] ...`.
- Skill `hs-debug` (`.opencode/skills/hs-debug/`):
  `uv run .../hs_debug.py summary|render|diff` sobre un log real reproduce la
  geometría esperada y la contrasta con una captura (ver `SKILL.md`).
- **En dispositivo:** ejecutar `./bin/install-patches.sh`, reiniciar,
  reproducir un resaltado y revisar `<data_dir>/devlogs/draw.log`.

## Historial de la rama

```
style: aplicar formato stylua mediante stylua.toml de nivel de repositorio
feat:  añadir infraestructura de log de depuración por canales (Ob1)
feat:  instrumentar el dibujado de estilos existentes en el canal draw (Ob1)
docs:  documentar el objetivo Ob1 (log de depuración por canales)
docs:  mencionar el log de depuración Ob1 en el README
feat:  añadir skill hs-debug para depurar objetivos del patch (Ob1)
chore: ignorar __pycache__ y retirar el .pyc accidental del skill hs-debug
feat:  rediseñar 2-debug.lua → 2-devlogs.lua con logs por canal y niveles
```

---

## Plan de mejoras futuras

| # | Mejora | Complejidad | Descripción |
|---|---|---|---|
| 1 | `diff --json` | Baja | Reporte estructurado (cobertura, offset, bbox, celdas) consumible por scripts |
| 2 | Canvas inferido del PNG | Baja | En `diff`, leer dimensiones de la captura automáticamente |
| 3 | `window-geo` automatizado | Media | Subcomando del script Python que ejecute `hyprctl clients -j` |
| 4 | Modo compacto | Media | Agrupar píxeles contiguos del mismo color en un solo rect por fila |
| 5 | Bloques por evento | Media | Línea `#BLOCK <id>` al log para identificar bloques específicos |
| 6 | Tests end-to-end | Alta | Harness Lua + script Python que orquesta fixture → render → diff → assert |

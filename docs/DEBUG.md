# Guía de depuración

Flujo completo para depurar y corregir los objetivos del patch de estilos de
resaltado (T11, T12, ...) usando el log por canales (Ob1) y el skill
`hs-debug`.

---

## Prerrequisitos

| Herramienta | Uso | Instalación |
|---|---|---|
| KOReader | Reader donde se ejecuta el patch | Binario en `/usr/bin/koreader` |
| `grim` | Captura de pantalla (Hyprland) | `pacman -S grim` |
| `jq` | Parsear geometría de ventanas | `pacman -S jq` |
| `uv` | Ejecutar scripts Python | `pacman -S uv` |
| `stylua` | Formateo de Lua | `~/.local/share/nvim/mason/bin/stylua` |

---

## 1. Instalar patches

El script `bin/install-patches.sh` gestiona todo el ciclo:

```sh
./bin/install-patches.sh
```

### Qué hace el script

```
Inicio
  ├─ ¿KOReader corriendo? → Sí → pkill koreader → espera 1s
  │                    └─ No → continuar
  ├─ Copiar *.lua del repo a ~/.config/koreader/patches/
  │   ├─ Archivos nuevos: mostrar "+ nombre (new)"
  │   └─ Archivos existentes: mostrar "~ nombre (replaced)"
  ├─ ¿Limpiar huérfanos? [y/N]
  │   (archivos en patches/ que no están en el repo)
  └─ "Done. Restart KOReader to load the patches."
      └─ ¿Abrir KOReader? [Y/n]
           ├─ Y → ejecutar koreader (foreground, ver logs)
           └─ n → salir
```

### Detalles importantes

- **Cierre automático:** Si KOReader está ejecutándose, el script lo cierra
  silenciosamente antes de instalar. Esto asegura que los patches se carguen
  correctamente al reiniciar.
- **Lanzamiento con logs:** Al responder `Y`, KOReader se ejecuta en foreground
  y puedes ver todos los logs en la consola (incluyendo la carga de patches).
- **Orphan cleanup:** Si tienes archivos `.lua` en `patches/` que no están en
  el repo, el script te pregunta si eliminarlos.

---

## 2. Reproducir el problema

1. **Borrar logs anteriores** (para empezar limpio):
   ```sh
   rm -rf ~/.config/koreader/devlogs/
   ```

2. **Abrir KOReader** (si no está abierto):
   ```sh
   ./bin/install-patches.sh
   # Responder Y a "Open KOReader now?"
   ```

3. **Hacer UNA selección** con el estilo que quieres depurar (wavy, squiggly,
   etc.). Los estilos por píxel generan cientos de líneas; una sola selección
   basta.

4. **Capturar pantalla** (ver paso 3).

5. **Cerrar KOReader** (Ctrl+Q o desde el menú).

---

## 3. Capturar pantalla

### Opción automática (Hyprland)

```sh
# 1. Obtener geometría de la ventana de KOReader
eval "$(hyprctl clients -j | jq -r '.[] | select(.class == "koreader")
  | "KOREADER_X=\(.at[0]); KOREADER_Y=\(.at[1]);
    KOREADER_W=\(.size[0]); KOREADER_H=\(.size[1]);
    KOREADER_MONITOR=\(.monitor)"')"

# 2. Capturar la región
grim -o "$KOREADER_MONITOR" \
  -g "$KOREADER_X,$KOREADER_Y ${KOREADER_W}x${KOREADER_H}" \
  /tmp/opencode/actual.png
```

### Opción manual

1. Abrir `omarchy capture screenshot` (slurp/clipboard/editor).
2. Seleccionar la ventana de KOReader.
3. Guardar como `/tmp/opencode/actual.png`.

### Notas

- La ventana debe estar **visible y sin tapar** (grim captura el compositor).
- Las coordenadas del log son 1:1 con el contenido de la ventana.
- El tamaño de la captura es el `--canvas` para el render.

---

## 4. Analizar con el skill `hs-debug`

El skill convierte el log en una imagen y la compara con la captura.

### 4.1 Ver el resumen

```sh
uv run .opencode/skills/hs-debug/scripts/hs_debug.py \
  summary ~/.config/koreader/devlogs/draw.log
```

Muestra: canales, estilos, colores, número de bloques.

### 4.2 Renderizar la geometría esperada

```sh
# Obtener tamaño de la captura
CAPTURE_SIZE=$(identify -format "%wx%h" /tmp/opencode/actual.png)

# Renderizar
uv run .opencode/skills/hs-debug/scripts/hs_debug.py \
  render ~/.config/koreader/devlogs/draw.log \
  /tmp/opencode/expected.png \
  --block last \
  --style wavy \
  --canvas "$CAPTURE_SIZE"
```

### 4.3 Comparar con diff por píxel

```sh
uv run .opencode/skills/hs-debug/scripts/hs_debug.py \
  diff /tmp/opencode/expected.png /tmp/opencode/actual.png \
  --out /tmp/opencode/overlay.png
```

### 4.4 Interpretar resultados

| Resultado | Significado | Acción |
|---|---|---|
| Cobertura ~100%, offset 0 | Geometría correcta | No hay bug |
| Cobertura alta, offset (dx,dy) | Bug de posición | Corregir offset en el patch |
| Cobertura baja, huecos | Trazos faltantes | Revisar lógica de dibujado |
| Rojo en overlay | Donde el log esperaba trazo y no está | Agregar/ajustar código de pintado |

---

## 5. Fix y repetir

1. **Editar el patch** (`2-highlight-styles.lua`).
2. **Verificar syntax:**
   ```sh
   luac -p 2-highlight-styles.lua
   stylua --check 2-highlight-styles.lua
   ```
3. **Repetir el ciclo** (pasos 1-4):
   ```sh
   ./bin/install-patches.sh  # reinstalar
   # reproducir, capturar, analizar
   ```

---

## Referencia: `install-patches.sh`

| Característica | Descripción |
|---|---|
| Cierre automático | Detecta KOReader corriendo y lo cierra con `pkill` |
| Instalación | Copia `*.lua` del repo a `~/.config/koreader/patches/` |
| Resumen | Muestra archivos nuevos y reemplazados |
| Orphan cleanup | Pregunta antes de borrar archivos huérfanos |
| Lanzamiento | Pregunta si abrir KOReader (foreground para ver logs) |

---

## Referencia: skill `hs-debug`

| Subcomando | Uso |
|---|---|
| `summary <log>` | Resumen de canales y bloques |
| `render <log> <out.png>` | Generar imagen de geometría esperada |
| `diff <a.png> <b.png>` | Comparar expected vs actual |

Ver `.opencode/skills/hs-debug/SKILL.md` para documentación completa del skill.

---

## Diagrama de flujo completo

```
Instalar patches (install-patches.sh)
  │
  ├─ Cerrar KOReader si está corriendo
  ├─ Copiar patches
  └─ Preguntar: ¿Abrir KOReader?
       │
       └─ Y → KOReader (foreground)
            │
            ├─ [Usuario reproduce el problema]
            ├─ [Usuario cierra KOReader]
            │
            └─ Capturar pantalla (grim)
                 │
                 └─ Analizar con hs-debug
                      │
                      ├─ summary → ver bloques
                      ├─ render → imagen esperada
                      └─ diff → comparar con captura
                           │
                           ├─ OK → fin
                           └─ BUG → editar patch → repetir
```

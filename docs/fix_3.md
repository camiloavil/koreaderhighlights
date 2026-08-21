# Fix-3 — Grosor del subrayado nativo (`underscore`)

> **Prioridad:** `[ALTA]` · **Estado:** Pendiente · **Rama:** `kmain`
>
> El patch intenta aplicar grosor custom al estilo `underscore` nativo de
> KOReader, pero apunta a la constante equivocada. El ajuste se ignora
> silenciosamente.

---

## 1. Problema

### 1.1 Descripción del bug

El segundo envoltorio del patch (líneas 334-346 de `2-highlight-styles.lua`)
intercepta el drawer `underscore` y sobrescribe `Size.line.medium` con el
grosor custom del usuario antes de delegar al original de KOReader. Sin
embargo, KOReader dibuja el underline usando `Size.line.thick`, no
`Size.line.medium`. El grosor custom nunca se aplica.

### 1.2 Causa raíz

| Constante | Valor | Usada por KOReader para |
|-----------|-------|------------------------|
| `Size.line.thin` | `scaleBySize(0.5)` | — |
| `Size.line.medium` | `scaleBySize(1)` | `strikeout`, `note_mark == "underline"` |
| `Size.line.thick` | `scaleBySize(1.5)` | **`underscore`** |

El patch modifica `medium` (línea 339), pero el drawer `underscore` del
original de KOReader lee `thick` (línea 690 de `readerview.lua`). Por tanto,
el valor que el usuario elige en el SpinWidget **no tiene efecto** en el
dibujado del underline nativo.

### 1.3 Efectos observables

- El usuario cambia el grosor del underline desde el menú de estilos.
- El SpinWidget muestra el valor nuevo (p. ej. 6px).
- Al resaltar texto con estilo `underscore`, el dibujado usa siempre
  `Size.line.thick` (1.5px escalado), ignorando la preferencia.
- No hay error visible; el bug es silencioso.

### 1.4 Efectos secundarios — `note_mark`

La marca de nota (`note_mark == "underline"`) usa `Size.line.medium`
(línea 715 de `readerview.lua`). El patch **no** modifica esta constante
para el note_mark, por lo que la marca de nota mantiene su grosor original
independientemente del valor del SpinWidget.

Tras la corrección, ambas constantes se sobrescribirán y restaurarán:
- `Size.line.thick` → grosor del underline nativo
- `Size.line.medium` → grosor de la marca de nota

---

## 2. Objetivos

### 2.1 Objetivo primario

Que el grosor custom configurado por el usuario en el SpinWidget se aplique
efectivamente al dibujado del estilo `underscore` nativo de KOReader.

### 2.2 Restricciones

- No alterar el grosor de `strikeout` (usa `Size.line.medium` y no pasa
  por el envoltorio del patch).
- Mantener el `pcall` para garantizar la restauración de ambas constantes
  incluso si el original lanza un error.
- No romper el note_mark: su grosor debe seguir respondiendo al valor
  configurado por el usuario.

---

## 3. Requerimientos

### 3.1 Funcionales

| # | Requerimiento | Verificación |
|---|---------------|--------------|
| R1 | El 2º envoltorio sobrescribe `Size.line.thick` con `LINE_THICKNESS.underline` | Inspección de código |
| R2 | El 2º envoltorio también sobrescribe `Size.line.medium` con `LINE_THICKNESS.underline` | Inspección de código |
| R3 | Ambas constantes se restauran tras el `pcall`, incluso en caso de error | Stub harness |
| R4 | El SpinWidget sigue ofreciendo el rango 1-12px para `underscore` | Inspección de menú |

### 3.2 No funcionales

| # | Requerimiento | Verificación |
|---|---------------|--------------|
| NF1 | El archivo sigue siendo self-contained (sin dependencias externas) | `luac -p` |
| NF2 | Formato stylua (2-space indent, `call_parentheses = "Input"`) | `stylua --check` |
| NF3 | No se añaden comentarios nuevos (salvo si el usuario lo pide) | Inspección |

---

## 4. Análisis del código

### 4.1 Uso de `Size.line` en KOReader `drawHighlightRect`

Fuente: `/usr/lib/koreader/frontend/apps/reader/modules/readerview.lua`

| Línea | Constante | Contexto |
|-------|-----------|----------|
| 690 | `Size.line.thick` | `underscore` — rama grayscale (`bb:paintRect`) |
| 692 | `Size.line.thick` | `underscore` — rama RGB (`bb:paintRectRGB32`) |
| 703 | `Size.line.medium` | `strikeout` — rama grayscale |
| 705 | `Size.line.medium` | `strikeout` — rama RGB |
| 715 | `Size.line.medium` | `note_mark == "underline"` — siempre COLOR_BLACK |

### 4.2 Flujo del wrapper chain

```
Llamada a drawHighlightRect(drawer="underscore")
  │
  ▼
2º envoltorio (línea 336)
  ├── drawer == "underscore" y LINE_THICKNESS.underline definido
  │     ├── Guarda Size.line.medium → orig_thick
  │     ├── Sobrescribe Size.line.medium ← LINE_THICKNESS.underline
  │     └── pcall → 1º envoltorio
  │           │
  │           ▼
  │         1º envoltorio (línea 175)
  │           ├── "underscore" NO está en custom_drawers
  │           └── Delega a orig_drawHighlightRect (KOReader original)
  │                 │
  │                 ▼
  │               KOReader drawHighlightRect (línea 659)
  │                 ├── Línea 690: lee Size.line.thick ← NO MODIFICADO
  │                 ├── Línea 715: lee Size.line.medium ← SÍ modificado
  │                 └── Dibuja underscore con grosor original (thick)
  │
  └── Restaura Size.line.medium ← orig_thick
```

**Resultado:** El underline usa `Size.line.thick` (sin modificar). La marca
de nota usa `Size.line.medium` (sí modificada, pero solo para note_mark).

### 4.3 Punto de inserción

El cambio se aplica en el **2º envoltorio** (líneas 334-346 de
`2-highlight-styles.lua`). No se toca el 1º envoltorio ni el original de
KOReader.

---

## 5. Solución propuesta

### 5.1 Código actual (antes)

```lua
-- Líneas 337-341 de 2-highlight-styles.lua
if drawer == "underscore" and LINE_THICKNESS.underline then
    local orig_thick = Size.line.medium          -- ← equivocado
    Size.line.medium = LINE_THICKNESS.underline  -- ← sin efecto
    local ok, err = pcall(orig_drawHighlightRect2, self, bb, _x, _y, rect, drawer, color, draw_note_mark)
    Size.line.medium = orig_thick                -- ← restaura medium
    if not ok then error(err) end
    return
end
```

### 5.2 Código corregido (después)

```lua
if drawer == "underscore" and LINE_THICKNESS.underline then
    local orig_thick_thick = Size.line.thick
    local orig_thick_medium = Size.line.medium
    Size.line.thick = LINE_THICKNESS.underline
    Size.line.medium = LINE_THICKNESS.underline
    local ok, err = pcall(orig_drawHighlightRect2, self, bb, _x, _y, rect, drawer, color, draw_note_mark)
    Size.line.thick = orig_thick_thick
    Size.line.medium = orig_thick_medium
    if not ok then error(err) end
    return
end
```

### 5.3 Justificación de cada cambio

| Cambio | Por qué |
|--------|---------|
| `orig_thick_thick = Size.line.thick` | Guardar la constante que KOReader **realmente** usa para el underline |
| `orig_thick_medium = Size.line.medium` | Mantener también la constante del note_mark (ya existente) |
| `Size.line.thick = ...` | Sobrescribir la constante correcta para que KOReader la lea |
| `Size.line.medium = ...` | Mantener la sobrescritura para el note_mark |
| Restauración de ambas | Garantizar que no hay efectos secundarios en otros drawers |

---

## 6. Casos límite

### 6.1 Grosor mínimo (1px)

`Size.line.thick = 1` (antes era `scaleBySize(1.5)`). El underline se dibuja
con 1px. El note_mark también se dibuja con 1px. Comportamiento esperado:
underline más delgado que el nativo.

### 6.2 Grosor máximo (12px)

`Size.line.thick = 12`. El underline se dibuja con 12px. Puede invadir el
cuerpo de la línea. Comportamiento esperado: underline muy grueso, visible.

### 6.3 Color grayscale vs RGB

KOReader usa `bb:paintRect` para grayscale y `bb:paintRectRGB32` para RGB.
Ambos caminos leen `Size.line.thick`. El cambio afecta a ambos por igual.

### 6.4 `night_mode` activo

En RGB con `night_mode`, KOReader aplica `color:invert()` antes de dibujar.
El grosor no se ve afectado por la inversión de color.

---

## 7. Verificación

### 7.1 Sintaxis

```bash
luac -p 2-highlight-styles.lua
```

### 7.2 Formato

```bash
~/.local/share/nvim/mason/bin/stylua --check 2-highlight-styles.lua
```

### 7.3 Stub harness

El harness en `/tmp/opencode/` debe ampliarse para cubrir:

1. **Nominal:** Cargar el patch, invocar `drawHighlightRect` con
   `drawer="underscore"`, verificar que `bb:paintRect` recibe el grosor
   configurado (no `Size.line.thick` original).

2. **Note_mark:** Invocar con `note_mark="underline"`, verificar que el
   note_mark usa el grosor configurado.

3. **Restauración:** Tras la llamada, verificar que `Size.line.thick` y
   `Size.line.medium` tienen sus valores originales.

### 7.4 On-device

1. Copiar el patch a `koreader/patches/`.
2. Reiniciar KOReader.
3. Resaltar texto con estilo `underscore`.
4. Cambiar grosor desde el menú (p. ej. 6px).
5. Resaltar de nuevo → verificar que el underline es más grueso.
6. Activar note_mark (`underline`) → verificar que la marca de nota tiene
   el mismo grosor.
7. Restablecer grosor a 2px → verificar que ambos vuelven al grosor base.

---

## 8. Documentación relacionada

| Documento | Referencia | Contenido |
|-----------|------------|-----------|
| `docs/ToDo.md` | Fix-3 | Descripción del problema y objetivo |
| `docs/REFERENCIA-TECNICA.md` | §Fix-3 (líneas 234-241) | Funcionalidades necesarias |
| `docs/ESPECIFICACIONES-TECNICAS.md` | Divergencia D3 (línea 241) | Impacto: ajuste sin efecto en master |
| `docs/ESPECIFICACIONES-TECNICAS.md` | Tabla D1-D11 (línea 241) | Referencia cruzada a Fix-3 |

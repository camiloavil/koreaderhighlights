#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# ///
"""Herramienta del SKILL hs-debug (objetivo Ob1).

Parsear el log de depuración del patch (`[HS-DEBUG][<canal>] ...`),
reconstruir el "programa de dibujo" esperado y contrastarlo con capturas
de pantalla reales para diagnosticar los objetivos del patch (Refactor-11, ...).

Subcomandos:
  summary <log>                 resumen por canal / estilo / color / bloque
  render  <log> <out.png>       reconstruir un bloque como PNG (fondo blanco)
  diff    <a.png> <b.png>       cobertura de los trazos esperados sobre la
                                captura (con búsqueda de mejor desplazamiento)

Todo es stdlib puro; las imágenes se leen/escriben como PNG 8-bit
RGB/RGBA/GRAY/paleta no entrelazados (fallback: `magick` a PNG24).
"""

from __future__ import annotations

import argparse
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

# ── Parsing del log ─────────────────────────────────────────────────────────

LINE_RE = re.compile(r"^\[HS-DEBUG\]\[([\w]+)\] (.*)$")
RECT_RE = re.compile(r"rect\{x=(-?\d+),y=(-?\d+),w=(-?\d+),h=(-?\d+)\}")
BORDER_RE = re.compile(r"border\{x=(-?\d+),y=(-?\d+),w=(-?\d+),h=(-?\d+),thick=(-?\d+)\}")
COLOR_RGB32_RE = re.compile(r"ColorRGB32\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*(\d+))?\s*\)")
COLOR_HEX_RE = re.compile(r"0x([0-9A-Fa-f]{6})")
COLOR_INT_RE = re.compile(r"^(\d+)$")


class Op:
    __slots__ = ("kind", "x", "y", "w", "h", "thick")

    def __init__(self, kind, x, y, w, h, thick=1):
        self.kind = kind  # 'rect' | 'border'
        self.x, self.y, self.w, self.h, self.thick = x, y, w, h, thick

    def __repr__(self):
        if self.kind == "rect":
            return f"rect{{x={self.x},y={self.y},w={self.w},h={self.h}}}"
        return f"border{{x={self.x},y={self.y},w={self.w},h={self.h},thick={self.thick}}}"


def parse_color(value):
    if value is None:
        return None
    m = COLOR_RGB32_RE.search(value)
    if m:
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = COLOR_HEX_RE.search(value)
    if m:
        v = int(m.group(1), 16)
        return ((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF)
    m = COLOR_INT_RE.match(value)
    if m:
        v = int(m.group(1))
        return (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)
    return None


def tokenize(msg):
    """Separa el mensaje en tokens; agrupa valores con paréntesis abiertos
    (p. ej. `color=ColorRGB32(0, 102, 255, 255)` lleva espacios internos)."""
    toks = []
    for t in msg.split():
        if toks and toks[-1].count("(") > toks[-1].count(")"):
            toks[-1] += " " + t
        else:
            toks.append(t)
    return toks


def parse_message(msg):
    """Devuelve (style, color, ops) a partir del mensaje de una línea."""
    style = None
    color = None
    ops = []
    for tok in tokenize(msg):
        if tok.startswith("rect{"):
            m = RECT_RE.match(tok)
            if m:
                ops.append(Op("rect", *map(int, m.groups())))
        elif tok.startswith("border{"):
            m = BORDER_RE.match(tok)
            if m:
                ops.append(Op("border", *map(int, m.groups())))
        elif "=" in tok:
            key, _, value = tok.partition("=")
            if key == "style":
                style = value
            elif key == "color":
                color = parse_color(value)
    return style, color, ops


def index_entries(path):
    """Bloques (líneas `style=`) por canal, con sus ops contiguas.

    Devuelve {canal: [{style, color, ops, line}...]} en orden de aparición.
    Los repintados de una misma página generan bloques idénticos.
    """
    entries = {}
    cur = None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln, line in enumerate(f, 1):
            m = LINE_RE.match(line.rstrip("\n"))
            if not m:
                continue
            chan = m.group(1)
            style, color, ops = parse_message(m.group(2))
            if style is not None:
                # La línea de entrada documenta estilo/color/rect del resaltado
                # (metadatos): sus ops NO son pintados reales y se descartan.
                cur = {"channel": chan, "style": style, "color": color, "ops": [], "line": ln}
                entries.setdefault(chan, []).append(cur)
            elif cur is not None and cur["channel"] == chan:
                if color is not None:
                    cur["color"] = color
                cur["ops"].extend(ops)
    return entries


def count_lines(path):
    n = 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for _ in f:
            n += 1
    return n


# ── PNG 8-bit (escritura/lectura, no entrelazado) ───────────────────────────

def _png_chunk(typ, data):
    return (
        struct.pack(">I", len(data))
        + typ
        + data
        + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    )


def write_png(path, width, height, rgb):
    """Escribe un PNG 8-bit RGB (rgb = bytes de width*height*3)."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter: None
        start = y * width * 3
        raw.extend(rgb[start : start + width * 3])
    idat = zlib.compress(bytes(raw), 6)
    with open(path, "wb") as f:
        f.write(sig)
        f.write(_png_chunk(b"IHDR", ihdr))
        f.write(_png_chunk(b"IDAT", idat))
        f.write(_png_chunk(b"IEND", b""))


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter(scanlines, width, height, channels):
    stride = width * channels
    out = bytearray(stride * height)
    prev = bytearray(stride)
    for y in range(height):
        row = bytearray(scanlines[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        f = scanlines[y * (stride + 1)]
        if f == 0:
            pass
        elif f == 1:  # Sub
            for i in range(stride):
                row[i] = (row[i] + (row[i - channels] if i >= channels else 0)) & 0xFF
        elif f == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif f == 3:  # Average
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:  # Paeth
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                c = prev[i - channels] if i >= channels else 0
                row[i] = (row[i] + _paeth(a, prev[i], c)) & 0xFF
        else:
            raise ValueError(f"filtro PNG no soportado: {f}")
        out[y * stride : (y + 1) * stride] = row
        prev = row
    return bytes(out)


def read_png(path):
    """Lee un PNG 8-bit (tipos 0,2,3,4,6, no entrelazado) → (w, h, rgba)."""
    data = Path(path).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("no es un PNG")
    pos = 8
    idat = bytearray()
    width = height = color = depth = interlace = None
    palette = None
    trns = None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        typ = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        if typ == b"IHDR":
            width, height, depth, color, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
        elif typ == b"PLTE":
            palette = [tuple(chunk[i : i + 3]) for i in range(0, len(chunk), 3)]
        elif typ == b"tRNS":
            if color == 3:
                trns = list(chunk)
        elif typ == b"IDAT":
            idat.extend(chunk)
        pos += 12 + length
    if interlace != 0:
        raise ValueError("PNG entrelazado no soportado")
    if depth != 8:
        raise ValueError(f"bit depth {depth} no soportado")
    if color not in (0, 2, 3, 4, 6):
        raise ValueError(f"color type {color} no soportado")

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    raw = _unfilter(zlib.decompress(bytes(idat)), width, height, channels)
    rgba = bytearray(width * height * 4)
    i = 0
    for px in range(width * height):
        if color == 0:  # Gray
            v = raw[i]
            i += 1
            r = g = b = v
            a = 255
        elif color == 2:  # RGB
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            i += 3
            a = 255
        elif color == 3:  # Palette
            idx = raw[i]
            i += 1
            if palette and idx < len(palette):
                r, g, b = palette[idx]
            else:
                r = g = b = 0
            a = trns[idx] if trns and idx < len(trns) else 255
        elif color == 4:  # Gray + alpha
            v, a = raw[i], raw[i + 1]
            i += 2
            r = g = b = v
        else:  # RGBA
            r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
            i += 4
        # Componer sobre blanco.
        if a != 255:
            f = a / 255.0
            r = int(r * f + 255 * (1 - f))
            g = int(g * f + 255 * (1 - f))
            b = int(b * f + 255 * (1 - f))
        j = px * 4
        rgba[j] = r
        rgba[j + 1] = g
        rgba[j + 2] = b
        rgba[j + 3] = 255
    return (width, height, bytes(rgba))


def load_image(path):
    try:
        return read_png(path)
    except (ValueError, OSError) as e:
        if not Path(path).exists():
            sys.exit(f"error: no existe {path}")
        tmp = str(Path(path)) + ".hs24.png"
        cmd = ["magick", str(path), "-background", "white", "-alpha", "remove", "PNG24:" + tmp]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            w, h, rgba = read_png(tmp)
            Path(tmp).unlink(missing_ok=True)
            return (w, h, rgba)
        except (OSError, ValueError) as e2:
            sys.exit(f"error: no se pudo leer {path} ni convertir con magick: {e}; {e2}")


# ── Render ──────────────────────────────────────────────────────────────────

def border_rects(o):
    x, y, w, h, t = o.x, o.y, o.w, o.h, o.thick
    if w <= 0 or h <= 0 or t <= 0:
        return []
    t = min(t, w, h)
    return [
        (x, y, w, t),
        (x, y + h - t, w, t),
        (x, y, t, h),
        (x + w - t, y, t, h),
    ]


def cmd_render(args):
    entries = index_entries(args.log).get(args.channel)
    if not entries:
        sys.exit(f"error: no hay canal '{args.channel}' en {args.log}")
    if args.style:
        entries = [e for e in entries if e["style"] == args.style]
        if not entries:
            sys.exit(f"error: no hay estilo '{args.style}' en el canal '{args.channel}'")

    if args.block == "all":
        selected = entries
    elif args.block == "last":
        selected = [entries[-1]]
    else:
        n = int(args.block)
        if n < 1 or n > len(entries):
            sys.exit(f"error: --block {args.block} fuera de rango (hay {len(entries)})")
        selected = [entries[n - 1]]

    if args.color:
        override = tuple(int(c) for c in args.color.split(",")[:3])
    else:
        override = None

    x0 = min(o.x for e in selected for o in e["ops"])
    y0 = min(o.y for e in selected for o in e["ops"])
    x1 = max(o.x + o.w for e in selected for o in e["ops"])
    y1 = max(o.y + o.h for e in selected for o in e["ops"])
    if args.canvas:
        wp, hp = args.canvas.split("x")
        canvas_w, canvas_h = int(wp), int(hp)
    else:
        canvas_w, canvas_h = x1, y1

    rgb = bytearray([255] * canvas_w * canvas_h * 3)
    colors_seen = set()

    def paint_rect(color, px, py, pw, ph):
        cx0, cy0 = max(0, px), max(0, py)
        cx1, cy1 = min(canvas_w, px + pw), min(canvas_h, py + ph)
        for yy in range(cy0, cy1):
            base = (yy * canvas_w + cx0) * 3
            for xx in range(cx0, cx1):
                j = base + (xx - cx0) * 3
                rgb[j] = color[0]
                rgb[j + 1] = color[1]
                rgb[j + 2] = color[2]

    for e in selected:
        color = override or e["color"] or (0, 0, 255)
        colors_seen.add(color)
        for o in e["ops"]:
            if o.kind == "rect":
                paint_rect(color, o.x, o.y, o.w, o.h)
            else:
                for (px, py, pw, ph) in border_rects(o):
                    paint_rect(color, px, py, pw, ph)

    write_png(args.out, canvas_w, canvas_h, bytes(rgb))
    n_ops = sum(len(e["ops"]) for e in selected)
    n_blocks = len(selected)
    print(f"render: canal={args.channel} bloques={n_blocks} ops={n_ops} colores={sorted(colors_seen)}")
    print(f"render: bbox de trazos = ({x0},{y0})-({x1},{y1}) canvas={canvas_w}x{canvas_h}")
    print(f"render: escrito {args.out}")


# ── Summary ─────────────────────────────────────────────────────────────────

def cmd_summary(args):
    entries = index_entries(args.log)
    total = count_lines(args.log)
    print(f"log: {args.log} ({total} líneas)")
    if not entries:
        print("log: sin líneas [HS-DEBUG] con style= en ningún canal")
        return

    from collections import Counter

    chan_lines = Counter()
    with open(args.log, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = LINE_RE.match(line.rstrip("\n"))
            if m:
                chan_lines[m.group(1)] += 1
    for chan, n in sorted(chan_lines.items()):
        print(f"canal '{chan}': {n} líneas, {len(entries.get(chan, []))} bloques (entradas)")

    print("bloques por estilo:")
    any_out = False
    for chan in sorted(entries):
        if args.channel and chan != args.channel:
            continue
        per_style = {}
        for e in entries[chan]:
            per_style.setdefault(e["style"], []).append(e)
        for style, es in sorted(per_style.items()):
            if args.style and style != args.style:
                continue
            rects = sum(len([o for o in e["ops"] if o.kind == "rect"]) for e in es)
            borders = sum(len([o for o in e["ops"] if o.kind == "border"]) for e in es)
            colors = sorted({e["color"] for e in es if e["color"]})
            lens = sorted(len(e["ops"]) for e in es)
            med = lens[len(lens) // 2]
            print(
                f"  {chan}/{style}: {len(es)} bloques, rects={rects}, borders={borders}, "
                f"ops/bloque min={lens[0]} med={med} max={lens[-1]}, colores={colors}"
            )
            any_out = True
    if not any_out:
        print("  (ninguno con los filtros dados)")


# ── Diff ────────────────────────────────────────────────────────────────────

def _is_white(r, g, b):
    return r == 255 and g == 255 and b == 255


def _pad_to(im, w, h):
    iw, ih, data = im
    if iw == w and ih == h:
        return data
    rgb = bytearray([255] * w * h * 3)
    cw = min(iw, w)
    for y in range(min(ih, h)):
        src = y * iw * 3
        dst = y * w * 3
        rgb[dst : dst + cw * 3] = data[src : src + cw * 3]
    return bytes(rgb)


def _rgba_to_rgb(data, n):
    """read_png devuelve RGBA (4 bytes/px); el resto del diff usa RGB."""
    out = bytearray(n * 3)
    for i in range(n):
        out[i * 3] = data[i * 4]
        out[i * 3 + 1] = data[i * 4 + 1]
        out[i * 3 + 2] = data[i * 4 + 2]
    return bytes(out)


def cmd_diff(args):
    aw, ah, a_rgba = load_image(args.a)
    bw, bh, b_rgba = load_image(args.b)
    w, h = max(aw, bw), max(ah, bh)
    A = _pad_to((aw, ah, _rgba_to_rgb(a_rgba, aw * ah)), w, h)
    B = _pad_to((bw, bh, _rgba_to_rgb(b_rgba, bw * bh)), w, h)
    tol = args.tolerance

    # Máscara de trazos esperados (píxeles no blancos de A).
    ink = bytearray(w * h)
    for i in range(w * h):
        if _is_white(A[i * 3], A[i * 3 + 1], A[i * 3 + 2]):
            ink[i] = 0
        else:
            ink[i] = 1
    n_ink = sum(ink)
    if n_ink == 0:
        print("diff: A no tiene trazos (imagen toda blanca); nada que comparar")
        return

    # Píxeles de tinta esperada (trazos) como índices planos.
    ink_idx = [i for i in range(w * h) if ink[i]]
    n_ink = len(ink_idx)
    xs = [i % w for i in ink_idx]
    ys = [i // w for i in ink_idx]

    def match(i, j):
        p, q = i * 3, j * 3
        return (
            abs(A[p] - B[q]) <= tol
            and abs(A[p + 1] - B[q + 1]) <= tol
            and abs(A[p + 2] - B[q + 2]) <= tol
        )

    def coverage(dx, dy):
        mt = 0
        for k, i in enumerate(ink_idx):
            bx, by = xs[k] + dx, ys[k] + dy
            if 0 <= bx < w and 0 <= by < h and match(i, by * w + bx):
                mt += 1
        return mt

    # Búsqueda del mejor desplazamiento a resolución completa recorriendo solo
    # la tinta esperada (barato: son los trazos, no todo el canvas).
    n = args.search
    best = (0, 0)
    best_mt = coverage(0, 0)
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            if dx == 0 and dy == 0:
                continue
            mt = coverage(dx, dy)
            if mt > best_mt:
                best_mt, best = mt, (dx, dy)
    dx, dy = best
    matched = best_mt
    pct = 100.0 * matched / n_ink
    print(f"diff: trazos esperados={n_ink}, cubiertos={matched} ({pct:.1f}%)")
    print(f"diff: mejor desplazamiento=(dx={dx},dy={dy}) [píxel (x,y) de A ↔ (x+dx,y+dy) de B]")

    raw = 0
    for i in range(w * h):
        if A[i * 3] != B[i * 3] or A[i * 3 + 1] != B[i * 3 + 1] or A[i * 3 + 2] != B[i * 3 + 2]:
            raw += 1
    print(f"diff: píxeles distintos con offset 0 (incluye texto de la captura): {raw} ({100.0 * raw / (w * h):.1f}%)")

    print("diff: cobertura por celda 4×4 (arriba → abajo; '---' = sin trazos esperados):")
    ncell = 4
    tot_c = [0] * (ncell * ncell)
    mt_c = [0] * (ncell * ncell)
    for k, i in enumerate(ink_idx):
        cx = xs[k] * ncell // w
        cy = ys[k] * ncell // h
        ci = cy * ncell + cx
        tot_c[ci] += 1
        bx, by = xs[k] + dx, ys[k] + dy
        if 0 <= bx < w and 0 <= by < h and match(i, by * w + bx):
            mt_c[ci] += 1
    for cy in range(ncell):
        row = []
        for cx in range(ncell):
            tot = tot_c[cy * ncell + cx]
            if tot:
                row.append(f"{100.0 * mt_c[cy * ncell + cx] / tot:5.1f}%({tot})")
            else:
                row.append("  ---  ")
        print("   " + " | ".join(row))

    if args.out:
        rgb = bytearray(B)
        for k, i in enumerate(ink_idx):
            bx, by = xs[k] + dx, ys[k] + dy
            if 0 <= bx < w and 0 <= by < h and match(i, by * w + bx):
                continue
            j = i * 3
            rgb[j] = 255
            rgb[j + 1] = 0
            rgb[j + 2] = 0
        write_png(args.out, w, h, bytes(rgb))
        print(f"diff: overlay escrito en {args.out} (trazos esperados sin cubrir en rojo)")


# ── CLI ─────────────────────────────────────────────────────────────────────

def main(argv=None):
    p = argparse.ArgumentParser(
        prog="hs_debug.py",
        description="Herramienta del SKILL hs-debug (log de depuración del patch, Ob1).",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("summary", help="resumen del log por canal/estilo")
    ps.add_argument("log")
    ps.add_argument("--channel")
    ps.add_argument("--style")
    ps.set_defaults(func=cmd_summary)

    pr = sub.add_parser("render", help="reconstruir un bloque como PNG")
    pr.add_argument("log")
    pr.add_argument("out")
    pr.add_argument("--channel", default="draw")
    pr.add_argument("--style", help="filtrar por estilo")
    pr.add_argument("--block", default="last", help="last|all|<N>")
    pr.add_argument("--canvas", help="WxH (por defecto: extento de lo pintado)")
    pr.add_argument("--color", help="r,g,b si el log no trae color")
    pr.set_defaults(func=cmd_render)

    pd = sub.add_parser("diff", help="cobertura de trazos esperados vs captura")
    pd.add_argument("a", help="PNG esperado (render)")
    pd.add_argument("b", help="PNG captura")
    pd.add_argument("--search", type=int, default=6, help="rango de búsqueda de desplazamiento (default 6)")
    pd.add_argument("--tolerance", type=int, default=60, help="tolerancia por canal RGB (default 60)")
    pd.add_argument("--out", help="PNG overlay (rojo = trazo esperado sin cubrir)")
    pd.set_defaults(func=cmd_diff)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()

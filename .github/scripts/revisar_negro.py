#!/usr/bin/env python3
"""
Busca en los fondos un recuadro casi negro sobre fondo negro: el resto de una imagen pegada, que en una pantalla AMOLED se nota.

    python3 .github/scripts/revisar_negro.py                       revisa todo el catálogo; no cambia nada
    python3 .github/scripts/revisar_negro.py Nombre.jpg …          revisa solo esos archivos
    python3 .github/scripts/revisar_negro.py --corregir Nombre.jpg lleva ese recuadro a negro puro (solo .jpg y .png)

Vale para cualquier fondo: no mira nombres, sino bordes rectos y largos entre dos tonos casi negros. Necesita ffmpeg.
"""

from __future__ import annotations

import argparse
import array
import subprocess
import sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("", "Depth", "Variants", "Live")
JPEG = {".jpg", ".jpeg"}
FIXABLE = JPEG | {".png"}
CHECKED = FIXABLE | {".mp4", ".mov"}

CELL = 8  # Se mira la media de cada cuadro de 8 x 8 píxeles: el grano de la compresión desaparece.
DARK = 14  # Hasta aquí (de 255) un tono es casi negro.
STEP = 1.0  # Salto mínimo entre los dos lados del borde.
LONG = 0.2  # Parte del alto o del ancho que ha de medir el borde.
NOISE = 3  # Lo que un píxel suelto puede pasar de la media de su cuadro.


def run(*command: str, data: bytes | None = None) -> bytes:
    result = subprocess.run(command, input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace").strip() or f"falló {command[0]}")
    return result.stdout


def size_of(path: Path) -> tuple[int, int]:
    out = run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path))
    width, height = out.decode().strip().split(",")[:2]
    return int(width), int(height)


def cells_of(path: Path) -> tuple[int, int, list[tuple[float, float, float]]]:
    """Media de cada cuadro, con decimales. De un video, la del primer fotograma."""
    width, height = (side // CELL for side in size_of(path))
    raw = run(
        "ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1",
        "-vf", f"format=gbrp16le,scale={width}:{height}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-",
    )
    values = array.array("H", raw)
    if sys.byteorder == "big":
        values.byteswap()
    return width, height, [tuple(v / 257 for v in values[i : i + 3]) for i in range(0, len(values), 3)]


def box_level(width: int, height: int, cells: list) -> float:
    """Tono del recuadro junto a sus bordes, o 0 si no hay. Un degradado no cuenta: cambia también antes y después."""
    level = 0.0
    for across, along, at in (
        (width, height, lambda i, j: cells[j * width + i]),
        (height, width, lambda i, j: cells[i * width + j]),
    ):
        for i in range(2, across - 2):
            sign, tones = 0, []
            for j in range(along + 1):
                now = 0
                if j < along:
                    a, b = at(i - 2, j), at(i + 1, j)
                    channel = max(range(3), key=lambda c: abs(a[c] - b[c]))
                    jump = b[channel] - a[channel]
                    if abs(jump) >= STEP and max(a) < DARK and max(b) < DARK:
                        before = abs(a[channel] - at(max(i - 5, 0), j)[channel])
                        after = abs(at(min(i + 4, across - 1), j)[channel] - b[channel])
                        if max(before, after) < abs(jump) / 2:
                            now = 1 if jump > 0 else -1
                if now != sign:
                    if sign and len(tones) >= along * LONG:
                        level = max(level, sorted(tones)[int(len(tones) * 0.95)])
                    sign, tones = now, []
                if now:
                    tones.append(max(*a, *b))
    return level


def reachable(width: int, height: int, cells: list, limit: float) -> bytearray:
    """Cuadros oscuros a los que se llega desde el borde de la imagen, y los de alrededor: lo que encierra la figura no se toca."""
    seen = bytearray(width * height)
    queue = deque(
        i for i in range(width * height)
        if (i < width or i >= width * (height - 1) or i % width in (0, width - 1)) and max(cells[i]) < limit
    )
    for i in queue:
        seen[i] = 1
    while queue:
        i = queue.popleft()
        x = i % width
        for n, inside in ((i - 1, x > 0), (i + 1, x < width - 1), (i - width, i >= width), (i + width, i < width * (height - 1))):
            if inside and not seen[n] and max(cells[n]) < limit:
                seen[n] = 1
                queue.append(n)
    wide = bytearray(seen)
    for i in range(width * height):
        if seen[i]:
            x = i % width
            for dy in (-width, 0, width):
                for dx in (-1, 0, 1):
                    if 0 <= x + dx < width and 0 <= i + dy < width * height:
                        wide[i + dy + dx] = 1
    return wide


def fix(path: Path, cells: tuple, level: float) -> None:
    """El recuadro pasa a negro; del doble de su tono en adelante nada cambia, y entre medias el brillo baja poco a poco."""
    columns, rows, tones = cells
    corners = [max(tones[i]) for i in (0, columns - 1, columns * (rows - 1), columns * rows - 1)]
    if max(corners) > STEP:
        raise RuntimeError("el fondo de alrededor no es negro puro; hay que corregirlo a mano")
    black = level + NOISE
    limit = black * 2
    gain = [0.0 if v <= black else min(1.0, (v - black) / (limit - black)) for v in range(256)]
    mask = reachable(columns, rows, tones, limit)

    width, height = size_of(path)
    pixels = bytearray(run("ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"))
    for y in range(height):
        row = min(y // CELL, rows - 1) * columns
        for column in range(columns):
            if not mask[row + column]:
                continue
            start = (y * width + column * CELL) * 3
            end = (y * width + (width if column == columns - 1 else (column + 1) * CELL)) * 3
            for p in range(start, end, 3):
                g = gain[max(pixels[p : p + 3])]
                if g < 1:
                    pixels[p : p + 3] = bytes(round(v * g) for v in pixels[p : p + 3])

    new = path.with_name(f".{path.stem}.nuevo{path.suffix}")
    quality = ("-pix_fmt", "yuvj444p", "-qmin", "1", "-q:v", "1") if path.suffix.lower() in JPEG else ()
    try:
        run(
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-i", "-",
            *quality, "-frames:v", "1", "-update", "1", str(new), data=bytes(pixels),
        )
        if box_level(*cells_of(new)):
            raise RuntimeError("el recuadro sigue ahí; hay que corregirlo a mano")
        new.replace(path)
    finally:
        new.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Busca recuadros casi negros en los fondos.")
    parser.add_argument("archivos", nargs="*", type=Path, help="por defecto, todo el catálogo")
    parser.add_argument("--corregir", action="store_true", help="lleva a negro puro el recuadro de los archivos indicados")
    options = parser.parse_args()
    if options.corregir and not options.archivos:
        parser.error("--corregir necesita el nombre de los archivos")

    paths = options.archivos or [
        p for folder in FOLDERS if (ROOT / folder).is_dir() for p in sorted((ROOT / folder).iterdir()) if p.suffix.lower() in CHECKED
    ]
    pending = 0

    def look(path: Path):
        try:
            cells = cells_of(path)
            return cells, box_level(*cells)
        except (OSError, RuntimeError, ValueError) as error:
            return None, error

    with ThreadPoolExecutor(4) as pool:
        for path, (cells, level) in zip(paths, pool.map(look, paths)):
            if cells is None:
                print(f"✗ {path.name}: no se pudo leer ({level})")
                pending += 1
            elif not level:
                if options.archivos:
                    print(f"✓ {path.name}: sin recuadro")
            elif not options.corregir:
                print(f"✗ {path.name}: tiene un recuadro casi negro (tono {level:.0f} de 255)")
                pending += 1
            elif path.suffix.lower() not in FIXABLE:
                print(f"✗ {path.name}: tiene un recuadro, pero este formato no se corrige aquí")
                pending += 1
            else:
                try:
                    fix(path, cells, level)
                    print(f"✓ {path.name}: recuadro corregido")
                except (OSError, RuntimeError) as error:
                    print(f"✗ {path.name}: {error}")
                    pending += 1
    print(f"{len(paths)} revisados, {pending} por resolver")
    return 1 if pending else 0


if __name__ == "__main__":
    sys.exit(main())

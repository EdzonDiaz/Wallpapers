#!/usr/bin/env python3
"""Sync Preview thumbnails and Walls.json for Blueprint/Frames dashboard."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote

try:
    from PIL import Image, ImageOps

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm"}
PREVIEW_DIR_NAME = "Preview"
DEPTH_DIR_NAME = "Depth"
LIVE_DIR_NAME = "Live"
VARIANTS_DIR_NAME = "Variants"
JSON_FILE_NAME = "Walls.json"
# La app usa la misma imagen en la lista y a pantalla completa: nítida, pero varias veces más ligera que la original.
PREVIEW_MAX_WIDTH = 1440
PREVIEW_WEBP_QUALITY = 88
DEPTH_BG_JPEG_QUALITY = 92
DEPTH_FG_WEBP_QUALITY = 95
ROOT_COMPOSED_JPEG_QUALITY = 95
MANAGED_DIR_NAMES = (DEPTH_DIR_NAME, LIVE_DIR_NAME, VARIANTS_DIR_NAME, PREVIEW_DIR_NAME)
# Formatos de imagen o video que el catálogo no usa: se avisan estén donde estén.
UNSUPPORTED_EXTENSIONS = {
    ".heic", ".heif", ".avif", ".jfif", ".tif", ".tiff", ".bmp", ".gif", ".svg",
    ".psd", ".mkv", ".avi", ".m4v", ".zip", ".rar", ".7z",
}
ROLE_PATTERN = re.compile(r"^(.+?)[_\s-]+(bg|fg|variant)$", flags=re.IGNORECASE)
SIMILAR_NAME_RATIO = 0.88

pending_warnings: list[str] = []
moved_files: list[str] = []


def annotate(level: str, message: str) -> None:
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::{level}::{escaped}")


def warn(message: str) -> None:
    """Aviso de algo por resolver a mano. El workflow termina en rojo si queda alguno."""
    pending_warnings.append(message)
    annotate("warning", message)


def split_role(stem: str) -> tuple[str, str | None]:
    """`F8 Crimson_BG` → (`F8_Crimson`, `bg`). Sin sufijo conocido, el rol es `None`."""
    match = ROLE_PATTERN.match(stem.strip())
    base, role = (match.group(1), match.group(2).lower()) if match else (stem, None)
    return re.sub(r"\s+", "_", base).strip("_"), role


def similar_name(stem: str, candidates: set[str]) -> str | None:
    """Fondo existente con un nombre casi igual (errata). `Wall_1` y `Wall_2` no cuentan como errata."""
    best, best_ratio = None, SIMILAR_NAME_RATIO
    for candidate in sorted(candidates - {stem}):
        if re.findall(r"\d+", candidate) != re.findall(r"\d+", stem):
            continue
        ratio = difflib.SequenceMatcher(None, stem.lower(), candidate.lower()).ratio()
        if ratio >= best_ratio:
            best, best_ratio = candidate, ratio
    return best


def suggestion(stem: str, candidates: set[str]) -> str:
    match = similar_name(stem, candidates)
    return f" ¿Quisiste decir '{match}'?" if match else ""


def is_thumbnail(path: Path) -> bool:
    """Las miniaturas de `Preview/` son siempre `.webp` de hasta PREVIEW_MAX_WIDTH de ancho."""
    if path.suffix.lower() != ".webp":
        return False
    if not HAS_PILLOW:
        return True
    try:
        with Image.open(path) as img:
            return img.width <= PREVIEW_MAX_WIDTH
    except OSError:
        return False


def move_file(repo_root: Path, src: Path, target: Path, occupied: bool) -> None:
    """Mueve sin reemplazar nunca: si el sitio ya está ocupado, deja ambos archivos y avisa."""
    source_name = src.relative_to(repo_root).as_posix()
    target_name = target.relative_to(repo_root).as_posix()
    if occupied or target.exists():
        warn(f"'{source_name}' está fuera de lugar y ya hay otro para '{target_name.rsplit('.', 1)[0]}'. No se movió ni reemplazó nada.")
        return
    target.parent.mkdir(exist_ok=True)
    src.rename(target)
    moved_files.append(f"{source_name} → {target_name}")
    annotate("notice", f"Movido: {source_name} → {target_name}")


def organize_misplaced_files(repo_root: Path) -> None:
    """
    Lleva cada archivo a la carpeta que indica su nombre: `_bg`/`_fg` a `Depth/`, `_Variant` a
    `Variants/` y videos a `Live/`. Lo que no se puede ubicar con seguridad se queda donde está y se avisa.
    """
    files = [
        path
        for path in sorted(repo_root.rglob("*"))
        if path.is_file() and not any(part.startswith(".") for part in path.relative_to(repo_root).parts)
    ]
    for item in files:
        relative = item.relative_to(repo_root)
        folder = relative.parent.as_posix()
        folder = "" if folder == "." else folder
        extension = item.suffix.lower()

        if extension in VIDEO_EXTENSIONS:
            if folder != LIVE_DIR_NAME:
                stem = re.sub(r"\s+", "_", item.stem).strip("_")
                live_dir = repo_root / LIVE_DIR_NAME
                move_file(repo_root, item, live_dir / f"{stem}{extension}", has_stem(live_dir, stem))
            continue

        if extension not in IMAGE_EXTENSIONS:
            if extension in UNSUPPORTED_EXTENSIONS or relative.parts[0] in MANAGED_DIR_NAMES:
                warn(f"'{relative.as_posix()}' ignorado: el formato '{extension or 'sin extensión'}' no se usa aquí.")
            continue

        if folder == PREVIEW_DIR_NAME and is_thumbnail(item):
            continue

        base_stem, role = split_role(item.stem)
        if role in ("bg", "fg"):
            if folder != DEPTH_DIR_NAME:
                depth_dir = repo_root / DEPTH_DIR_NAME
                occupied = has_stem(depth_dir, f"{base_stem}_{role}") or has_stem(
                    depth_dir, f"{base_stem}_{'1' if role == 'bg' else '2'}"
                )
                move_file(repo_root, item, depth_dir / f"{base_stem}_{role}{extension}", occupied)
        elif role == "variant":
            if folder != VARIANTS_DIR_NAME:
                variants_dir = repo_root / VARIANTS_DIR_NAME
                occupied = has_stem(variants_dir, f"{base_stem}_Variant") or has_stem(variants_dir, base_stem)
                move_file(repo_root, item, variants_dir / f"{base_stem}_Variant{extension}", occupied)
        elif folder == LIVE_DIR_NAME:
            # En Live solo caben videos: una imagen sin sufijo es un wallpaper principal.
            move_file(repo_root, item, repo_root / f"{base_stem}{extension}", has_stem(repo_root, base_stem))
        elif folder not in ("", DEPTH_DIR_NAME, VARIANTS_DIR_NAME):
            # Depth y Variants revisan sus propios nombres más adelante.
            warn(f"'{relative.as_posix()}' está fuera de lugar y su nombre no aclara dónde va. No se movió.")


def has_stem(folder: Path, stem: str) -> bool:
    """¿Hay ya una imagen o un video con ese nombre, sin importar formato ni mayúsculas?"""
    if not folder.is_dir():
        return False
    return any(
        item.is_file()
        and item.suffix.lower() in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
        and re.sub(r"\s+", "_", item.stem).strip("_").lower() == stem.lower()
        for item in folder.iterdir()
    )


def inspect_layer(path: Path) -> tuple[tuple[int, int], bool]:
    """Tamaño real de la capa y si tiene zonas transparentes."""
    with Image.open(path) as raw:
        img = ImageOps.exif_transpose(raw)
        has_alpha = "A" in img.getbands() or "transparency" in img.info
        transparent = has_alpha and img.convert("RGBA").getchannel("A").getextrema()[0] < 250
        return img.size, transparent


def depth_pair_is_valid(base_stem: str, bg_path: Path, fg_path: Path) -> bool:
    """Revisa el contenido de las capas. Un par inválido no se une, convierte ni publica."""
    if not HAS_PILLOW:
        return True
    try:
        bg_size, bg_transparent = inspect_layer(bg_path)
        fg_size, fg_transparent = inspect_layer(fg_path)
    except (OSError, ValueError) as error:
        warn(f"Depth: no se pudo leer una capa de '{base_stem}' ({error}); no tendrá Depth.")
        return False

    if not fg_transparent:
        if bg_transparent:
            warn(f"Depth: las capas de '{base_stem}' parecen intercambiadas (la transparente es _bg); no tendrá Depth.")
        else:
            warn(f"Depth: '{fg_path.name}' no tiene fondo transparente y taparía todo; '{base_stem}' no tendrá Depth.")
        return False
    if bg_size != fg_size:
        warn(
            f"Depth: las capas de '{base_stem}' tienen tamaños distintos "
            f"({bg_size[0]}x{bg_size[1]} y {fg_size[0]}x{fg_size[1]}) y podrían quedar desalineadas."
        )
    return True


def write_action_report() -> None:
    """Resumen legible en la página de la Action y número de pendientes para el paso final del workflow."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path and (moved_files or pending_warnings):
        lines: list[str] = []
        if moved_files:
            lines += ["### Archivos movidos a su carpeta", "", *(f"- {line}" for line in moved_files), ""]
        if pending_warnings:
            lines += ["### Por resolver a mano", "", *(f"- {line}" for line in pending_warnings), ""]
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("\n".join(lines) + "\n")

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"pending={len(pending_warnings)}\n")


def display_name(stem: str) -> str:
    """Nombre a partir del archivo (`F8_Crimson` → `F8 Crimson`). Los genéricos `WallNN` se quedan sin nombre."""
    if re.fullmatch(r"wall[ _-]*\d*", stem, flags=re.IGNORECASE):
        return ""
    return " ".join(stem.replace("_", " ").split())


def natural_sort_key(text: str) -> list[int | str]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text)]


def sanitize_wallpaper_filenames(repo_root: Path) -> int:
    renamed = 0
    for item in sorted(repo_root.iterdir(), key=lambda p: p.name):
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if " " not in item.name:
            continue
        clean_stem = re.sub(r"\s+", "_", item.stem).strip("_")
        target = item.with_name(f"{clean_stem}{item.suffix.lower()}")
        if not target.exists():
            item.rename(target)
            renamed += 1
    return renamed


def list_root_wallpapers(repo_root: Path) -> list[Path]:
    wallpapers: list[Path] = []
    for item in repo_root.iterdir():
        if not item.is_file() or item.name.startswith("."):
            continue
        # Una capa o variante que no se pudo mover nunca se publica como fondo propio.
        if item.suffix.lower() in IMAGE_EXTENSIONS and split_role(item.stem)[1] is None:
            wallpapers.append(item)
    return sorted(wallpapers, key=lambda p: natural_sort_key(p.name), reverse=True)


def preview_name_for(wallpaper: Path) -> str:
    return f"{wallpaper.stem}.webp"


def last_change(repo_root: Path, path: Path) -> float:
    """Cuándo cambió el archivo por última vez según git. Sin subir todavía, cuenta como recién cambiado."""

    def git(*args: str) -> str:
        command = ["git", "-C", str(repo_root), *args, "--", path.relative_to(repo_root).as_posix()]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()

    if git("status", "--porcelain"):
        return float("inf")
    return float(git("log", "-1", "--format=%ct") or "inf")


def replaced_versions(repo_root: Path) -> dict[str, str]:
    """
    Para cada archivo que se ha reemplazado, el commit de su versión actual. jsDelivr guarda hasta 12 horas lo que se pide
    por la rama; con el commit en el enlace, la dirección es nueva y la imagen se ve al instante. Los que nunca cambiaron,
    o tienen cambios sin subir a git, no salen: siguen con la rama.
    """

    def git(*args: str) -> str:
        command = ["git", "-C", str(repo_root), "-c", "core.quotepath=off", *args]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout

    try:
        history = git("log", "--no-renames", "--name-status", "--format=@%H")
        dirty = {line[3:].strip('"') for line in git("status", "--porcelain", "--untracked-files=all").splitlines()}
    except (OSError, subprocess.CalledProcessError):
        return {}

    commit = ""
    latest: dict[str, str] = {}
    writes: dict[str, int] = {}
    # Del más nuevo al más antiguo: el primero en el que aparece cada archivo es su versión actual.
    for line in history.splitlines():
        if line.startswith("@"):
            commit = line[1:]
        elif line.startswith(("A\t", "M\t")):
            path = line[2:]
            latest.setdefault(path, commit)
            writes[path] = writes.get(path, 0) + 1
    return {path: sha for path, sha in latest.items() if writes[path] > 1 and path not in dirty}


def has_other_width(wall: Path, preview: Path) -> bool:
    """¿La miniatura se hizo con otra medida? Pasa al cambiar PREVIEW_MAX_WIDTH."""
    if not HAS_PILLOW:
        return False
    try:
        with Image.open(wall) as original, Image.open(preview) as current:
            # Una foto girada por EXIF tiene el ancho y el alto cambiados.
            width = ImageOps.exif_transpose(original).width
            return current.width != min(width, PREVIEW_MAX_WIDTH)
    except OSError:
        return False


def preview_is_stale(repo_root: Path, wall: Path, preview: Path) -> bool:
    """¿Se reemplazó la imagen después de hacer su miniatura, o se hizo con otra medida?"""
    if has_other_width(wall, preview):
        return True
    try:
        return last_change(repo_root, wall) > last_change(repo_root, preview)
    except (OSError, subprocess.CalledProcessError):
        return False


def drop_repeated_wallpapers(wallpapers: list[Path], listed: set[str]) -> list[Path]:
    """
    Con dos imágenes del mismo fondo (`Nombre.jpg` y `Nombre.jpeg`) solo se publica una, la que ya estaba en el
    catálogo, y se avisa: suele ser la versión nueva subida sin borrar la anterior.
    """
    by_stem: dict[str, list[Path]] = {}
    for wall in wallpapers:
        by_stem.setdefault(wall.stem, []).append(wall)
    dropped: set[Path] = set()
    for same in by_stem.values():
        if len(same) == 1:
            continue
        kept = next((wall for wall in same if wall.name in listed), same[0])
        extra = [wall for wall in same if wall != kept]
        dropped.update(extra)
        warn(
            f"Hay más de una imagen de '{kept.stem}': se publica '{kept.name}' y se ignora "
            f"{', '.join(repr(wall.name) for wall in extra)}. Borra la que ya no quieras."
        )
    return [wall for wall in wallpapers if wall not in dropped]


def generate_preview_pillow(src: Path, dst: Path) -> None:
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

        width, height = img.size
        if width > PREVIEW_MAX_WIDTH:
            new_height = max(1, round(height * (PREVIEW_MAX_WIDTH / width)))
            img = img.resize((PREVIEW_MAX_WIDTH, new_height), Image.Resampling.LANCZOS)

        img.save(dst, format="WEBP", quality=PREVIEW_WEBP_QUALITY, method=6)


def generate_preview_ffmpeg(src: Path, dst: Path) -> None:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("Neither Pillow nor 'ffmpeg' is available to generate WebP previews.")

    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vf",
        f"scale='min({PREVIEW_MAX_WIDTH},iw)':-2",
        "-c:v",
        "libwebp",
        "-quality",
        str(PREVIEW_WEBP_QUALITY),
        str(dst),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def generate_preview(src: Path, dst: Path) -> None:
    if HAS_PILLOW:
        generate_preview_pillow(src, dst)
    else:
        generate_preview_ffmpeg(src, dst)


def convert_depth_background(src: Path, dst: Path) -> None:
    if HAS_PILLOW:
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode != "RGB":
                img = img.convert("RGB")
            img.save(
                dst,
                format="JPEG",
                quality=DEPTH_BG_JPEG_QUALITY,
                subsampling=0,
                optimize=True,
                progressive=True,
            )
    else:
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("Neither Pillow nor 'ffmpeg' is available to convert Depth background.")
        subprocess.run(
            [ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(src), "-q:v", "2", str(dst)],
            capture_output=True,
            text=True,
            check=True,
        )


def convert_depth_foreground(src: Path, dst: Path) -> None:
    if HAS_PILLOW:
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode != "RGBA":
                img = img.convert("RGBA")
            img.save(dst, format="WEBP", quality=DEPTH_FG_WEBP_QUALITY, method=6)
        return

    cwebp_bin = shutil.which("cwebp")
    if cwebp_bin:
        subprocess.run(
            [cwebp_bin, "-quiet", "-q", str(DEPTH_FG_WEBP_QUALITY), "-m", "6", str(src), "-o", str(dst)],
            capture_output=True,
            text=True,
            check=True,
        )
        return

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(src),
                "-c:v",
                "libwebp",
                "-quality",
                str(DEPTH_FG_WEBP_QUALITY),
                str(dst),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return

    raise RuntimeError("Install Pillow (`pip install pillow`) or `cwebp` to convert Depth foregrounds to WebP.")


def compose_root_wallpaper(bg_path: Path, fg_path: Path, dst_path: Path) -> None:
    if HAS_PILLOW:
        with Image.open(bg_path) as bg_raw, Image.open(fg_path) as fg_raw:
            bg = ImageOps.exif_transpose(bg_raw).convert("RGBA")
            fg = ImageOps.exif_transpose(fg_raw).convert("RGBA")
            if fg.size != bg.size:
                fg = fg.resize(bg.size, Image.Resampling.LANCZOS)
            composed = Image.alpha_composite(bg, fg).convert("RGB")
            composed.save(
                dst_path,
                format="JPEG",
                quality=ROOT_COMPOSED_JPEG_QUALITY,
                subsampling=0,
                optimize=True,
                progressive=True,
            )
        return

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(bg_path),
                "-i",
                str(fg_path),
                "-filter_complex",
                "[1:v][0:v]scale2ref[fg][bg];[bg][fg]overlay=0:0",
                "-q:v",
                "2",
                str(dst_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return

    raise RuntimeError("Install Pillow (`pip install pillow`) or `ffmpeg` to compose 2-layer wallpapers.")


def sync_depth_layers(repo_root: Path, depth_dir: Path) -> tuple[dict[str, tuple[str, str]], int, int]:
    """
    Normaliza pares de capas en `Depth/` a `<Stem>_bg.jpg` + `<Stem>_fg.webp`.
    Acepta tanto nombres finales (`_bg.*`, `_fg.*`) como salidas directas (`_1.*`, `_2.*`).
    Si falta el wallpaper unido en la raíz, lo compone primero desde los originales sin recomprimir
    con calidad 95 y chroma 4:4:4 (`subsampling=0`).
    """
    if not depth_dir.exists() or not depth_dir.is_dir():
        return {}, 0, 0

    bg_sources: dict[str, Path] = {}
    fg_sources: dict[str, Path] = {}
    for item in sorted(depth_dir.iterdir(), key=lambda p: p.name):
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.suffix.lower() not in IMAGE_EXTENSIONS:
            continue

        stem = re.sub(r"\s+", "_", item.stem).strip("_")
        bg_match = re.match(r"^(.+)_(?:bg|1)$", stem, flags=re.IGNORECASE)
        fg_match = re.match(r"^(.+)_(?:fg|2)$", stem, flags=re.IGNORECASE)

        if bg_match:
            base_stem = bg_match.group(1)
            # Prioriza fuente nueva sobre el archivo ya convertido si coexisten.
            if base_stem not in bg_sources or item.name != f"{base_stem}_bg.jpg":
                bg_sources[base_stem] = item
        elif fg_match:
            base_stem = fg_match.group(1)
            if base_stem not in fg_sources or item.name != f"{base_stem}_fg.webp":
                fg_sources[base_stem] = item
        else:
            warn(f"Depth: '{item.name}' ignorado (el nombre debe terminar en _bg o _fg).")

    existing_root_stems = {w.stem for w in list_root_wallpapers(repo_root)}
    for base_stem in sorted(bg_sources.keys() | fg_sources.keys()):
        match = None if base_stem in existing_root_stems else similar_name(base_stem, existing_root_stems)
        if match:
            warn(
                f"Depth: no existe el wallpaper '{base_stem}'. ¿Quisiste decir '{match}'? "
                f"Corrige el nombre de las capas o, si es otro fondo, sube también su imagen a la raíz."
            )
        elif base_stem in bg_sources and base_stem in fg_sources:
            if depth_pair_is_valid(base_stem, bg_sources[base_stem], fg_sources[base_stem]):
                continue
        else:
            continue
        bg_sources.pop(base_stem, None)
        fg_sources.pop(base_stem, None)

    for base_stem in sorted(bg_sources.keys() ^ fg_sources.keys()):
        missing = "_fg" if base_stem in bg_sources else "_bg"
        warn(f"Depth: a '{base_stem}' le falta la capa {base_stem}{missing}; no tendrá Depth.")

    # 1) Componer wallpaper completo en la raíz directamente desde los originales (sin doble pérdida).
    composed_count = 0
    for base_stem in sorted(bg_sources.keys() & fg_sources.keys()):
        if base_stem not in existing_root_stems:
            compose_root_wallpaper(bg_sources[base_stem], fg_sources[base_stem], repo_root / f"{base_stem}.jpg")
            composed_count += 1

    # 2) Convertir/optimizar las capas en Depth/.
    converted = 0
    for base_stem, src in sorted(bg_sources.items()):
        target = depth_dir / f"{base_stem}_bg.jpg"
        if src != target:
            convert_depth_background(src, target)
            src.unlink()
            converted += 1
    for base_stem, src in sorted(fg_sources.items()):
        target = depth_dir / f"{base_stem}_fg.webp"
        if src != target:
            convert_depth_foreground(src, target)
            src.unlink()
            converted += 1

    pairs: dict[str, tuple[str, str]] = {}
    for base_stem in sorted(bg_sources.keys() | fg_sources.keys()):
        bg_file = depth_dir / f"{base_stem}_bg.jpg"
        fg_file = depth_dir / f"{base_stem}_fg.webp"
        if bg_file.is_file() and fg_file.is_file():
            pairs[base_stem] = (bg_file.name, fg_file.name)
    return pairs, converted, composed_count


def strip_live_audio(live_dir: Path) -> int:
    """
    Quita el audio a los videos de `Live/`: el fondo nunca suena y solo pesa. La imagen se copia tal cual, sin
    recomprimir. Sin `ffmpeg` y `ffprobe` (al probar en local) no hace nada.
    """
    if not live_dir.is_dir() or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return 0

    stripped = 0
    for item in sorted(live_dir.iterdir(), key=lambda p: p.name):
        if not item.is_file() or item.name.startswith(".") or item.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        output = item.with_name(f".{item.stem}.sin_audio{item.suffix}")
        try:
            audio = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(item)],
                capture_output=True, text=True, check=True,
            ).stdout.strip()
            if not audio:
                continue
            command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(item), "-map", "0:V", "-c", "copy"]
            if item.suffix.lower() != ".webm":
                command += ["-movflags", "+faststart"]
            subprocess.run([*command, str(output)], capture_output=True, text=True, check=True)
            output.replace(item)
            stripped += 1
            annotate("notice", f"Audio quitado: {live_dir.name}/{item.name}")
        except (OSError, subprocess.CalledProcessError) as error:
            warn(f"Live: no se pudo quitar el audio de '{item.name}' ({error}). Se publica como está.")
        finally:
            output.unlink(missing_ok=True)
    return stripped


def sync_live_videos(live_dir: Path, valid_stems: set[str]) -> dict[str, str]:
    """
    Escanea `Live/` y asocia cada `<Stem>.mp4` (o `.mov`/`.webm`) con su wallpaper raíz.
    Solo lectura: los videos se suben ya preparados (loop listo); aquí no se cambian, solo
    se enlazan en `Walls.json`. Lo único que se les quita, antes, es el audio ([strip_live_audio]).
    """
    if not live_dir.exists() or not live_dir.is_dir():
        return {}

    videos: dict[str, str] = {}
    for item in sorted(live_dir.iterdir(), key=lambda p: p.name):
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        if item.stem not in valid_stems:
            warn(f"Live: '{item.name}' ignorado (no existe wallpaper raíz '{item.stem}').{suggestion(item.stem, valid_stems)}")
            continue
        # Si hay varios formatos para el mismo wallpaper, se prefiere .mp4.
        current = videos.get(item.stem)
        if current is None or item.suffix.lower() == ".mp4":
            videos[item.stem] = item.name
    return videos


def sync_variants(variants_dir: Path, valid_stems: set[str]) -> dict[str, str]:
    """
    Escanea `Variants/` y asocia `Variants/<Stem>_Variant.<ext>` como la otra versión (claro/oscuro)
    del wallpaper raíz `<Stem>`. Solo lectura: no convierte, renombra ni borra nada.
    Las variantes no se listan como wallpapers propios en `Walls.json`.
    """
    if not variants_dir.exists() or not variants_dir.is_dir():
        return {}

    variants: dict[str, str] = {}
    for item in sorted(variants_dir.iterdir(), key=lambda p: p.name):
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        base_stem = re.sub(r"_variant$", "", item.stem, flags=re.IGNORECASE)
        if base_stem not in valid_stems:
            warn(f"Variants: '{item.name}' ignorado (no existe wallpaper raíz '{base_stem}').{suggestion(base_stem, valid_stems)}")
            continue
        variants.setdefault(base_stem, item.name)
    return variants


def load_existing_entries(json_path: Path) -> list[dict]:
    if not json_path.exists():
        return []
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def format_entries(entries: list[dict]) -> str:
    """El catálogo como lo deja Prettier, para que al guardarlo en el editor no cambie nada: 2 espacios, los objetos
    abiertos y las listas de números de `depthDefault` en una sola línea."""
    content = json.dumps(entries, indent=2, ensure_ascii=False)
    for entry in entries:
        clock = entry.get("depthDefault")
        if not isinstance(clock, dict):
            continue
        for key, value in clock.items():
            if isinstance(value, list):
                field = json.dumps(key, ensure_ascii=False) + ": "
                spread = json.dumps(value, indent=2, ensure_ascii=False).replace("\n", "\n" + " " * 6)
                content = content.replace(field + spread, field + json.dumps(value, ensure_ascii=False))
    return content + "\n"


def extract_filename_from_url(url: str) -> str:
    if not url:
        return ""
    return unquote(url.rstrip("/").rsplit("/", 1)[-1])


def sync(repo_root: Path, repo_slug: str, branch: str, force_previews: bool) -> None:
    preview_dir = repo_root / PREVIEW_DIR_NAME
    preview_dir.mkdir(exist_ok=True)
    json_path = repo_root / JSON_FILE_NAME

    organize_misplaced_files(repo_root)
    renamed_count = sanitize_wallpaper_filenames(repo_root)
    depth_pairs, converted_depth, composed_depth = sync_depth_layers(repo_root, repo_root / DEPTH_DIR_NAME)
    existing_entries = [entry for entry in load_existing_entries(json_path) if isinstance(entry, dict)]
    listed = {extract_filename_from_url(str(entry.get("url", ""))) for entry in existing_entries}
    wallpapers = drop_repeated_wallpapers(list_root_wallpapers(repo_root), listed)
    wallpapers_by_name = {w.name: w for w in wallpapers}
    expected_previews: set[str] = set()

    # 1. Generate missing, outdated (or forced) previews
    created_previews = 0
    for wall in wallpapers:
        p_name = preview_name_for(wall)
        expected_previews.add(p_name)
        p_path = preview_dir / p_name
        if force_previews or not p_path.exists() or preview_is_stale(repo_root, wall, p_path):
            generate_preview(wall, p_path)
            created_previews += 1

    # 2. Remove orphaned previews
    removed_previews = 0
    for item in preview_dir.iterdir():
        if not item.is_file() or item.name.startswith("."):
            continue
        # Solo se borran miniaturas; una imagen pegada aquí por error ya quedó avisada y se conserva.
        if item.name not in expected_previews and is_thumbnail(item):
            item.unlink()
            removed_previews += 1

    # 2.5 Sync optional Live videos in Live/
    stripped_audio = strip_live_audio(repo_root / LIVE_DIR_NAME)
    live_videos = sync_live_videos(repo_root / LIVE_DIR_NAME, {w.stem for w in wallpapers})

    # 2.6 Sync optional light/dark variants in Variants/
    variant_images = sync_variants(repo_root / VARIANTS_DIR_NAME, {w.stem for w in wallpapers})

    # 3. Rebuild Walls.json preserving existing order & custom metadata
    repo_url = f"https://raw.githubusercontent.com/{repo_slug}"
    versions = replaced_versions(repo_root)

    def link(*parts: str) -> str:
        ref = versions.get("/".join(parts), branch)
        return "/".join([repo_url, ref, *(quote(part) for part in parts)])


    ordered_existing: list[tuple[str, dict]] = []
    seen_names: set[str] = set()

    # La misma imagen con otra extensión (`Nombre.jpg` → `Nombre.jpeg`) sigue siendo ese fondo: conserva sitio y datos.
    name_by_stem = {w.stem: w.name for w in wallpapers}

    for entry in existing_entries:
        filename = extract_filename_from_url(str(entry.get("url", "")))
        clean_stem = re.sub(r"\s+", "_", os.path.splitext(filename)[0]).strip("_")
        current = filename if filename in wallpapers_by_name else name_by_stem.get(clean_stem)
        if current and current not in seen_names:
            seen_names.add(current)
            ordered_existing.append((current, entry))

    new_wallpapers = [w.name for w in wallpapers if w.name not in seen_names]

    def build_entry(filename: str, previous: dict | None = None) -> dict:
        wall = wallpapers_by_name[filename]
        p_name = preview_name_for(wall)
        result: dict = {}
        result["name"] = (previous.get("name") if previous else "") or display_name(wall.stem)
        result["author"] = previous.get("author", "") if previous else ""
        if previous and "collections" in previous:
            result["collections"] = previous["collections"]
        result["url"] = link(filename)
        result["thumbnail"] = link(PREVIEW_DIR_NAME, p_name)
        depth_pair = depth_pairs.get(wall.stem)
        if depth_pair:
            bg_name, fg_name = depth_pair
            result["backgroundUrl"] = link(DEPTH_DIR_NAME, bg_name)
            result["foregroundUrl"] = link(DEPTH_DIR_NAME, fg_name)
        live_name = live_videos.get(wall.stem)
        if live_name:
            result["liveUrl"] = link(LIVE_DIR_NAME, live_name)
        variant_name = variant_images.get(wall.stem)
        if variant_name:
            result["variantUrl"] = link(VARIANTS_DIR_NAME, variant_name)
        result["downloadable"] = previous.get("downloadable", True) if previous else True
        if previous:
            for key, value in previous.items():
                if key in ("backgroundUrl", "foregroundUrl", "liveUrl", "variantUrl"):
                    continue
                if key not in result:
                    result[key] = value
        return result

    final_entries = [build_entry(name) for name in new_wallpapers] + [
        build_entry(name, prev) for name, prev in ordered_existing
    ]

    new_json_content = format_entries(final_entries)
    if not json_path.exists() or json_path.read_text(encoding="utf-8") != new_json_content:
        json_path.write_text(new_json_content, encoding="utf-8")

    print(
        f"Synced {len(final_entries)} wallpapers "
        f"(new: {len(new_wallpapers)}, moved: {len(moved_files)}, renamed: {renamed_count}, "
        f"previews generated: {created_previews}, orphaned previews removed: {removed_previews}, "
        f"depth pairs: {len(depth_pairs)}, depth assets converted: {converted_depth}, "
        f"root wallpapers composed: {composed_depth}, live videos: {len(live_videos)}, audio removed: {stripped_audio}, variants: {len(variant_images)}, "
        f"pending warnings: {len(pending_warnings)})."
    )
    write_action_report()


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync wallpaper previews and Walls.json.")
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY", "EdzonDiaz/Wallpapers"),
        help="GitHub repository slug (owner/repo).",
    )
    parser.add_argument(
        "--branch",
        default="main",
        help="Target branch name.",
    )
    parser.add_argument(
        "--force-previews",
        action="store_true",
        help="Regenerate all preview thumbnails even if they already exist.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    sync(repo_root, args.repo, args.branch, args.force_previews)
    return 0


if __name__ == "__main__":
    sys.exit(main())

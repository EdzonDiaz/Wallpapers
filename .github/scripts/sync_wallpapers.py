#!/usr/bin/env python3
"""Sync Preview thumbnails and Walls.json for Blueprint/Frames dashboard."""

from __future__ import annotations

import argparse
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
JSON_FILE_NAME = "Walls.json"
PREVIEW_MAX_WIDTH = 600
PREVIEW_WEBP_QUALITY = 80
DEPTH_BG_JPEG_QUALITY = 92
DEPTH_FG_WEBP_QUALITY = 90
ROOT_COMPOSED_JPEG_QUALITY = 95
LIVE_LOOP_MARKER = "vectra_loop_v1"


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
        if item.suffix.lower() in IMAGE_EXTENSIONS:
            wallpapers.append(item)
    return sorted(wallpapers, key=lambda p: natural_sort_key(p.name), reverse=True)


def preview_name_for(wallpaper: Path) -> str:
    return f"{wallpaper.stem}.webp"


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

    # 1) Componer wallpaper completo en la raíz directamente desde los originales (sin doble pérdida).
    existing_root_stems = {w.stem for w in list_root_wallpapers(repo_root)}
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


def optimize_live_video(src: Path, dst: Path) -> bool:
    """Quita pista de audio y aplica +faststart sin recomprimir el video (copia sin pérdida)."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        if src != dst:
            shutil.move(str(src), str(dst))
            return True
        return False

    has_audio = False
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        probe = subprocess.run(
            [ffprobe_bin, "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(src)],
            capture_output=True,
            text=True,
            check=False,
        )
        has_audio = bool(probe.stdout.strip())

    if src == dst and not has_audio:
        return False

    tmp_dst = dst.with_name(f".{dst.stem}_opt.mp4")
    cmd = [ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(src), "-an", "-movflags", "+faststart"]
    if src.suffix.lower() == ".mp4":
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20"]
    cmd.append(str(tmp_dst))
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    tmp_dst.replace(dst)
    if src != dst and src.exists():
        src.unlink()
    return True


def is_already_boomerang_loop(video_path: Path) -> bool:
    """Detecta la etiqueta de metadatos `vectra_loop_v1` para no volver a procesar un video ya loopeado."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return False
    probe = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format_tags=comment",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return LIVE_LOOP_MARKER in probe.stdout


def build_boomerang_loop(src: Path, dst: Path) -> None:
    """Crea un bucle continuo ping-pong sin duplicar los fotogramas de vuelta, sin audio y marcado con `vectra_loop_v1`."""
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    if not ffmpeg_bin or not ffprobe_bin:
        raise RuntimeError("Both 'ffmpeg' and 'ffprobe' are required to build boomerang Live loops.")

    probe = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_packets",
            "-show_entries",
            "stream=nb_read_packets",
            "-of",
            "csv=p=0",
            str(src),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    nb_frames = int(probe.stdout.strip().splitlines()[0])
    if nb_frames < 4:
        raise RuntimeError(f"Video {src.name} has too few frames ({nb_frames}) for boomerang loop.")

    end_frame = nb_frames - 1
    tmp_dst = dst.with_name(f".{dst.stem}_loop.mp4")
    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-filter_complex",
        f"[0:v]split[fwd][rev_in];[rev_in]reverse,trim=start_frame=1:end_frame={end_frame},setpts=PTS-STARTPTS[rev];[fwd][rev]concat=n=2:v=1:a=0[v]",
        "-map",
        "[v]",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
        "-preset",
        "slow",
        "-movflags",
        "+faststart",
        "-metadata",
        f"comment={LIVE_LOOP_MARKER}",
        str(tmp_dst),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    tmp_dst.replace(dst)
    if src != dst and src.exists():
        src.unlink()


def sync_live_videos(live_dir: Path, valid_stems: set[str]) -> tuple[dict[str, str], int]:
    """
    Escanea `Live/` para asociar `<Stem>.mp4` con su wallpaper raíz:
    - Cualquier video nuevo (sin marca `vectra_loop_v1`) se convierte automáticamente una sola vez
      en bucle continuo boomerang sin audio y queda marcado para nunca re-procesarse.
    - También acepta `<Stem>_raw.*` por compatibilidad.
    """
    if not live_dir.exists() or not live_dir.is_dir():
        return {}, 0

    optimized = 0
    videos: dict[str, str] = {}
    for item in sorted(live_dir.iterdir(), key=lambda p: p.name):
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.suffix.lower() not in VIDEO_EXTENSIONS:
            continue

        clean_stem = re.sub(r"\s+", "_", item.stem).strip("_")
        base_stem = re.sub(r"_raw$", "", clean_stem, flags=re.IGNORECASE)
        if base_stem not in valid_stems:
            continue

        target = live_dir / f"{base_stem}.mp4"
        if item == target and is_already_boomerang_loop(item):
            videos[base_stem] = target.name
            continue

        build_boomerang_loop(item, target)
        optimized += 1
        if target.is_file():
            videos[base_stem] = target.name
    return videos, optimized


def load_existing_entries(json_path: Path) -> list[dict]:
    if not json_path.exists():
        return []
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def extract_filename_from_url(url: str) -> str:
    if not url:
        return ""
    return unquote(url.rstrip("/").rsplit("/", 1)[-1])


def sync(repo_root: Path, repo_slug: str, branch: str, force_previews: bool) -> None:
    preview_dir = repo_root / PREVIEW_DIR_NAME
    preview_dir.mkdir(exist_ok=True)
    json_path = repo_root / JSON_FILE_NAME

    renamed_count = sanitize_wallpaper_filenames(repo_root)
    depth_pairs, converted_depth, composed_depth = sync_depth_layers(repo_root, repo_root / DEPTH_DIR_NAME)
    wallpapers = list_root_wallpapers(repo_root)
    wallpapers_by_name = {w.name: w for w in wallpapers}
    expected_previews: set[str] = set()

    # 1. Generate missing (or forced) previews
    created_previews = 0
    for wall in wallpapers:
        p_name = preview_name_for(wall)
        expected_previews.add(p_name)
        p_path = preview_dir / p_name
        if force_previews or not p_path.exists():
            generate_preview(wall, p_path)
            created_previews += 1

    # 2. Remove orphaned previews
    removed_previews = 0
    for item in preview_dir.iterdir():
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.name not in expected_previews:
            item.unlink()
            removed_previews += 1

    # 2.5 Sync optional Live videos in Live/
    live_videos, optimized_live = sync_live_videos(repo_root / LIVE_DIR_NAME, {w.stem for w in wallpapers})

    # 3. Rebuild Walls.json preserving existing order & custom metadata
    base_url = f"https://raw.githubusercontent.com/{repo_slug}/{branch}"
    existing_entries = load_existing_entries(json_path)

    ordered_existing: list[tuple[str, dict]] = []
    seen_names: set[str] = set()

    for entry in existing_entries:
        if not isinstance(entry, dict):
            continue
        filename = extract_filename_from_url(str(entry.get("url", "")))
        if filename in wallpapers_by_name and filename not in seen_names:
            seen_names.add(filename)
            ordered_existing.append((filename, entry))
        elif " " in filename:
            stem, ext = os.path.splitext(filename)
            clean_filename = f"{re.sub(r'\\s+', '_', stem).strip('_')}{ext.lower()}"
            if clean_filename in wallpapers_by_name and clean_filename not in seen_names:
                seen_names.add(clean_filename)
                ordered_existing.append((clean_filename, entry))

    new_wallpapers = [w.name for w in wallpapers if w.name not in seen_names]

    def build_entry(filename: str, previous: dict | None = None) -> dict:
        wall = wallpapers_by_name[filename]
        p_name = preview_name_for(wall)
        result: dict = {}
        result["name"] = previous.get("name", "") if previous else ""
        result["author"] = previous.get("author", "") if previous else ""
        if previous and "collections" in previous:
            result["collections"] = previous["collections"]
        result["url"] = f"{base_url}/{quote(filename)}"
        result["thumbnail"] = f"{base_url}/{PREVIEW_DIR_NAME}/{quote(p_name)}"
        depth_pair = depth_pairs.get(wall.stem)
        if depth_pair:
            bg_name, fg_name = depth_pair
            result["backgroundUrl"] = f"{base_url}/{DEPTH_DIR_NAME}/{quote(bg_name)}"
            result["foregroundUrl"] = f"{base_url}/{DEPTH_DIR_NAME}/{quote(fg_name)}"
        live_name = live_videos.get(wall.stem)
        if live_name:
            result["liveUrl"] = f"{base_url}/{LIVE_DIR_NAME}/{quote(live_name)}"
        result["downloadable"] = previous.get("downloadable", True) if previous else True
        if previous:
            for key, value in previous.items():
                if key in ("backgroundUrl", "foregroundUrl", "liveUrl"):
                    continue
                if key not in result:
                    result[key] = value
        return result

    final_entries = [build_entry(name) for name in new_wallpapers] + [
        build_entry(name, prev) for name, prev in ordered_existing
    ]

    new_json_content = json.dumps(final_entries, indent=4, ensure_ascii=False) + "\n"
    if not json_path.exists() or json_path.read_text(encoding="utf-8") != new_json_content:
        json_path.write_text(new_json_content, encoding="utf-8")

    print(
        f"Synced {len(final_entries)} wallpapers "
        f"(new: {len(new_wallpapers)}, renamed: {renamed_count}, "
        f"previews generated: {created_previews}, orphaned previews removed: {removed_previews}, "
        f"depth pairs: {len(depth_pairs)}, depth assets converted: {converted_depth}, "
        f"root wallpapers composed: {composed_depth}, live videos: {len(live_videos)}, "
        f"live optimized: {optimized_live})."
    )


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

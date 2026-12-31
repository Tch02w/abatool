"""Bound the host's image work independently of the number of Abaqus processes."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import psutil
from PIL import Image, ImageChops

GIF_COMPARE_ROWS = 256


def no_check() -> None:
    """Standalone exporters have no batch controller."""


def can_overlap_image_checks(size: tuple[int, int]) -> bool:
    """Recheck capacity before reusing a finished encoder for validation."""
    if (os.process_cpu_count() or 1) < 4:
        return False
    try:
        # Two members can be processing PNGs. Retain a full image allowance
        # for validation even when encoding needed smaller comparison buffers.
        required = (16 << 20) + 32 * size[0] * size[1]
        return required <= psutil.virtual_memory().available // 16
    except (OSError, psutil.Error):
        return False


def image_worker_limit(root: Path, originals: set[str], check_cancelled: Callable[[], None]) -> int:
    """Estimate from actual PNG dimensions, including exports requested in mm."""
    cpus = os.process_cpu_count() or 1
    limit = min(4, cpus, len(originals))
    if limit < 2:
        return 1
    try:
        budget = min(256 << 20, psutil.virtual_memory().available // 8)
    except (OSError, psutil.Error):
        return 1
    # Allow for decoder, palette conversion, comparison and compositing buffers.
    # This is a scheduling estimate, not a substitute for full PNG validation.
    for name in originals:
        check_cancelled()
        with (root / name).open("rb") as stream:
            header = stream.read(24)
        if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            return 1
        pixels = int.from_bytes(header[16:20], "big") * int.from_bytes(header[20:24], "big")
        limit = min(limit, budget // ((16 << 20) + 32 * pixels))
        if limit < 2:
            return 1
    return limit


def map_images[T, R](workers: int, action: Callable[[T], R], jobs: Iterable[T]) -> Iterator[R]:
    """Keep the submission queue small even for many thousands of frames."""
    if workers <= 1:
        yield from map(action, jobs)
        return
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="image-export") as pool:
        yield from pool.map(action, jobs, buffersize=2 * workers)


def background_alpha(rgb: Image.Image) -> Image.Image:
    """A pixel is transparent iff min(R, G, B) >= 250."""
    red, green, blue = rgb.split()
    minimum = ImageChops.darker(ImageChops.darker(red, green), blue)
    return minimum.point([255] * 250 + [0] * 6)


def transparent_png(source: Path | BytesIO, target: Path) -> None:
    """Make a separate copy without changing the RGB samples."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image, image.convert("RGB") as rgb:
        rgb.putalpha(background_alpha(rgb))
        # As with the old RGBA array, do not inherit the original transparency
        # index, palette or other encoder options from a CAE PNG.
        rgb.info.clear()
        rgb.save(target)

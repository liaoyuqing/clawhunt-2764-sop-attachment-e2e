"""Rebuild the committed JPEG fixture and verify its digest.

The fixture is committed as bytes, so nothing has to be regenerated to run the suite.
This script exists so its provenance is auditable: the image is drawn from a fixed
pattern and a fixed linear-congruential stream (no randomness, no clock, no network),
and encoded with every parameter that can move a byte pinned below.

Usage:  python scripts/gen_fixture.py [--write]

Exit code 0 means the bytes it just produced carry exactly the digest pinned in
tests/e2e/fixtures/sop_fixture.py. Without --write it only checks; it never touches the
committed file.
"""
from __future__ import annotations

import hashlib
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, __version__ as PILLOW_VERSION

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "tests" / "fixtures" / "gift-package-200k.jpg"

# Every parameter that can move a byte is pinned here.
WIDTH = 900
HEIGHT = 700
MODE = "RGB"
QUALITY = 95
SUBSAMPLING = 0
OPTIMIZE = False
PROGRESSIVE = False
Y_BAND = 40
X_BAND = 40
NOISE_MOD = 32
LCG_SEED = 20261129
LCG_A = 1103515245
LCG_C = 12345
PILLOW_TESTED = "13.0.0"

EXPECTED_SHA256 = "0a4121624797134dfb8683903c1f0ffcf81cd422f2f3fffe542b187836e226b1"
EXPECTED_SIZE = 204584


def noise_stream(seed: int):
    """Deterministic 8-bit stream: one integer of state, identical on any platform."""
    state = seed & 0xFFFFFFFF
    while True:
        state = (LCG_A * state + LCG_C) & 0xFFFFFFFF
        yield (state >> 16) & 0xFF


def build() -> bytes:
    image = Image.new(MODE, (WIDTH, HEIGHT), (247, 245, 240))
    stream = noise_stream(LCG_SEED)
    pixels = image.load()
    for y in range(HEIGHT):
        row_base = 226 - (y // Y_BAND) * 3 if (y // Y_BAND) % 2 == 0 else None
        for x in range(WIDTH):
            base = row_base if row_base is not None else 200 + (x // X_BAND) * 2
            grain = next(stream) % NOISE_MOD
            pixels[x, y] = (
                min(255, base + grain),
                min(255, max(0, base - 6 + grain)),
                max(0, base - 18 + grain),
            )
    draw = ImageDraw.Draw(image)
    draw.rectangle([120, 150, WIDTH - 120, HEIGHT - 190], fill=(30, 96, 138))
    draw.rectangle([120, 150, WIDTH - 120, 210], fill=(14, 58, 88))
    draw.rectangle([210, 250, WIDTH - 210, HEIGHT - 250], fill=(214, 168, 74))
    draw.rectangle([WIDTH // 2 - 18, 250, WIDTH // 2 + 18, HEIGHT - 250], fill=(150, 108, 40))
    draw.rectangle([210, HEIGHT // 2 - 18, WIDTH - 210, HEIGHT // 2 + 18], fill=(150, 108, 40))
    draw.rectangle([60, HEIGHT - 150, WIDTH - 60, HEIGHT - 60], fill=(255, 255, 255))
    for row in range(4):
        top = HEIGHT - 132 + row * 20
        draw.rectangle([90, top, 90 + 420 - row * 40, top + 10], fill=(120, 126, 132))
    buffer = io.BytesIO()
    image.save(
        buffer,
        format="JPEG",
        quality=QUALITY,
        subsampling=SUBSAMPLING,
        optimize=OPTIMIZE,
        progressive=PROGRESSIVE,
    )
    return buffer.getvalue()


def main() -> int:
    payload = build()
    digest = hashlib.sha256(payload).hexdigest()
    print(f"pillow        {PILLOW_VERSION} (pinned at {PILLOW_TESTED})")
    print(
        "parameters    "
        f"{WIDTH}x{HEIGHT} {MODE} quality={QUALITY} subsampling={SUBSAMPLING} "
        f"optimize={OPTIMIZE} progressive={PROGRESSIVE} "
        f"y_band={Y_BAND} x_band={X_BAND} noise_mod={NOISE_MOD} lcg_seed={LCG_SEED}"
    )
    print(f"bytes         {len(payload)} (expected {EXPECTED_SIZE})")
    print(f"sha256        {digest}")
    print(f"expected      {EXPECTED_SHA256}")
    match = digest == EXPECTED_SHA256 and len(payload) == EXPECTED_SIZE
    print(f"reproducible  {match}")
    if "--write" in sys.argv:
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        TARGET.write_bytes(payload)
        print(f"written       {TARGET}")
    return 0 if match else 1


if __name__ == "__main__":
    raise SystemExit(main())

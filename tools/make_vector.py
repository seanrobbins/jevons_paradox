#!/usr/bin/env python3
"""Create a simplified vector (SVG) version of PSM_V11_D660_William_Stanley_Jevons.jpg.

Pipeline:
  1. Global pass: blur + threshold merges the engraving's stipple/hatch texture
     into solid black masses (hair, beard, coat).
  2. Face pass: lighter blur + higher threshold inside an elliptical face mask
     recovers the faint nose/cheek stipple shading. (No median filter here --
     it would erase the thin stipple dots.)
  3. potrace traces the binary mask into smooth bezier paths; --turdsize
     removes leftover isolated stipple specks.

Usage: python3 tools/make_vector.py [output.svg]
Requires: potrace (brew install potrace), Pillow.
"""
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

SRC = "PSM_V11_D660_William_Stanley_Jevons.jpg"


def main(out_path: str = "PSM_V11_D660_William_Stanley_Jevons.svg") -> None:
    im = Image.open(SRC).convert("L")

    # Global: merge texture into solid masses
    g = im.filter(ImageFilter.GaussianBlur(3.0)).point(lambda p: 0 if p < 130 else 255, "L")

    # Face region: light blur + high threshold to catch faint nose/cheek stipple
    face = im.filter(ImageFilter.GaussianBlur(2.0)).point(lambda p: 0 if p < 235 else 255, "L")

    # Elliptical mask over the face (forehead to chin)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse([350, 380, 860, 1020], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(15))

    bw = Image.composite(face, g, mask).point(lambda p: 0 if p < 128 else 255, "L").convert("1")
    pbm = "/tmp/jevons_vector.pbm"
    bw.save(pbm)

    subprocess.run(
        ["potrace", "-s", pbm, "-o", out_path,
         "--turdsize", "50", "--alphamax", "1.0", "--opttolerance", "0.2"],
        check=True,
    )

    # potrace emits pixel-sized pt dimensions; make them unitless (px) instead
    with open(out_path) as f:
        svg = f.read()
    svg = re.sub(r'width="[\d.]+[a-z]*"', f'width="{im.width}"', svg, count=1)
    svg = re.sub(r'height="[\d.]+[a-z]*"', f'height="{im.height}"', svg, count=1)
    with open(out_path, "w") as f:
        f.write(svg)

    print(f"wrote {out_path}")


if __name__ == "__main__":
    main(*sys.argv[1:])
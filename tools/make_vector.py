#!/usr/bin/env python3
"""Create a simplified vector (SVG) version of PSM_V11_D660_William_Stanley_Jevons.jpg.

Pipeline:
  1. Global pass: blur + threshold merges the engraving's stipple/hatch texture
     into solid black masses (hair, beard, coat).
  2. Face pass: lighter blur + higher threshold inside an elliptical face mask
     recovers the faint nose/cheek stipple shading. (No median filter here --
     it would erase the thin stipple dots.)
  3. The lit lower-lip patch is carved out of the ink so the lips stay a
     clean white shape inside the black beard.
  4. potrace traces the binary mask into smooth bezier paths; --turdsize
     removes leftover isolated stipple specks.

Usage: python3 tools/make_vector.py [output.svg]
Requires: potrace (brew install potrace), Pillow.
"""
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

SRC = "PSM_V11_D660_William_Stanley_Jevons.jpg"
LIPS_BOX = (490, 935, 600, 1005)       # lit lower-lip patch
PAPER = "#F8F0E0"                      # warm paper off-white background


def main(out_path: str = "PSM_V11_D660_William_Stanley_Jevons.svg") -> None:
    im = Image.open(SRC).convert("L")

    # Global: merge texture into solid masses
    g = im.filter(ImageFilter.GaussianBlur(3.0)).point(lambda p: 0 if p < 130 else 255, "L")

    # Face region: light blur + high threshold to catch faint nose/cheek stipple
    face = im.filter(ImageFilter.GaussianBlur(2.0)).point(lambda p: 0 if p < 235 else 255, "L")

    # eyes/brows: same simplification as the color version -- inside the eye
    # band a stricter threshold keeps the shapes solid instead of mottled
    band = Image.new("L", im.size, 0)
    ImageDraw.Draw(band).rectangle([360, 560, 880, 780], fill=255)
    band = band.filter(ImageFilter.GaussianBlur(10))
    face_simple = im.filter(ImageFilter.GaussianBlur(2.0)).point(lambda p: 0 if p < 200 else 255, "L")
    face = Image.composite(face_simple, face, band)

    # Elliptical mask over the face (forehead to chin)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse([350, 380, 860, 1020], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(15))

    bw = Image.composite(face, g, mask).point(lambda p: 0 if p < 128 else 255, "L")

    # carve the lit lower-lip patch out of the ink (dilated so the stipple
    # holes close into one solid lip shape)
    tone2 = im.filter(ImageFilter.GaussianBlur(2.0))
    lips = (tone2.point(lambda p: 255 if p > 200 else 0, "L")
            .filter(ImageFilter.MaxFilter(9))
            # closing: fill the dark mouth-line wedge at the lip's vertical
            # center (the color version hides it under tan shadow; here it
            # would trace as a black notch, so close it shut)
            .filter(ImageFilter.MaxFilter(15))
            .filter(ImageFilter.MinFilter(15))
            .crop(LIPS_BOX))
    lips_full = Image.new("L", im.size, 0)
    lips_full.paste(lips, (LIPS_BOX[0], LIPS_BOX[1]))
    bw = Image.composite(Image.new("L", im.size, 255), bw, lips_full)

    bw = bw.convert("1")
    pbm = "/tmp/jevons_vector.pbm"
    bw.save(pbm)

    subprocess.run(
        ["potrace", "-s", pbm, "-o", out_path,
         "--turdsize", "50", "--alphamax", "1.0", "--opttolerance", "0.2"],
        check=True,
    )

    # potrace emits pixel-sized pt dimensions; make them unitless (px) and
    # lay the warm paper off-white underneath the black ink
    with open(out_path) as f:
        svg = f.read()
    svg = re.sub(r'width="[\d.]+[a-z]*"', f'width="{im.width}"', svg, count=1)
    svg = re.sub(r'height="[\d.]+[a-z]*"', f'height="{im.height}"', svg, count=1)
    svg = svg.replace(
        "</metadata>",
        f'</metadata>\n<rect width="{im.width}" height="{im.height}" fill="{PAPER}"/>',
        1,
    )
    with open(out_path, "w") as f:
        f.write(svg)

    print(f"wrote {out_path}")


if __name__ == "__main__":
    main(*sys.argv[1:])
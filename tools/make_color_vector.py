#!/usr/bin/env python3
"""Create a flat-color vector (SVG) portrait of William Stanley Jevons.

Segments the source engraving into semantic regions and traces each with
potrace, assigning a flat color:

  background  warm paper white
  coat        charcoal
  hair/beard  dark brown (incl. brows/eyes/mustache)
  skin        warm skin tone
  skin shadow darker skin tone (nose/cheek stipple shading)
  lower lip   hand-drawn crescent in a lit skin tone (no red)

Usage: python3 tools/make_color_vector.py [output.svg]
Requires: potrace (brew install potrace), Pillow.
"""
import re
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SRC = "PSM_V11_D660_William_Stanley_Jevons.jpg"
W, H = 1280, 1711

PALETTE = {
    "background": "#FBF8F1",
    "coat": "#3A3733",
    "hair": "#4A3423",
    "skin": "#EFC9A4",
    "shadow": "#D8A87C",
    "features": "#3E2C1D",
    "lip": "#F2CDA3",
}

FACE_ELLIPSE = [350, 380, 860, 1020]   # forehead to chin
HEAD_ELLIPSE = [320, 100, 1060, 1260]  # hair + beard zone (vs coat)
LIPS_BOX = (490, 935, 600, 1005)       # lit lower-lip patch


def ellipse_mask(size, box, blur=15):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).ellipse(box, fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur)).point(lambda p: 255 if p > 128 else 0, "L")


def save_pbm(mask, path):
    # mask: 255 = region to fill; potrace traces black, so invert first
    mask.point(lambda p: 0 if p > 128 else 255, "L").convert("1").save(path)


def trace(mask, pbm_path, color):
    save_pbm(mask, pbm_path)
    svg_path = pbm_path.replace(".pbm", ".svg")
    subprocess.run(
        ["potrace", "-s", pbm_path, "-o", svg_path,
         "--turdsize", "40", "--alphamax", "1.0", "--opttolerance", "0.2"],
        check=True,
    )
    with open(svg_path) as f:
        content = f.read()
    # keep potrace's whole <g> (its transform maps 0.1px units to viewBox),
    # only swap the fill color
    m = re.search(r"<g .*?</g>", content, re.S)
    if not m:
        return ""
    return m.group(0).replace('fill="#000000"', f'fill="{color}"')


def main(out_path: str = "PSM_V11_D660_William_Stanley_Jevons_color.svg") -> None:
    im = Image.open(SRC).convert("L")
    tone3 = im.filter(ImageFilter.GaussianBlur(3.0))
    tone2 = im.filter(ImageFilter.GaussianBlur(2.0))

    dark = tone3.point(lambda p: 255 if p < 130 else 0, "L")
    mid = tone3.point(lambda p: 255 if 130 <= p < 232 else 0, "L")
    light = tone3.point(lambda p: 255 if p >= 232 else 0, "L")

    face = ellipse_mask(im.size, FACE_ELLIPSE)
    head = ellipse_mask(im.size, HEAD_ELLIPSE)

    def and_mask(a, b):
        return Image.composite(a, Image.new("L", im.size, 0), b)

    # the engraving's lit lip patch is neither dark nor skin: keep the mouth
    # area out of skin/shadow, fold it into the beard, and let the hand-drawn
    # lip be the only thing there (no halo, no paper background showing)
    lip_region = ellipse_mask(im.size, [488, 940, 600, 996], blur=3)
    inv_lip = lip_region.point(lambda p: 255 - p, "L")
    dark_with_mouth = ImageChops.lighter(dark, lip_region)

    coat = and_mask(dark, head.point(lambda p: 255 - p, "L"))          # dark outside head
    hair = and_mask(dark_with_mouth, head)                             # dark inside head
    skin = and_mask(and_mask(light, face), inv_lip)                    # light inside face
    shadow = and_mask(and_mask(mid, face), inv_lip)                    # mid tone inside face
    # Solid brows/eyes: lighter threshold inside a band across the eye line,
    # so stipple holes don't leave skin-colored gaps in the features
    brow_band = Image.new("L", im.size, 0)
    ImageDraw.Draw(brow_band).rectangle([360, 560, 880, 780], fill=255)
    brow_band = brow_band.filter(ImageFilter.GaussianBlur(10))
    features = and_mask(
        tone3.point(lambda p: 255 if p < 200 else 0, "L"), and_mask(face, brow_band)
    )

    # lip shape: the engraving's lit lower-lip patch, dilated so the stipple
    # holes close into one solid shape, filled with the lit skin tone
    lips_small = (tone2.point(lambda p: 255 if p > 200 else 0, "L")
                  .filter(ImageFilter.MaxFilter(9)).crop(LIPS_BOX))
    lips = Image.new("L", im.size, 0)
    lips.paste(lips_small, (LIPS_BOX[0], LIPS_BOX[1]))

    layers = [
        ("coat", coat),
        ("hair", hair),
        ("skin", skin),
        ("shadow", shadow),
        ("features", features),
        ("lip", lips),
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        f"<!-- Stylized color vector trace of {SRC} (potrace) -->",
        f'<rect width="{W}" height="{H}" fill="{PALETTE["background"]}"/>',
    ]
    for name, mask in layers:
        group = trace(mask, f"/tmp/jevons_color_{name}.pbm", PALETTE[name])
        if group:
            parts.append(group)
    parts.append("</svg>")

    with open(out_path, "w") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main(*sys.argv[1:])
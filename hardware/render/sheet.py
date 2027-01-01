# SPDX-License-Identifier: MIT
"""Pictures of several shapes on one sheet, a row each:  python3 sheet.py OUT.png DIR WIDTH SHOT,SHOT.. NAME="what it is" ...   takes DIR/NAME-SHOT.png"""
import sys

from PIL import Image, ImageDraw, ImageFont

out, folder, width, shots, *rows = sys.argv[1:]
width, shots, rows = int(width), shots.split(','), [r.split('=') for r in rows]
high = width * 11 // 16
font = lambda px: ImageFont.truetype('DejaVuSans.ttf', px)
sheet = Image.new('RGB', (width * len(shots), high * len(rows)))
draw = ImageDraw.Draw(sheet)
for j, (name, text) in enumerate(rows):
    for i, shot in enumerate(shots):
        sheet.paste(Image.open(f'{folder}/{name}-{shot}.png').convert('RGB').resize((width, high), Image.LANCZOS), (i * width, j * high))
    draw.text((width * .025, high * (j + .03)), name, '#16181c', font(width // 27))
    draw.text((width * .025, high * (j + .1)), text, '#30343a', font(width // 48))
sheet.save(out)

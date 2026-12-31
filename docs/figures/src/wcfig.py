# SPDX-License-Identifier: CERN-OHL-S-2.0
"""What the figures of the documentation share: colours, boxes, arrows, writing the SVG. Plain Python.

Each figure is a script beside this file; `python3 docs/figures/src/all.py` draws them all into docs/figures/.
Units are pixels at full size; a figure is 880 wide, the width of a page on GitHub. It brings its own light card, so that it
reads on a light and on a dark page. A text too wide for its box is reported."""
import sys
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parents[1]
INK, SOFT, CARD, FRAME = "#22272e", "#5b6470", "#fbfaf7", "#d9d5cc"
KIND = {                      # fill, edge
    "sound": ("#d6e6f7", "#3b76b0"), "digital": ("#d9efdc", "#3f8a55"), "compute": ("#e6def5", "#7657ad"),
    "power": ("#fbe7c2", "#b57a17"), "bad": ("#f8d9d5", "#b8433a"), "plain": ("#ecebe7", "#7d8590"), "none": ("none", "none")}


class Fig:
    def __init__(self, name, height, title, width=880):
        self.name, self.w, self.h, self.title, self.out = name, width, height, title, []

    def text(self, x, y, s, size=14, color=INK, anchor="start", bold=False, italic=False):
        style = (' font-weight="600"' if bold else "") + (' font-style="italic"' if italic else "")
        self.out.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{style}>{escape(s)}</text>')

    def rect(self, x, y, w, h, kind="plain", r=6, dash=False, fill=None, width=1.4):
        f, e = KIND[kind]
        self.out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r}" fill="{fill or f}" stroke="{e}" stroke-width="{width}"'
                        + (' stroke-dasharray="5 4"' if dash else "") + "/>")

    def box(self, x, y, w, h, lines, kind="plain", size=14, dash=False):
        """A box with centred text; the first line is bold."""
        self.rect(x, y, w, h, kind, dash=dash)
        lines = [lines] if isinstance(lines, str) else lines
        step = size * 1.3
        top = y + h / 2 - step * (len(lines) - 1) / 2 + size * .35
        for i, s in enumerate(lines):
            z = size if i == 0 else size - 1.5
            if len(s) * z * .55 > w - 6:
                print(f"{self.name}: wide by {len(s) * z * .55 - w + 6:.0f}: {s}", file=sys.stderr)
            self.text(x + w / 2, top + i * step, s, z, INK if i == 0 else SOFT, "middle", bold=i == 0)
        return x, y, w, h

    def group(self, x, y, w, h, label, kind="plain"):
        self.rect(x, y, w, h, kind, r=10, fill="#ffffff", width=1.2, dash=True)
        self.text(x + 12, y + 20, label, 13.5, KIND[kind][1], bold=True)

    def line(self, points, color=SOFT, width=1.8, dash=False, head=False, tail=False):
        p = " ".join(f"{a:g},{b:g}" for a, b in points)
        ends = (' marker-end="url(#head)"' if head else "") + (' marker-start="url(#head)"' if tail else "")
        self.out.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}"{ends}' + (' stroke-dasharray="6 4"' if dash else "") + "/>")

    def arrow(self, points, label=None, at=None, anchor="middle", both=False, dash=False, color=SOFT):
        self.line(points, color, head=True, tail=both, dash=dash)
        if label:
            (x0, y0), (x1, y1) = points[0], points[-1]
            x, y = at or ((x0 + x1) / 2, (y0 + y1) / 2 - 7)
            for i, s in enumerate([label] if isinstance(label, str) else label):
                self.text(x, y + 15 * i, s, 12, SOFT, anchor)

    def save(self):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
                f'font-family="Helvetica, Arial, sans-serif" role="img">\n<title>{escape(self.title)}</title>\n'
                '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M0 0L10 5L0 10z" fill="{SOFT}"/></marker></defs>\n'
                f'<rect x="1" y="1" width="{self.w - 2}" height="{self.h - 2}" rx="12" fill="{CARD}" stroke="{FRAME}"/>\n')
        (OUT / f"{self.name}.svg").write_text(head + "\n".join(self.out) + "\n</svg>\n")

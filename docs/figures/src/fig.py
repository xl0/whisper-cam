# SPDX-License-Identifier: MIT
"""Drawing tool for the figures of the documentation: dark SVG, written by plain Python, measured by inkscape.

How to draw a figure
  1. One script beside this file: make a Fig (or a Sch of sym.py, if it shows a circuit), draw on it, `save("NAME")`. That writes
     NAME.svg into docs/figures/. `python3 docs/figures/src/all.py` draws all; `all.py name --png DIR` one, with a PNG to look at.
  2. One figure answers one question. Two calm figures are better than a full one.
  3. Make it about 1100 px wide with text of 15 px or more: GitHub shows it 900 px wide or less.
  4. Every supply rail has one colour, the same in all figures (RAIL). A block has the colour of the rail that feeds it. Power is a
     wide line in the colour of its rail (`power`), a signal a thin light one (`signal`), a clock a dotted one (`signal(clock=True)`).
     What is not built or optional has a dashed edge. Say in a `legend` which of these the figure uses.
  5. `save` measures the texts and warns of texts that overlap, leave their block or the canvas, and of lines that run through a text
     or a block. The aim is no warning. Then look at the PNG: the program doesn't see what is ugly.
"""
import html
import math
import os
import subprocess

from check_lines import crossings, layout_warnings, measure_texts

FG, BG, GREY, PANEL = "#e6e6e6", "#282c34", "#9aa0a6", "#31363f"
ORANGE, RED, GREEN, BLUE, SKY, TEAL = "#dd8452", "#c44e52", "#55a868", "#4c72b0", "#8fa8dc", "#64b5cd"
YELLOW, PURPLE, PINK = "#ccb974", "#8f7cc3", "#cf7fb5"
RAIL = {"BUS": ORANGE, "VM": RED, "5V": GREEN, "3V3": BLUE, "2V5": SKY, "2V2": TEAL, "1V8": YELLOW, "1V1": PURPLE, "1V0": PURPLE, "USB": PINK}
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MARKERS = (FG, GREY, ORANGE, RED, GREEN, BLUE, SKY, TEAL, YELLOW, PURPLE, PINK)


def light(color, share=0.35):
    """The colour mixed with white, for text on the dark ground."""
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * (1 - share) + 255 * share):02x}" for i in (1, 3, 5))


def back(start, tip, by):
    """The point `by` px before the tip on the way from start."""
    d = math.dist(start, tip) or 1
    return tuple(round(t - by * (t - s) / d, 1) for s, t in zip(start, tip))


class Fig:
    def __init__(self, width, height, title, sub=""):
        self.W, self.H, self.n = width, height, 0      # n: texts so far; text number n has the id "tn"
        self.ground = []                               # frames: drawn before all else, whenever they were made
        self.contents = {}                             # text number -> its words
        self.on_lines = set()                          # texts that may sit on a line: badges
        self.boxes = []                                # (x, y, width, height, first text number, last text number)
        self.lines = []                                # (point, point, width, may lie on blocks)
        self.edges = []                                # outlines and artwork that no text may cross: (point, point, width)
        self.o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
                  f'font-family="Helvetica, Arial, sans-serif" fill="{FG}" stroke="{FG}" role="img">',
                  f"<title>{html.escape(title)}</title>", f'<rect width="{width}" height="{height}" rx="10" fill="{BG}" stroke="none"/>',
                  "<defs>" + "".join(
                      f'<marker id="ah{c[1:]}" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto-start-reverse">'
                      f'<path d="M0,1 L8,5 L0,9" fill="none" stroke="{c}" stroke-width="1.5"/></marker>' for c in MARKERS) + "</defs>"]
        self.text(30, 40, title, size=22, weight="bold")
        for i, line in enumerate([sub] if isinstance(sub, str) else sub):
            if line:
                self.text(30, 66 + 20 * i, line, color=GREY)

    def raw(self, svg):
        self.o.append(svg)

    def text(self, x, y, t, anchor="start", size=15, weight="normal", color=FG, rotate=0):
        self.n += 1
        self.contents[self.n] = t
        turn = f' transform="rotate({rotate} {x:g} {y:g})"' if rotate else ""
        self.raw(f'<text id="t{self.n}" x="{x:g}" y="{y:g}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{color}" '
                 f'stroke="none"{turn}>{html.escape(t)}</text>')

    def texts(self, x, y, lines, anchor="start", size=15, color=FG, step=19):
        for i, t in enumerate(lines):
            self.text(x, y + step * i, t, anchor, size, color=color)

    def outline(self, points, width=2):
        self.edges += [(p, q, width) for p, q in zip(points, points[1:] + points[:1])]

    def box(self, x, y, w, color, title, lines=(), h=None, dashed=False, align="start", size=16, op=0.34):
        """Rounded block with a title and lines of 15 px text; h=None fits the height. Returns (x, y, w, h)."""
        need = 38 + 19 * len(lines)
        h = h or need
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        self.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="8" fill="{color}" fill-opacity="{op}" stroke="{color}" '
                 f'stroke-width="2"{dash}/>')
        text_x, top, first = (x + 12 if align == "start" else x + w / 2), y + (h - need) / 2 + 25, self.n + 1
        self.text(text_x, top, title, align, size, "bold")
        self.texts(text_x, top + 19, lines, align)
        self.boxes.append((x, y, w, h, first, self.n))
        self.outline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
        return x, y, w, h

    def frame(self, x, y, w, h, title="", color=FG, dashed=False, fill="none"):
        """Outline round a group of blocks; lines may cross it, texts not."""
        dash = ' stroke-dasharray="8 6"' if dashed else ""
        self.ground.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12" fill="{fill}" stroke="{color}" stroke-width="1.6" '
                 f'stroke-opacity="0.7"{dash}/>')
        self.outline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
        if title:
            self.text(x + 14, y + 25, title, size=16, weight="bold", color=light(color) if color != FG else FG)

    def line(self, pts, color=FG, width=2, arrow=True, both=False, dash="", on_blocks=False):
        d = " ".join(f"{'L' if i else 'M'}{x:g},{y:g}" for i, (x, y) in enumerate(pts))
        ends = (f' marker-end="url(#ah{color[1:]})"' if arrow or both else "") + (f' marker-start="url(#ah{color[1:]})"' if both else "")
        self.raw(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width:g}"' + (f' stroke-dasharray="{dash}"' if dash else "") + f"{ends}/>")
        self.lines += [(p, q, width, on_blocks) for p, q in zip(pts, pts[1:])]

    def guide(self, pts, color=GREY, width=1, dash="", op=0.45):
        """Grid or leader: a faint line that the checks leave alone."""
        d = " ".join(f"{'L' if i else 'M'}{x:g},{y:g}" for i, (x, y) in enumerate(pts))
        self.raw(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width:g}" stroke-opacity="{op}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def power(self, pts, rail, both=False, width=6, arrow=True):
        """Wide line in the colour of its rail, with a filled head that stands at the last point. rail: a name in RAIL or a colour."""
        color, pts = RAIL.get(rail, rail), list(pts)

        def head(start, tip):
            d = math.dist(start, tip) or 1
            ux, uy = (tip[0] - start[0]) / d, (tip[1] - start[1]) / d
            p = [tip] + [(tip[0] - 13 * ux + s * 8 * uy, tip[1] - 13 * uy - s * 8 * ux) for s in (1, -1)]
            self.raw('<path d="M' + " L".join(f"{x:g},{y:g}" for x, y in p) + f' Z" fill="{color}" stroke="none"/>')
            return back(start, tip, 10)
        if arrow:
            pts[-1] = head(pts[-2], pts[-1])
        if both:
            pts[0] = head(pts[1], pts[0])
        self.line(pts, color, width, arrow=False)

    def signal(self, pts, both=False, clock=False, dashed=False, color=FG, arrow=True):
        """Thin line; its heads stop at the edge of the block. clock: dotted; dashed: optional or not built."""
        pts = list(pts)
        if arrow or both:
            pts[-1] = back(pts[-2], pts[-1], 2)
        if both:
            pts[0] = back(pts[1], pts[0], 2)
        self.line(pts, color, 2, arrow, both, "2.5 4" if clock else "8 6" if dashed else "")

    def dot(self, x, y, color=FG, r=4):
        self.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{color}" stroke="none"/>')

    def badge(self, x, y, n):
        """Number in a light disc, for a note or an open question."""
        self.raw(f'<circle cx="{x:g}" cy="{y:g}" r="12" fill="{FG}" stroke="none"/>')
        self.text(x, y + 5.5, str(n), "middle", 15, "bold", BG)
        self.on_lines.add(self.n)
        self.outline([(x - 12, y - 12), (x + 12, y - 12), (x + 12, y + 12), (x - 12, y + 12)])

    def legend(self, x, y, items, step=0, down=0):
        """items: (rail name or colour or "power", "signal", "clock", "option", text); in a row, `step` px apart, or `down` px below each other."""
        for kind, text in items:
            if kind in ("signal", "clock", "option"):
                dash = {"clock": "2.5 4", "option": "8 6"}.get(kind, "")
                self.guide([(x, y - 5), (x + 26, y - 5)], FG, 2, dash, 1)
            else:
                self.raw(f'<rect x="{x:g}" y="{y - 12:g}" width="26" height="14" rx="2" fill="{RAIL.get(kind, kind)}" stroke="none"/>')
            self.text(x + 34, y, text)
            x, y = x + step, y + down

    def save(self, name):
        """Writes the figure, prints what is wrong with it; returns the warnings."""
        self.path = os.path.join(OUTPUT_DIR, name if name.endswith(".svg") else name + ".svg")
        with open(self.path, "w") as file:
            file.write("\n".join(self.o[:4] + self.ground + self.o[4:] + ["</svg>"]) + "\n")
        self.areas = measure_texts(self.path)
        warnings = layout_warnings(self)
        self.report(name, warnings)
        return warnings

    def report(self, name, warnings):
        print(f"{name}: {self.n} texts, {crossings(self)} crossings, {len(warnings)} warnings")
        for w in warnings:
            print("  WARN", w)
        if "FIG_PNG" in os.environ:
            png = os.path.join(os.environ["FIG_PNG"], name.replace("../simulations/", "").replace("/", "-") + ".png")
            subprocess.run(["inkscape", self.path, "-w", "900", "-o", png], check=True, capture_output=True)

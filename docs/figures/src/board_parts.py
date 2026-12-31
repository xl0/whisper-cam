# SPDX-License-Identifier: MIT
"""Compares a drawn circuit with the netlist of its board, as `kc export netlist` writes it."""
import re
from collections import defaultdict


class Netlist:
    """value {ref: value}, net {"ref.pin": net}. shorted: parts left out of a drawing because they are links; their two nets count as one."""

    def __init__(self, path, shorted=()):
        text = open(path).read()
        self.value = {m[1]: m[2] for m in re.finditer(r'\(comp\s+\(ref "([^"]+)"\)\s+\(value "([^"]*)"\)', text)}
        self.net = {}
        for block in re.split(r"\(net\s+\(code", text)[1:]:
            name = re.search(r'\(name "([^"]*)"\)', block)[1]
            for ref, pin in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block):
                self.net[f"{ref}.{pin}"] = name
        for ref in shorted:
            a, b = self.net[ref + ".1"], self.net[ref + ".2"]
            self.net = {pin: a if n == b else n for pin, n in self.net.items()}


def compare(drawn, labels, two_ended, board):
    """drawn: sets of "REF.PIN" and "=NET" that a figure joins; labels {ref: text beside it}. Parts whose ref is not on the board are the
    figure's own and are skipped. A two-ended part may be drawn either way round."""
    found, turned = [], {}
    side = {pin: i for i, net in enumerate(drawn) for pin in net}
    here = lambda pin: board.net.get(pin)
    real = defaultdict(set)
    for pin, i in side.items():
        if here(pin) and pin.split(".")[0] not in two_ended:
            real[i].add(here(pin))
        elif pin[0] == "=":
            real[i] |= {n for n in board.net.values() if n.split("/")[-1] == pin[1:]}
    refs = {pin.split(".")[0] for pin in side if here(pin)} & set(two_ended)
    for _ in refs:                                              # each round settles the parts that touch a net already known
        for ref in refs - turned.keys():
            a, b = here(ref + ".1"), here(ref + ".2")
            i, j = side.get(ref + ".1"), side.get(ref + ".2")
            fits = [t for t, (p, q) in enumerate(((a, b), (b, a))) if (not real[i] or p in real[i]) and (not real[j] or q in real[j])]
            if (real[i] or real[j]) and len(fits) != 2 or not fits:
                turned[ref] = fits
                if fits:
                    p, q = (a, b) if fits[0] == 0 else (b, a)
                    real[i].add(p), real[j].add(q)
                else:
                    found.append(f"{ref} does not sit between these nets on the board: {a}, {b}")
    for i, nets in real.items():
        if len(nets) > 1:
            found.append(f"joined in the figure, apart on the board: {sorted(nets)}: {' '.join(sorted(drawn[i]))}")
    names = defaultdict(set)
    for i, nets in real.items():
        for n in nets:
            names[n].add(i)
    for n, places in names.items():
        if len(places) > 1 and n != "GND":
            found.append(f"one net on the board, apart in the figure: {n}")
    plain = lambda s: s.replace("µ", "u").replace("Ω", "").replace(" ", "").lower()
    for ref, text in labels.items():
        value = board.value.get(ref)
        if value and (ref in two_ended or re.search(r"\b(?=\w*\d)[A-Z0-9]{6,}", text)):
            first = plain(value.split()[0])
            if not (first in plain(text) or any(len(w) > 3 and first.startswith(plain(w)) for w in text.split())):
                found.append(f"{ref}: {value} on the board, {text!r} in the figure")
        elif not value and text and re.fullmatch(r"[RCLUQDT]\d+", ref):
            found.append(f"{ref} is not on the board")
    return found

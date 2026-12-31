#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Finds references inside the repository that lead nowhere: python3 agent-loop/docs/check_links.py

- Markdown links and pictures, with their #headings.
- Paths and file names in backticks in Markdown: from the file's folder, the root, or docs/; a bare name must exist somewhere.
- docs/... paths and *.md names in scripts, code and settings.
- KiCad files are listed apart and do not fail: their texts are changed in KiCad, not here.
Looks at files git knows or would add. Exit status 1 if anything is broken."""
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
CODE = {".py", ".sh", ".c", ".h", ".cpp", ".v", ".toml", ".txt", ".qml", ".js", ".html", ".comp", ".glsl"}
SUFFIX = r"(?:md|csv|py|sh|json|toml|svg|png|jpg|cpp|h|c|v|kicad_\w+|FCStd|pdf)"
# not ours: names of files in other projects, made by a run, or kept out of git
FOREIGN = {"design.md", "PHASE4.md", "docs/ASSEMBLY_AND_BRINGUP.md", "m18.py", "config.h", "Makefile"}

files = [f for f in subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines() if (ROOT / f).is_file()]
names = {Path(f).name for f in files}
bad, kicad = [], []


def slug(heading):
    heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", heading).replace(" ", "-")


def anchors(path):
    text = re.sub(r"^```.*?^```", "", path.read_text(), flags=re.M | re.S)
    return {slug(h) for h in re.findall(r"^#+ (.*)$", text, re.M)}


def exists(name, here):
    """A path or name in running text; * is a wildcard."""
    if "/" not in name:
        return any(fnmatch(n, name) for n in names)
    return any(any(base.glob(name)) if "*" in name else (base / name).exists() for base in (here, ROOT, ROOT / "docs"))


for f in files:
    path = ROOT / f
    where = lambda at: f"{f}:{text.count(chr(10), 0, at) + 1}"
    if path.suffix == ".md":
        text = path.read_text()
        for m in re.finditer(r"\]\(<?([^)\s>]+)>?\)", text):
            target, _, anchor = unquote(m[1]).partition("#")
            if re.match(r"\w+:", target):
                continue
            to = path if not target else path.parent / target
            if not to.exists():
                bad.append(f"{where(m.start())}: link to {target}")
            elif anchor and to.suffix == ".md" and anchor not in anchors(to):
                bad.append(f"{where(m.start())}: no heading #{anchor} in {target or f}")
        for m in re.finditer(r"`([\w.*/-]+\.md|(?:\.\./)*(?:docs|hardware|host|gateware|app|firmware|agent-loop)/[\w.*/-]*[\w*/])`", text):
            if m[1] not in FOREIGN and not exists(m[1], path.parent):
                bad.append(f"{where(m.start())}: `{m[1]}`")
    elif path.suffix in CODE:
        text = path.read_text(errors="replace")
        for m in re.finditer(rf"(?<![\w./])((?:\.\./)*docs/[\w.*/-]+\.{SUFFIX}|(?<![\w/-])[\w-]+\.md)\b", text):
            if m[1] not in FOREIGN and not exists(m[1].split("docs/", 1)[-1] if m[1].startswith("..") else m[1], path.parent):
                bad.append(f"{where(m.start())}: {m[1]}")
        for m in re.finditer(r'DOCS(?: /|\.joinpath\()\s*"([^"{]+)"', text):
            if not (ROOT / "docs" / m[1]).exists():
                bad.append(f"{where(m.start())}: docs/{m[1]}")
    elif path.suffix.startswith(".kicad_"):
        text = path.read_text()
        for m in re.finditer(r"(?<![\w/.])((?:docs/)?[\w./-]+\.(?:md|csv))\b", text):
            if not exists(m[1], ROOT):
                kicad.append(f"{where(m.start())}: {m[1]}")

print(*bad, sep="\n")
if kicad:
    print(f"\nin KiCad files, to be changed there ({len(kicad)}):", *kicad, sep="\n")
print(f"\n{len(files)} files, {len(bad)} broken references")
sys.exit(bool(bad))

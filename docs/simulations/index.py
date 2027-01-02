"""Writes README.md of this folder from the folders: title, answer and highlight.png of each simulation.

    uv run --group docs python docs/simulations/index.py            only the README
    uv run --group docs python docs/simulations/index.py --all      every picture anew first (a quarter of an hour)
"""
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ORDER = {"converter_stability": "loop.py --plots", "converter_fails_short": "buck_short.py --worst --plot",
         "audible_interference": "beats.py --plot", "sound_port": "port.py --plot", "supply_changeover": "supply_changeover.py",
         "clock_lines": "clock_lines.py", "voltage_drop": "voltage_drop.py", "heat": "heat.py",
         "case_heat": "case_heat.py", "case_heat_3d": "case_heat_3d.py pictures", "core_strength": "core_strength.py"}
HEAD = """# Simulations

This camera listens for sounds between 2 and 100 kHz that are far weaker than speech, with up to 208 microphones on the same boards as switching converters, a fast network link and a computer.
Whatever these do in that band, a ripple, a beat between two clocks, a clock edge counted twice, looks to the microphones like sound, and so the electronics were calculated before the boards are ordered.

There are three boards: the **array** (up to 208 microphones and an FPGA), the **small board** (32 microphones, the same circuits, to test them), and the **carrier** (computer module, batteries, supplies).
How they work together: [ARCHITECTURE.md](../ARCHITECTURE.md); each board in detail: [boards](../boards/).

**Everything here is calculated. No board has been built, and nothing has been measured.** Each page says what it assumes, what it leaves out, and what to check first on hardware.

| | Question and answer |
|---|---|
"""
TAIL = """
## Run them

Python packages come from the group `docs` of `pyproject.toml`, with fixed versions: `uv run --group docs python` and the script that each page names. Each takes under a minute, but for one that says so.
`style.py` holds the look of the plots, `circuits.py` draws the circuits (tools: `docs/figures/src`), `index.py` writes this page (`--all`: every picture anew).
"""

if __name__ == "__main__":
    if "--all" in sys.argv:
        for call in ["circuits.py"] + [f"{d}/{c}" for d, c in ORDER.items()]:
            script, *args = call.split()
            subprocess.run([sys.executable, HERE / script, *args], check=True)
    rows = []
    for d in ORDER:
        text = (HERE / d / "README.md").read_text()
        title = re.match(r"# (.+)", text)[1]
        answer = re.search(r"^\*\*Answer: (.+)\*\*$", text, re.M)[1]
        rows.append(f'| <a href="{d}/README.md"><img src="{d}/highlight.png" width="330" alt="{title}"></a> | **[{title}]({d}/README.md)**<br>{answer[0].upper() + answer[1:]} |\n')
    (HERE / "README.md").write_text(HEAD + "".join(rows) + TAIL)
    print("wrote README.md")

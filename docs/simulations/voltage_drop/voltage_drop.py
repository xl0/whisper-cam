"""Where the volts go in the copper of the three boards. Draws drops.json, which collect.py takes from the field solver's results.

    uv run --group docs python docs/simulations/voltage_drop/voltage_drop.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import style as st  # noqa: E402

LINEAR = {"U26", "U27", "U28", "U3", "U41", "U24", "U25", "U35"}      # linear regulators of the small board and the array
NAMES = {  # path without its case: what it feeds
    "buck": "5 V to the 2.2 V converter", "3V3": "3.3 V network chip, flash", "2V5": "2.5 V network interface", "1V1": "1.1 V FPGA core",
    "VMIC": "1.8 V microphones", "1V8_LOG": "1.8 V FPGA inputs", "1V8_USB": "1.8 V USB chip", "CH347": "3.3 V USB-serial chip",
    "1V8_A": "1.8 V microphones, half A", "1V8_B": "1.8 V microphones, half B",
    "battery": "battery to the converters", "usb": "USB-C to the converters", "module": "4.1 V computer module", "5V": "5 V to the array",
    "screen": "5 V to the screen", "camera": "5 V to the camera", "2V2": "2.3 V to the array", "wifi": "3.3 V Wi-Fi card"}
CASES = {"program": "from port Program", "data": "from port Data", "lab": "from the terminal", "carrier": "from the carrier",
         "usb": "from USB-C", "bench": "from the carrier", "camera": "in the camera", "battery": "on a battery"}


def rails(board, rows):
    """The worst case of each rail: (name, case, mV ahead of a regulator, mV behind the last one, mV in ground, limit)."""
    worst = {}
    for r in rows:
        key = r["path"].split("_", 1)[1] if board != "carrier" else r["path"]
        if key not in worst or r["mV"] > worst[key]["mV"]:
            worst[key] = r
    out = []
    for key, r in worst.items():
        cut = max([i for i, x in enumerate(r["way"]) if x in LINEAR and board != "carrier"], default=0)
        if key in ("buck", "battery", "usb"):                         # these end at a converter, which regulates again
            cut = len(r["way"])
        before = sum(v for n, v in r["nets"].items() if n in r["way"][:cut])
        after = sum(v for n, v in r["nets"].items() if n in r["way"][cut:])
        out.append((NAMES[key], CASES[r["case"]], before, after, r["nets"].get("GND", 0), r["limit"]))
    return sorted(out, key=lambda x: sum(x[2:5]) / x[5])


def bars(ax, rows, share):
    for y, (name, case, before, after, ground, limit) in enumerate(rows):
        k = 100 / limit if share else 1
        left = 0
        for v, c in ((before, st.BLUE), (after, st.ORANGE), (ground, st.AQUA)):
            if v * k > 0.2:
                ax.barh(y, v * k, 0.62, left=left, color=c, edgecolor="white", lw=1.2)
            left += v * k
        if share:
            ax.text(102, y, f"{left:.0f} %", va="center", fontsize=11.5)
        else:
            ax.plot([limit] * 2, [y - 0.4, y + 0.4], color=st.BAD, lw=2.2)
            ax.annotate(f"{left:.0f} of {limit} mV", (limit, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=11.5)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.tick_params(axis="y", length=0, labelcolor=st.INK)
    ax.grid(axis="y", visible=False)
    ax.set_ylim(-0.6, len(rows) - 0.4)


KEY = [(st.BLUE, "ahead of a regulator, which makes up for it"), (st.ORANGE, "behind it, felt by the load"), (st.AQUA, "back through ground")]


def main():
    data = json.loads((HERE / "drops.json").read_text())
    height = 9.4
    counts = [len(rails(b, r)) for b, r in data.items()]
    fig, axes = st.figure("Every supply path loses less in the copper than it is allowed",
                          "Voltage lost on the way there and back at the peak current, as a share of what each path may lose.",
                          height, rows=3, key=KEY, sharex=True, height_ratios=counts)
    for ax, (board, rows) in zip(axes, data.items()):
        bars(ax, rails(board, rows), True)
        ax.set_title(board[0].upper() + board[1:])
        ax.set_xlim(0, 110)
        ax.axvline(100, color=st.BAD, lw=1.6, ls=(0, (5, 3)))
    axes[0].annotate("allowed", (100, 1), xycoords=("data", "axes fraction"), xytext=(-4, 3), textcoords="offset points", ha="right",
                     color=st.BAD, fontsize=11.5)
    axes[-1].set_xlabel("share of the allowed drop, %")
    st.save(fig, HERE / "highlight.png")
    says = {"small board": "Small board: most is lost on the 5 V side, ahead of the regulators",
            "array": "Array: the long tracks to the microphones cost the most behind a regulator",
            "carrier": "Carrier: wide copper areas keep every loss far below its limit"}
    for board, rows in data.items():
        r = rails(board, rows)
        height = 2.3 + 0.52 * len(r)
        fig, ax = st.figure(says[board], "Worst way to feed each rail, at its peak current. The red mark is what the path may lose.", height, key=KEY)
        bars(ax, r, False)
        ax.set_yticks(range(len(r)), [f"{x[0]}\n{x[1]}" for x in r], fontsize=11)
        ax.set_xlim(0, max(x[5] for x in r) * 1.17)
        ax.set_xlabel("voltage lost in the copper, mV")
        st.save(fig, HERE / (board.replace(" ", "_") + ".png"))
        for x in r[::-1]:
            print(f"{board:12s}{x[0]:32s}{x[1]:22s}{sum(x[2:5]):4.0f} of {x[5]:3d} mV, behind the regulator {x[3] + x[4]:.0f}")


if __name__ == "__main__":
    main()

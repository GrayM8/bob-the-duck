# /// script
# requires-python = ">=3.12"
# dependencies = ["pymupdf==1.26.7", "openpyxl==3.1.5", "matplotlib==3.10.8"]
# ///
"""Makes handout/ and handout.zip for board v3: all an engineer needs to review it, and nothing more.

    uv run handout.py <kicad>            the folder KiCad 10 is installed in

Run it after every change of the board. It stops if KiCad finds a mistake in the copy it hands out. The tools are the
shelved board's file of the same name.
"""

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import design, layout  # noqa: E401, E402, F401, ours first: the tools ask for files of the same names

spec = importlib.util.spec_from_file_location("shelved_handout", HERE.parent / "power-board" / "handout.py")
tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tools)
plt, FancyBboxPatch = tools.plt, tools.FancyBboxPatch

tools.HERE, tools.NAME, tools.OUT, tools.WORK = HERE, "power-board-v3", HERE / "handout", HERE / "_out" / "handout"
tools.TIMES = 3.2
tools.GERBERS = "F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
tools.SHEETS = [
    ("Part names, seen from above. The robot's front is up", "F.Fab,Edge.Cuts", False),
    ("Copper on top, seen from above: power", "F.Cu,Edge.Cuts", False),
    ("Copper on the underside, seen from above, through the board: ground", "B.Cu,Edge.Cuts", False),
]


def blocks(file: Path):
    ink, green, pale, red, blue = "#22252b", "#1d5c3f", "#e8f1ea", "#d3302b", "#2f6fd0"
    fig, ax = plt.subplots(figsize=(10, 3.75))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 37.5))
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((14.5, 1), 66, 35.5, boxstyle="round,pad=0,rounding_size=1.5", fc=pale, ec=green, lw=1.4))
    ax.text(15.8, 34.7, "power board v3.3", fontsize=9.5, color=green, weight="bold", va="center")

    def box(x, y, w, text, inside=True, h=4.8):
        ax.add_patch(FancyBboxPatch((x, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.6", fc="white" if inside else "#f4efe2", ec=ink, lw=1, zorder=3))
        ax.text(x + w / 2, y, text, ha="center", va="center", fontsize=7.6, zorder=4, linespacing=1.15)

    def way(*points, color=red, tip=True):
        wide = 1.8 if color == red else 1.1
        ax.plot(*zip(*points), color=color, lw=wide, zorder=2, solid_joinstyle="round")
        if tip:
            ax.annotate("", points[-1], points[-2], arrowprops={"arrowstyle": "-|>", "color": color, "lw": wide}, zorder=2)

    box(1, 25, 11, "3-cell battery\n9 to 12.6 V", False), box(1, 32, 11, "key on the back,\ntwo halves", False), box(1, 16.5, 11, "charging jack\n12.6 V, 2 A", False), box(1, 10.2, 11, "Raspberry Pi 5,\nserial port", False), box(1, 3.6, 11, "bought servo\nadapter", False)
    box(17, 25, 8, "F1\n7.5 A blade"), box(31, 25, 12, "U1 main switch\nPololu 2815"), box(48.5, 25, 12.5, "Q1 servo switch\nslow on, fast off"), box(65.5, 25, 12, "F3 to F7, 4 A\nF8, 0.1 A: adapter")
    box(17, 16.5, 12.5, "D2, Q3, D3, Q4\nblock 15 V up"), box(48.5, 14.5, 12.5, "U2 timer: off after\n0.5 s of silence"), box(65.5, 14.5, 12, "C1, C2, D1\ncatch spikes"), box(65.5, 3.6, 12, "R3 to R7\n330 ohm each")
    box(84, 32, 15, "head: 5 V converter,\nup to 2.7 A", False), box(84, 25, 15, "14 servos on\n5 sockets", False)
    way((12, 25), (17, 25)), way((25, 25), (31, 25)), way((43, 25), (48.5, 25)), way((61, 25), (65.5, 25)), way((77.5, 25), (84, 25)), way((45.7, 25), (45.7, 32), (84, 32)), way((63.2, 25), (63.2, 14.5), (65.5, 14.5))
    way((12, 16.5), (17, 16.5)), way((29.5, 16.5), (30.2, 16.5), (30.2, 20.5), (28, 20.5), (28, 25), tip=False)
    way((12, 32.8), (37, 32.8), (37, 27.4), color=blue), way((12, 31), (33.5, 31), (33.5, 28.6), (29.3, 28.6), (29.3, 22), (33, 22), (33, 13.3), (48.5, 13.3), color=blue)
    way((6.5, 7.8), (6.5, 6), color=blue), way((12, 3.6), (65.5, 3.6), color=blue), way((12, 9.2), (54.7, 9.2), (54.7, 12.1), color=blue), way((54.7, 16.9), (54.7, 22.6), color=blue), way((77.5, 3.6), (91.5, 3.6), (91.5, 22.6), color=blue)
    ax.text(37.8, 30.3, "half 1", fontsize=7.2, color=blue), ax.text(33.8, 14.2, "half 2 feeds the timer", fontsize=7.2, color=blue), ax.text(16, 10.1, "what the computer sends, 1 Mbit/s, 3.3 V", fontsize=7.2, color=blue), ax.text(16, 4.5, "one data wire for all servos", fontsize=7.2, color=blue)
    fig.savefig(file, dpi=170, metadata={"Creator": None, "Producer": None, "CreationDate": None} if file.suffix == ".pdf" else {"Software": None})
    plt.close(fig)


tools.blocks = blocks
tools.PAGE = """
<h1>Bob the Duck: power board v3.3, please review</h1>
<p>Bob is a small two-legged walking robot, a hobby project. This board shares out his battery's power, protects against faults and lets the computer cut the servos. A beginner will solder it. <b>Nothing is built or ordered yet.</b></p>
<h2>Numbers</h2>
<table>
<tr><td><b>Battery</b></td><td>3 lithium cells with their own protection, 9 to 12.6 V, about 0.2 ohm in all</td><td><b>Servos</b></td><td>14 Feetech STS3215, 12 V. Walking 1.6 A, 3.8 A for 1 s, 6.5 A for 0.1 s (simulated). Stuck: 12 to 19 A</td></tr>
<tr><td><b>Head</b></td><td>12 V to a 5 V converter, 2.7 A at most</td><td><b>Fuses</b></td><td>7.5 A MINI blade (I2t 68), 4 A fast for each socket (I2t 2.5)</td></tr>
<tr><td><b>Charging</b></td><td>12.6 V, 2 A, through the same fuse and battery wires</td><td><b>Air inside</b></td><td>up to 45 &#176;C</td></tr>
<tr><td><b>Board</b></td><td>84 x 44 x 1.6 mm, 2 layers, 1 oz, {parts} parts of {kinds} kinds, all with wire legs, all on top</td><td><b>Smallest</b></td><td>wire 0.35, gap 0.2, hole 0.4 mm</td></tr>
</table>
PICTURE
<h2>Questions, worst doubt first</h2>
<ol>
<li><b>Can Q1 (IRF4905) start this way?</b> Into a shorted cable we calculate 8 to 10 A at 11 V for 0.12 to 0.15 s, until the 4 A fuse opens. Its safe-area curve ends at 10 ms (30 A at 12 V). By its heat curve, 0.72 &#176;C/W, the chip gets 53 to 67 &#176;C warmer, from 55, at worst 80. Hot spots: 11 V x 0.72 &#176;C/W x 0.027 A/&#176;C (figure 3) = 0.2, well below 1. Normal start: 1.6 A at most.</li>
<li><b>Is the timer's input safe and sure?</b> U2 (CD74HCT123E) runs on 5 V and hears a 3.3 V output of the Raspberry Pi through R10 and C7. R21 keeps that output from feeding U2 while U3 is off: we get 0.9 V.</li>
<li><b>The charger's guard:</b> 12.6 V must pass and 15 V must not, with D3 at only 50 uA. By our numbers it shuts between 12.8 and 14.7 V.</li>
<li><b>Is cutting the servos in two ways enough?</b> One half of the key works the 2815, the other feeds U3 and the timer. A wild program that keeps sending keeps them on.</li>
<li><b>Will the data stay clean?</b> 1 Mbit/s over 60 cm of thin unshielded wire next to a servo cable, then one data wire for 14 servos, 330 ohm at each socket.</li>
<li><b>Is the Pi safe if the adapter breaks?</b> At its pins: 470 ohm in TX, 1 k in RX, a BAT85 from each pin to 3.3 V, 100 ohm from there to ground. 12.6 V on both wires give 28 mA, and 3.75 V at the pins. 3.8 are allowed.</li>
<li><b>What didn't we ask?</b></li>
</ol>
<h2>Files</h2>
<table class="files">
<tr><td><b>schematic.pdf</b></td><td>the circuit on one page</td><td><b>board.step, board.png</b></td><td>3D model and a picture of it</td></tr>
<tr><td><b>layout.pdf</b></td><td>part names and both copper layers</td><td><b>kicad/</b></td><td>the whole project for KiCad 10, with every symbol, pad pattern and 3D shape it needs</td></tr>
<tr><td><b>parts.xlsx</b></td><td>parts list with data sheets and second sources</td><td><b>fabrication.zip</b></td><td>gerbers and drill files</td></tr>
</table>
<p class="end">Simulations and test steps exist: ask if you want them. Symbols, pad patterns and shapes from KiCad's libraries are under CC-BY-SA 4.0.</p>
"""
ours = tools.save
tools.save = lambda pdf, file, title: ours(pdf, file, title.replace("Power board:", "Power board v3.3:").replace("power board,", "power board v3.3,"))

if __name__ == "__main__":
    tools.main()

# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.4.1", "scipy==1.17.0", "matplotlib==3.10.8"]
# ///
"""Calculates how the board behaves in the moments that break boards.

    uv run simulate.py          prints the numbers and draws _out/moments.png

Simple models: the battery is a voltage behind a resistor and its lead, the electronic fuses follow the numbers in
their datasheet, wires are resistors and coils. Guessed: anything marked "guess". It says whether an idea can work, not
that the board does: the bench tests in README.md do that.
"""

from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

FULL = 12.6  # V, a charged battery
BATTERY = 0.20  # ohm: cells, protection board, plug and lead, from the battery's sheet and the wire's length. Partly a guess
LEAD = 0.4e-6  # H: about 200 mm of red and black wire side by side. A guess
INPUT = 10e-6  # F on VP: two 10 uF capacitors, about half of it left at 12 V
BULK, BULK_R = 660e-6, 0.027 / 2  # F and ohm on VS
TRIP = 25.5, 400e-9  # A and s: U1 cuts at 210 percent of 12.1 A, within 0.4 us
C10 = 47  # nF: sets how fast U1 raises the servos' supply. Test 2 in README.md decides
CHARGES = 2.0, 4.6, 6.33  # uA: U1 charges C10 with this, 1 uA for each 1000 V/s and nF. Slowest, usual and fastest chip, TI's sheet
SLOPE = 1000 * CHARGES[1] / C10  # V/s
IDLE = 0.03, 4.0  # A for each servo, and from how many volts on. The first from its data sheet, the second a careful guess
# U1 shuts itself off after this many ms at this many watts, starting at 25 C: read off TI's curve, fig. 8-2
WATTS = np.array([80, 60, 40, 30, 22.5, 21, 13.5, 11.3, 7.5, 5.5, 4.4, 3.9])
UNTIL = np.array([0.78, 1.12, 2.0, 3.2, 5.5, 6.0, 13.7, 17, 38, 73, 108, 150])
HOT = 150  # C, where it shuts off
SOAKED = 34.6  # degrees for each watt that lasts, TI's table 7.4
CLAMP_VP = 17.8, 26.0, 23.1  # SMBJ16A: starts, and holds this many volts at this many amps
CLAMP_VS = 14.4, 21.5, 139.5  # SMDJ13A


def clamp(v, start, volts, amps):
    """Current into a spike absorber."""
    return np.maximum(0, v - start) * amps / (volts - start)


def warms(ms):
    """Degrees U1 gains per watt after this long, worked back from TI's curve. Beyond it, at most the lasting value."""
    ms = np.maximum(ms, 1e-3)
    early = (HOT - 25) / WATTS[0] * np.sqrt(ms / UNTIL[0])
    return np.minimum(np.where(ms < UNTIL[0], early, np.exp(np.interp(np.log(ms), np.log(UNTIL), np.log((HOT - 25) / WATTS)))), SOAKED)


def switch_on(per_servo, nf=C10, air=45, idle=IDLE[0], charge=CHARGES[1], servos=14):
    """U1 charges all the capacitors slowly and turns the missing volts into heat. Amps, watts, its hottest moment, ms."""
    step, slope = 0.1, charge / nf  # ms, V per ms
    t = np.arange(0, FULL / slope + 80, step)
    volts = np.minimum(slope * t, FULL)
    amps = (BULK + servos * per_servo) * 1e3 * np.gradient(volts, step) + np.where(volts > IDLE[1], servos * idle, 0)
    watts = (FULL - volts) * amps
    rise = np.diff(warms(np.minimum(t + step, 150)), prepend=0)
    return amps.max(), watts.max(), air + np.convolve(watts, rise)[: len(t)].max(), FULL / slope


def most_capacity(nf, air=45, idle=IDLE[0], charges=CHARGES):
    """The largest capacitor in each servo, in uF, that every chip can still charge without shutting off. 0: not even without any."""
    def fits(uf):
        return all(switch_on(uf * 1e-6, nf, air, idle, charge)[2] < HOT for charge in charges)

    low, high = 0, 2000
    if not fits(low):
        return 0
    while high - low > 5:
        middle = (low + high) / 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return round(low)


def short(resistance):
    """A dead short across a servo socket while U1 is on. Returns times, battery current, volts on VP."""
    cut = {}

    def flow(t, y):
        i, vp = y
        on = t < cut.get("at", 9)
        out = vp / (0.006 + resistance) if on else 0.0
        return [(FULL - BATTERY * i - vp) / LEAD, (i - out - clamp(vp, *CLAMP_VP)) / INPUT]

    def trips(t, y):
        return y[1] / (0.006 + resistance) - TRIP[0]

    trips.terminal, trips.direction = True, 1
    first = solve_ivp(flow, (0, 50e-6), [0.0, FULL], events=trips, max_step=2e-8, rtol=1e-8)
    tripped = first.status == 1 or trips(0, [0, FULL]) > 0
    if not tripped:
        return first.t, first.y, None
    cut["at"] = (first.t[-1] if first.status == 1 else 0.0) + TRIP[1]
    whole = solve_ivp(flow, (0, 60e-6), [0.0, FULL], max_step=2e-8, rtol=1e-8)
    return whole.t, whole.y, cut["at"]


def plug_in():
    """Plugging the charged battery in: the coil of the lead rings against the ceramic capacitors."""
    y = solve_ivp(lambda t, y: [(FULL - BATTERY * y[0] - y[1]) / LEAD, (y[0] - clamp(y[1], *CLAMP_VP)) / INPUT], (0, 60e-6), [0, 0], max_step=2e-8, rtol=1e-8)
    return y.t, y.y


def push_back(joules, seconds, battery=True):
    """Servos braking a fall push energy back, spread over some time."""
    watts = joules / seconds

    def flow(t, y):
        v = max(y[0], 1)
        push = watts / v if t < seconds else 0
        back = (v - FULL) / (BATTERY + 0.012) if battery else 0
        return [(push - back - clamp(v, *CLAMP_VS)) / BULK]

    y = solve_ivp(flow, (0, seconds * 1.5), [FULL], max_step=seconds / 500)
    return y.t, y.y[0]


def data_edge(shared, per_servo=40e-12, cable=80e-12, chips=30e-12, zener=250e-12, pull=4700.0, ohms=330.0):
    """A servo pulls its data wire low after silence, at 1 Mbps: seconds until the board surely reads it as low (0.8 V).

    shared: all chains on one wire, as with one driver, so a neck servo also has to empty both legs through four
    resistors. Otherwise each chain has its own driver, and the neck is alone. Guessed: farads per servo and cable."""
    leg = 5 * per_servo + 1.6 * cable

    def flow(t, y):
        b, left, right = y
        into = (0.1 - b) / ohms + (3.3 - b) / pull
        if shared:
            into += (left - b) / (ohms / 2) + (right - b) / (ohms / 2)
        return [into / (chips + zener), (b - left) / (ohms / 2) / leg, (b - right) / (ohms / 2) / leg]

    y = solve_ivp(flow, (0, 3e-6), [3.3] * 3, max_step=2e-9, rtol=1e-8)
    return y.t[np.argmax(y.y[0] < 0.8)], (y.t, y.y)


def talk_edge(per_servo=40e-12, cable=80e-12, ohms=330.0):
    """The board pulls a chain low: seconds until its servos read low. The neck is the slowest, with one resistor."""
    return ohms * (4 * per_servo + cable) * np.log(3.2 / 0.7)


def loose_ground():
    """A chain's ground comes off while it has 12 V: its servos float up and push into the data wire. Amps, resistor, Zener."""
    one = (FULL - 5.1) / 330
    return one, one**2 * 330, one * 5.1


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    print("Switching the servos on")
    for uf in (0, 100, 220, 330, 470):
        amps, watts, hot, ms = switch_on(uf * 1e-6)
        print(f"  {uf} uF in each servo: {amps:.2f} A at most, {ms:.0f} ms, U1 takes {watts:.1f} W and reaches {hot:.0f} C from 45 C{'' if hot < HOT else ': shuts off'}")
    print("  Largest capacitor in each servo that still starts in 45 C air, uF: worst chip / usual chip")
    print("  servo's idle current" + "".join(f"{ma:>10} mA" for ma in (20, 30, 40, 50)))
    for nf in (10, 22, 33, 47, 68, 100, 150):
        cells = (f"{most_capacity(nf, idle=ma / 1000)} / {most_capacity(nf, idle=ma / 1000, charges=CHARGES[1:2])}" for ma in (20, 30, 40, 50))
        print(f"  C10 = {nf:3} nF        " + "".join(f"{cell:>13}" for cell in cells))

    print("A short across a servo socket")
    for ohms in (0.005, 0.05, 0.2):
        t, (i, v), cut = short(ohms)
        print(f"  {ohms * 1000:.0f} milliohm: " + (f"cut after {cut * 1e6:.1f} us, battery peaks at {i.max():.0f} A, VP between {v.min():.1f} and {v.max():.1f} V (stands 30)" if cut is not None else f"never reaches {TRIP[0]:.0f} A at once: {i.max():.0f} A, so U1's 0.1 s timer cuts it"))
        axes[0, 0].plot(t * 1e6, v, label=f"VP, {ohms * 1000:.0f} milliohm")
        axes[0, 0].plot(t * 1e6, i, "--", label=f"battery amps, {ohms * 1000:.0f} milliohm")
    axes[0, 0].set(title="Short across a servo socket", xlabel="microseconds", ylabel="volts, amps")

    t, (i, v) = plug_in()
    print(f"Plugging in a full battery: {i.max():.0f} A peak, VP up to {v.max():.1f} V (stands 30)")
    axes[0, 1].plot(t * 1e6, v, label="VP, volts"), axes[0, 1].plot(t * 1e6, i, "--", label="battery, amps")
    axes[0, 1].set(title="Plugging in the battery", xlabel="microseconds")

    print("Servos pushing energy back. The most seen in 1,600 simulated falls, stalls and get-ups is 0.18 J")
    for joules, seconds, battery in ((0.18, 0.02, True), (0.18, 0.02, False), (1.0, 0.1, False)):
        t, v = push_back(joules, seconds, battery)
        name = "battery there" if battery else "battery gone, only the spike absorber"
        print(f"  {joules} J in {seconds} s, {name}: up to {v.max():.1f} V")
        axes[1, 0].plot(t * 1e3, v, label=f"{joules} J, {name}")
    axes[1, 0].set(title="Servos push energy back", xlabel="milliseconds", ylabel="volts on the servos")

    print("The data wire at 1 Mbps: the chips look at each bit after 0.5 us")
    for name, shared, per_servo in (("one wire for all chains, 40 pF per servo", True, 40e-12), ("one wire for all chains, 100 pF", True, 100e-12), ("a driver per chain, 40 pF per servo", False, 40e-12), ("a driver per chain, 100 pF", False, 100e-12)):
        low, (t, y) = data_edge(shared, per_servo)
        print(f"  {name}: a neck servo's answer is low after {low * 1e6:.2f} us, the board's own words after {talk_edge(per_servo) * 1e6:.2f} us")
        axes[1, 1].plot(t * 1e6, y[0], label=name)
    axes[1, 1].axhline(0.8, color="gray", lw=0.6), axes[1, 1].axvline(0.5, color="gray", lw=0.6)
    axes[1, 1].set(title="A servo answers: volts at the board", xlabel="microseconds", xlim=(0, 1.5))

    amps, watts, zener = loose_ground()
    print(f"A servo cable loses its ground wire: {amps * 1000:.0f} mA through its resistor, which takes {watts:.2f} W of 0.66, the Zener {zener:.2f} W of 0.5. The same for each of a leg's two cables; without both ground wires {2 * zener:.2f} W")
    for axis in axes.flat:
        axis.legend(fontsize=8), axis.grid(alpha=0.3)
    out = Path(__file__).parent / "_out"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "moments.png", dpi=110)


if __name__ == "__main__":
    main()

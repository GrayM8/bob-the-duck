# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.4.1", "matplotlib==3.10.8"]
# ///
"""Calculates how power board v3 behaves in the moments that break boards.

    uv run simulate.py          prints the numbers and draws _out/moments.png

Simple models: the battery is a voltage behind a resistor, Q1 follows the numbers in its data sheet, a fuse melts after
its I2t. Anything marked "guess" isn't from a data sheet. It says whether an idea can work, not that the board does:
the checklist in README.md does that.
"""

from pathlib import Path

import numpy as np

FULL = 12.6  # V, a charged battery
BATTERY = 0.20  # ohm: cells, protection, plug and wires. Partly a guess
AIR = 45  # C inside the body. A guess
BULK = 550e-6  # F: C1 and C2
C3, C4, R15, R14 = 100e-9, 1e-6, 1e6, 10e3  # around Q1's gate, see design.py
OPENS, GAIN, Q1_OHM, Q1_HOT = 3.3, 7.0, 0.020, 0.032  # Q1, IRF4905: gate volts (1 more or less) and A/V2 from its figure 3, ohm at most cold and hot
Q1_WARMS = [(1e-5, 0.0115), (1e-4, 0.04), (1e-3, 0.145), (5e-3, 0.31), (0.01, 0.42), (0.02, 0.55), (0.05, 0.68), (0.1, 0.72), (0.3, 0.745), (1, 0.75)]  # s, degrees per watt after so long: its figure 11
IDLE = 0.03  # A for each servo that has power and holds still, from its data sheet
SMALL_MELTS = 2.45  # A2s: a 4 A servo fuse, Littelfuse 0251004
MAIN_MELTS = 68, 93  # A2s: a 7.5 A and a 10 A main fuse, Littelfuse 297
SPIKES = 15.8, 21.2, 71  # 1.5KE15A: starts at this many volts at the latest, and holds the second at the third's amps


def through_q1(drive, across, opens=OPENS):
    """Amps through Q1 with this many volts at its gate and across it."""
    over = drive - opens
    if over <= 0 or across <= 0:
        return 0.0
    return min(GAIN * over**2, across / (1 / (2 * GAIN * over) + Q1_OHM))


def balance(drive, behind, opens=OPENS):
    """Amps at which the battery's sag and Q1 agree. drive: V between Q1's gate and the battery's side, held by C4. behind: volts behind Q1 at these amps."""
    low, high = 0.0, FULL / BATTERY
    for _ in range(26):
        amps = (low + high) / 2
        low, high = (amps, high) if through_q1(drive, FULL - amps * BATTERY - behind(amps), opens) > amps else (low, amps)
    return low


def chip_warmer(watts, step):
    """Degrees the inside of Q1 gains over its case, at most."""
    every = max(1, len(watts) // 1500)
    watts = np.array(watts[::every])
    times, degrees = np.array(Q1_WARMS).T
    rise = np.interp(np.log(np.arange(1, len(watts) + 1) * step * every), np.log(times), degrees)
    return np.convolve(watts, np.diff(rise, prepend=0))[: len(watts)].max()


def switch(per_servo=0.0, on=True, load=0.0, opens=OPENS, step=1e-5):
    """Q1 switches the servos on or off. per_servo: F inside each. Returns seconds, amps, volts, watts in Q1."""
    room, drive, volts = BULK + 14 * per_servo, 0.0 if on else FULL, 0.0 if on else FULL
    log = []
    for n in range(90_000):
        amps = balance(drive, lambda _: volts, opens)
        front = FULL - amps * BATTERY
        used = (14 * IDLE if volts > 4 else 0) + (load if volts > 5 else 0)
        climb = (amps - used) / room if volts > 0 or amps > used else 0.0
        push = (front - drive) / R15 if on else -max(0, drive - 0.6) / R14
        drive = max(0.0, drive + step * (push - C3 * climb) / (C3 + C4))
        volts = max(0.0, volts + step * climb)
        log.append((n * step, amps, volts, amps * (front - volts)))
        if volts > 0.97 * FULL if on else volts < 5:
            break
    return np.array(log).T


def shorted(ohms, already_on, melts=SMALL_MELTS):
    """A servo cable is shorted. Seconds from then, or from the first amp, until its 4 A fuse opens, most amps, most watts and degrees in Q1, share of the main fuse used up."""
    step = 1e-5 if already_on else 5e-5
    drive, small, main, watts, before, log = FULL if already_on else 0.0, 0.0, 0.0, [], 0.0, []
    while small < melts and len(watts) < 30_000:
        amps = balance(drive, lambda amps: amps * ohms)
        front = FULL - amps * BATTERY
        jump, before = (amps - before) / step if log else 0.0, amps
        drive += step * ((front - drive) / R15 - C3 * jump * (BATTERY + ohms)) / (C3 + C4)
        watts.append(amps * (front - amps * ohms))
        log.append(amps)
        small += amps**2 * step
        main += amps**2 * step if amps > 10 else 0
    return sum(amps > 1 for amps in log) * step, max(log), max(watts), chip_warmer(watts, step), main / MAIN_MELTS[0]


def stuck(servos, head, seconds):
    """How hot Q1 and the 2815 get from too much current for some seconds, from 45 C air. Joules over what they and the board next to them hold."""
    holds, local, spread = 3.0, 60.0, 180.0  # J per degree, degrees per lasting watt, s. Guesses, fitted to drops.py
    total = servos + head
    everywhere = (0.010 + 0.017) * total**2 + Q1_HOT * servos**2
    board = everywhere * 13 * (1 - np.exp(-seconds / 190))
    return [AIR + board + watts * min(local * (1 - np.exp(-seconds / spread)), seconds / holds) for watts in (Q1_HOT * servos**2, 0.017 * total**2)]


def charger(volts):
    """What a charger with this voltage does: amps into the battery at 11 V, or 0, and the milliamps that leak."""
    if volts < 0:
        return "backward: D2 blocks, nothing flows"
    # V at Q3 where Q4 shuts it: D3 with its spread, 0.5 for Q4, 0.24 in R19. At these 50 uA D3 starts 0.1 to 0.4 V early: a guess
    surely_open, surely_shut = 12.35 - 0.4 + 0.74, 13.65 - 0.1 + 0.74
    if volts - 0.15 < surely_open:  # D2 takes 0.15 V from the last few mA, 0.4 from 2 A
        return "charges"
    if volts - 0.4 < surely_shut:
        return "may charge or not, depending on the parts' spread"
    return f"blocked. {(volts - 0.4 - 0.65 - 13) / 4700 * 1000:.1f} mA through R19, Q3 stands {volts - 9:.0f} V of its 60 with an empty battery"


def message(line=150e-12, guard=470, step=2e-9):
    """The computer's sending wire, step by step: seconds until the adapter and U2 see it go up and down, and U2's lowest volts.

    The computer gives 2.9 to 3.3 V, or hardly 0. Then come 470 ohm in the head, the long wire with the adapter on it, which
    pulls up with 10 k, and R10 with C7 at U2, where R11 pulls up. line: farads of the wire and the adapter, a careful guess."""
    seen = {}
    for name, start, pin in (("up", 0.02, 2.9), ("down", 3.3, 0.02)):
        to_u2, pull = 1 / 4747, 1 / 100e3
        wire, u2 = np.linalg.solve([[1 / guard + 1 / 10e3 + to_u2, -to_u2], [-to_u2, to_u2 + pull]], [start / guard + 3.3 / 10e3, 5.25 * pull])
        for i in range(int(6e-6 / step)):
            into_u2 = (wire - u2) * to_u2
            wire += ((pin - wire) / guard + (3.3 - wire) / 10e3 - into_u2) / line * step
            u2 += (into_u2 + (5.25 - u2) * pull) / (47e-12 * 1.05 + 20e-12) * step
            for place, volts in (("adapter", wire), ("U2", u2)):
                if volts >= 2.0 if name == "up" else volts <= 0.8:
                    seen.setdefault((place, name), i * step)
    return seen, u2


def reaches_the_pi(volts):
    """12 V or more come up both serial wires. For the sending and the hearing one: volts at the Pi's pin, amps, watts in the resistor.

    A BAT85 leads the current into the Pi's 3.3 V: at most 0.4 V at 10 mA, 0.5 V at 30 mA (its data sheet). 100 ohm from there
    to ground take 33 mA, so 12.6 V on both wires can't lift the 3.3 V even if nothing else used them."""
    out = []
    for ohms in (470, 1000):
        amps = (volts - 3.3 - 0.4) / ohms
        out.append((3.3 + np.interp(amps, (1e-4, 1e-3, 1e-2, 3e-2), (0.24, 0.32, 0.40, 0.50)), amps, amps**2 * ohms))
    return out


def crushed(contact, main):
    """A crushed bundle in the neck joins 12 V and ground through some contact, in ohm. main: a wire of the head's, behind only
    the main fuse, not a servo cable. Returns amps, seconds until the fuse opens, and volts that 12 V wire has there until then."""
    back = 0.25 * 0.338 / 2 + 0.0025  # ohm: at worst only a thin ground wire, 30 AWG, with about 0.25 m to each end, and a plug
    there = 0.35 * 0.053 / 2 if main else 0.45 * 0.053 + Q1_HOT + 0.022  # two 22 AWG wires, or one with Q1 and the 4 A fuse
    amps = FULL / (BATTERY + 0.031 + there + back + contact)  # 0.031: main fuse and 2815
    return amps, (MAIN_MELTS[0] if main else SMALL_MELTS) / amps**2, amps * (contact + back)


def fed_backward(bleed=2200):
    """Volts U2 gets with the key out while the computer still runs: J12's 3.3 V, through R10 and the diode in U2's input."""
    return (3.3 - 0.6) * bleed / (bleed + 4700) if bleed else 3.3 - 0.6


def shaken(battery, worst):
    """The key's contacts open for a moment. Seconds that C9 holds the main switch on and C5 holds the timer on."""
    farads, own = (47e-6 * 0.8, 6e-3) if worst else (47e-6, 3.8e-3)  # F, and what U3 takes for itself
    timer = own + 5 / 2200
    start = (battery - 100 * timer) / (1 + 100 / 2200)  # behind R20
    return farads * 2200 * np.log(start / 3), farads * (start - 6.7) / timer  # the 2815 wants 3 V at ON (guess, careful side), U3 6.7


def braking(joules, seconds, away):
    """Volts on the servos' supply when they push energy back. away: ohms and volts on the way to the battery, None without one."""
    volts, step = FULL, seconds / 2000
    most = volts
    for _ in range(2000):
        gone = max(0, volts - FULL - away[1]) / away[0] if away else 0
        gone += max(0, volts - SPIKES[0]) * SPIKES[2] / (SPIKES[1] - SPIKES[0])
        volts += (joules / seconds / volts - gone) * step / BULK
        most = max(most, volts)
    return most


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), layout="constrained")
    print("Switching the servos on. C inside each servo isn't known")
    for uf in (0, 100, 1000):
        t, amps, volts, watts = switch(uf * 1e-6)
        begins = t[np.argmax(amps > 0.05)]
        print(f"  {uf:4} uF in each: {begins * 1000:.0f} ms wait, {(t[-1] - begins) * 1000:.0f} ms rise, {amps.max():.1f} A at most, {watts.max():.0f} W, Q1 {chip_warmer(watts, t[1]):.0f} degrees warmer")
        (line,) = axes[0].plot(t * 1000, volts, label=f"volts, {uf} uF in each servo")
        axes[0].plot(t * 1000, amps, "--", color=line.get_color(), label="its amps")
    axes[0].set(title="Switching the servos on", xlabel="milliseconds")
    waits = [t[np.argmax(amps > 0.05)] for t, amps, *_ in (switch(1e-4, opens=opens) for opens in (OPENS - 1, OPENS + 1))]
    print(f"  the wait can be {waits[0]:.2f} to {waits[1]:.2f} s, by Q1's spread")
    for load in (1, 5, 10):
        t, amps, volts, watts = switch(100e-6, on=False, load=load)
        print(f"  off with {load} A flowing: below 5 V after {t[-1] * 1000:.0f} ms, Q1 {chip_warmer(watts, t[1]):.0f} degrees warmer")

    print("A short on a servo cable. Second line: its fuse is twice as slow as listed")
    for already in (True, False):
        for melts in (1, 2):
            seconds, peak, most, warmer, main = max((shorted(ohms, already, melts * SMALL_MELTS) for ohms in (0.05, 0.3, 0.7, 1.5)), key=lambda one: one[3])
            print(f"  {'while on, at worst' if already else 'switched on into it, at worst'}: the 4 A fuse opens after {seconds * 1000:.0f} ms, {peak:.0f} A, {most:.0f} W, Q1 {warmer:.0f} degrees warmer inside, main fuse {main:.0%} used up")
    print("  Can a hot spot in Q1 run away? 11 V x 0.72 degrees per watt x 0.027 A more per degree (its figure 3, below 14 A) = 0.2. It would from 1")

    print("Too much current, from 45 C air: Q1, 2815. Limits 175 and 150 C, but the solder and plastic want less than about 110")
    for name, servos, seconds in (("all 14 stuck at 60 %, 7.5 A fuse opens within 5 s", 12.4, 5), ("the same with a 10 A fuse, after 60 s", 12.4, 60), ("all stuck at 80 %, 7.5 A fuse", 19.1, 2.5),
                                  ("just below the 7.5 A fuse, 60 s", 7.4, 60), ("the program's limit: 6 A for 2 s", 6.0, 2), ("the program's limit: 3.5 A for 10 minutes", 3.5, 600), ("a normal walk, 10 minutes", 1.6, 600)):
        q1, u1 = stuck(servos, 1.5, seconds)
        print(f"  {name}: {q1:.0f} C, {u1:.0f} C")
    times = np.linspace(0.1, 60, 200)
    for servos in (1.6, 3.5, 7.4, 12.4):
        axes[1].plot(times, [stuck(servos, 1.5, t)[0] for t in times], label=f"{servos} A for the servos")
    axes[1].axhline(110, color="gray", lw=0.6), axes[1].set(title="Q1 in 45 C air, if no fuse opened", xlabel="seconds", ylabel="C", ylim=(40, 200))

    print("Wrong chargers")
    for volts in (12.6, 13.5, 15, 19, 24, -24):
        print(f"  {volts} V: {charger(volts)}")

    print("Does the timer hear the computer? J12 takes the signal in front of the adapter, so the servos can't pull it down")
    seen, lowest = message()
    print(f"  U2 sees a bit after {seen['U2', 'up'] * 1e6:.1f} us up and {seen['U2', 'down'] * 1e6:.1f} us down, at {lowest:.2f} V where 0.8 are enough. The longest low part of every message lasts 6 us at 1 Mbit/s")
    late = seen["adapter", "down"] - seen["adapter", "up"]
    print(f"  the adapter, behind 470 ohm, sees it after {seen['adapter', 'up'] * 1e6:.2f} us up and {seen['adapter', 'down'] * 1e6:.2f} us down. So {0.5 - late * 1e6:.2f} of the 0.5 us from the edge to the middle of a bit are left")
    for name, volts in (("The adapter breaks and puts the battery's 12.6 V on both wires", FULL), ("The same during the hardest spike", 15.9)):
        (pin, amps, watts), (_, more, _) = reaches_the_pi(volts)
        print(f"{name}: at most {pin:.2f} V at the Pi's pins, 3.8 are allowed. {amps * 1000:.0f} mA and {watts:.2f} W in the 470 ohm, {more * 1000:.0f} mA in the 1 k. The 100 ohm take {3300 / 100:.0f} mA")
    print("The bundle in the neck gets crushed, and 12 V touches the thin ground wire. The computer's pins stand 3.8 V, if a signal wire touches there too")
    for name, main in (("servo cable, 4 A fuse", False), ("the head's 12 V, main fuse", True)):
        for contact in (0, 0.05, 0.1, 0.3):
            amps, seconds, volts = crushed(contact, main)
            print(f"  {name}, contact of {contact} ohm: {amps:.0f} A, opens after {seconds * 1000:.0f} ms{' or later' if contact > 0.05 else ''}, {volts:.1f} V there")
    print(f"Key out, computer still on: J12 feeds U2 backward with {fed_backward():.1f} V. Without R21 {fed_backward(0):.1f} V, and it could go on working")
    print("The key's contacts are shaken open")
    for battery, worst in ((11.1, False), (9.6, True)):
        main_switch, timer = shaken(battery, worst)
        print(f"  battery {battery} V{', worst parts' if worst else ''}: the main switch holds for {main_switch * 1000:.0f} ms, the timer for {timer * 1000:.0f} ms")
    low, high = 0.45 * 220e3 * 0.99 * 4.7e-6 * 0.8 * 0.85, 0.45 * 220e3 * 1.01 * 4.7e-6 * 1.2 * 1.15
    print(f"Silence until the servos lose their power: {low:.2f} to {high:.2f} s, plus 0.02 s")

    print("Servos push energy back. The most seen in 1,600 simulated falls and get-ups is 0.18 J")
    for name, away in (("servos on", (BATTERY + Q1_HOT, 0)), ("timer has cut them off, back through Q1's own diode", (BATTERY + 0.05, 0.8)), ("button out, only the spike absorber left", None)):
        print(f"  {name}: 0.18 J in 0.02 s up to {braking(0.18, 0.02, away):.1f} V, 1 J in 0.1 s up to {braking(1.0, 0.1, away):.1f} V")

    for k, already in enumerate((True, False)):
        ohms = np.geomspace(0.03, 1.5, 8)
        axes[2].loglog(ohms, [shorted(o, already)[0] * 1000 for o in ohms], "-o", ms=3, label="while on" if already else "switched on into the short")
    axes[2].set(title="A shorted servo cable: when its fuse opens", xlabel="ohms in the short", ylabel="milliseconds")
    for axis in axes:
        axis.legend(fontsize=8), axis.grid(alpha=0.3)
    out = Path(__file__).parent / "_out"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "moments.png", dpi=110)


if __name__ == "__main__":
    main()

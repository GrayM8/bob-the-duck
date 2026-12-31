# How to read the fit test

Two small prints, one in each hard plastic, show which holes and gaps fit on your printer. Do them before the big parts, and again when you change the plastic. They are the only thing to print first.

## Print it

1. Run `uv run python fit_test.py` in this folder. It writes `fit_test_nylon.step` and `fit_test_asa.step` into `_out/`.
2. Print each one as it lies, with our settings for solid parts from [`slicer/`](slicer) and the same filament settings as the robot's parts. No supports.
3. The one in carbon nylon takes 5 g and 20 minutes, the one in ASA 4 g and 15 minutes. Let them cool for half an hour.

You also need eight M3 x 5.7 inserts, an M3 x 10 screw, a servo with two of its small screws, a 6804ZZ and a 6704ZZ bearing, a 2 mm hex key and calipers. Bearings, servo and screws go into the robot afterward.

## Read it

The numbers on the print are sizes as drawn. The printed holes are a little smaller, and that's fine: the number is what counts.

| Where | Try this | Right if | Now in use |
|---|---|---|---|
| Long strip | Measure its length | 100.0 mm. See below if it isn't | |
| Posts 4.1, 4.2, 4.3 | Melt in an insert, let it cool, then pull on a screw in it | 4.2 sits straight and level, with no ring of plastic pushed up and no bulge outside | `INSERT` 4.2 |
| Small posts, in carbon nylon .65, .75, .85 (that is 1.65 and so on), in ASA 1.7, 1.8, 1.9 | Turn one of the servo's small screws in and out, five times | The middle one still grips the fifth time and hasn't split | `PILOT_TAPPING` 1.75, `PILOT` 1.8 |
| Flat round post S | Look at it from below. In its pocket a skin closes the hole. Push it open with the 2 mm hex key, then put the M3 screw in from below | The bottom of the pocket is flat, with no threads hanging down. The skin breaks out clean, the screw falls through, and its head sits level | 3.4 mm hole, 6.4 mm pocket |
| Block | An insert in the big hole, a servo's screw in the small one. Both holes lie on their side | As in the posts | 4.2, and 2.0 in carbon nylon or 2.1 in ASA |
| Ring | Press the bearing in from above by hand: 6804ZZ in carbon nylon, 6704ZZ in ASA | It has three widths, each 1.6 mm deep. The bearing goes through the first two and stops at the third, so 3.2 mm deep | `BEARING_ROOM` 0.15 |
| Thick ring inside it, carbon nylon only | Press the 6804ZZ over it | It goes down 3.2 mm, over the first two of three widths | 19.95 mm |
| Channel .2 to .1, carbon nylon only | Slide a servo in, its narrow way across, from the .2 end | It goes 10 mm deep by hand, over the first two of three widths, and doesn't rattle there | `SNUG` 0.15 |

**If the strip isn't 100 mm long,** the plastic shrank as it cooled. For 99.5 mm, set the filament's shrinkage to 99.5% in the slicer, print again, and only then read the holes. Don't put shrinkage into a drawing.

**If another size is the right one in all rows,** such as 4.3 instead of 4.2, the printer makes holes too tight: set its hole compensation, 0.05 mm for each 0.1, and print again. If only one row is off, change that number in `design_rules.py` and run `uv run pytest`. One test compares it with the frame's own table in `hardware/body/design/frame_spec.py` and tells you if that needs the same change.

## Then

Print the turn and tilt link next (see `hardware/body/frame/README.md`). It's the one part that stands tilted on a foot of its own, and that is best tried while a failed print costs little.

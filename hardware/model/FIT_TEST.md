# How to read the fit-test print

One small print shows which holes and gaps fit on your printer, in your plastic. Do it before printing any real part, and again when you change the plastic.

## Print it
1. Run `uv run python fit_test.py` in this folder and open `_out/fit_test.stl` in the slicer. Leave it lying as it is.
2. Use the plastic the robot will be made of, a 0.4 mm nozzle, 0.2 mm layers and 3 walls. Set hole compensation to 0 and shrinkage to 100%. No supports. For ASA: dry filament, closed printer, 5 mm brim.
3. It takes about 18 g. My rough estimate is 50 minutes on a fast modern printer; the slicer will tell you the real time.
4. Let it cool for half an hour before you test it.

You also need calipers, a few M2, M2.5 and M3 screws, four M3 x 5.7 inserts, an M3 nut, one 6804ZZ bearing and one servo.

## Read it
The numbers on the print are sizes as drawn. The printed holes are a little smaller, and that's fine: the number is what counts.

| Where | Try this | Best one | Now in `design_rules.py` |
|---|---|---|---|
| Long edge of the plate | Measure it | 100.0 mm | nothing: see below |
| A, holes 3.3 to 3.5 / 2.9, 3.0 / 2.4, 2.5 | Drop in an M3 / M2.5 / M2 screw | The smallest it falls through by itself | `CLEARANCE` 3.4 / 3.0 / 2.5 |
| B, holes 2.6 to 2.8 / 2.1 to 2.3 / 1.8 | Drive in an M3 / M2.5 / M2 screw, take it out, five times | The biggest that still grips the fifth time. A split or white post is too tight | `PILOT` 2.7 / 2.2 / 1.8 |
| C, holes 4.0 to 4.3 | Melt in an M3 insert, let it cool, then pull on a screw in it | Sits straight and level, with no ring of plastic pushed up and no bulge outside | `INSERT` 4.2, wall 1.6 |
| C, six-sided 5.6 to 5.8 | Push in an M3 nut | Goes in by thumb and can't turn | `NUT_ROOM` 0.2 (that is 5.7) |
| D, slots .1 to .3 | Push in the loose tab | Snug: by hand, no rattle. Slide: moves easily. Free: falls through | `SNUG` 0.15, `SLIDE` 0.2, `FREE` 0.3 |
| Long block, holes on their side | Screws as in A and B, an insert as in C | 3.4 lets an M3 through; 4.2 takes an insert; an M2.5 grips in 2.3 or 2.5 | `CLEARANCE`, `INSERT`, `PILOT_SIDEWAYS` 2.5 |
| Ring marked 32 | Press the bearing in from the open top by hand | It has three widths, 2 mm deep each: 32.3, 32.15, 32.0. It should go in 4 mm, so 3 mm stands out | `BEARING_ROOM` 0.15 |
| Pin marked 20 | Press the bearing over it | Widths 19.7, 19.85, 20.0. It should go down 4 mm | `BEARING_ROOM` 0.15 |
| Channel marked .1 .15 .2 | Slide a servo in, its narrow way across, from the .2 end | Goes past .15 by hand and doesn't rattle there | `SNUG` 0.15 |
| Clip S and its frame | Click it in and out 20 times | No crack and no white line where the arms start | `PLASTIC` stretch for ASA |
| All the numbers | Read them | You can read them all | `TEXT` |

**If the plate isn't 100 mm long,** the plastic shrank as it cooled. For 99.5 mm, set the filament's shrinkage to 99.5% in the slicer, print again, and only then read the holes and the bearing ring. Don't put shrinkage into a drawing.

## Then
Change the numbers in `design_rules.py` to the best ones and run `uv run pytest`. Every part takes its sizes from there. One test compares them with the frame's own table in `hardware/body/design/frame_spec.py`, so it will tell you if that needs the same change.

This print shows what fits. It doesn't show how much load a part can take.

Print the turn and tilt link next, from `head_neck_link_to_print.step` (see `hardware/body/frame/README.md`). It's the one part that stands tilted on a foot of its own, and that is best tried while a failed print costs little.

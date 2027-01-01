# Fewer kinds of screws

**For the day after Bob v0.1.0.** One kind is gone already: the head's deck and the neck plates of neck v4 use screws that were there before. The rest is not changed yet. Three more kinds go, which leaves 13 to sort instead of 16, washers not counted. All four together save about $20, and of the M3 screws only eight still need the 2.5 mm hex key. Counted in the 3D model on December 30, 2026, with neck v4 and hip blocks v3. `uv run made_of.py --screws` counts again.

| Goes | Becomes | How many | What has to change |
|---|---|---|---|
| M3 x 5 round-head | M3 x 6 round-head, which we buy anyway for the places that show. Not the servos' own: their heads are taller, and there is little room | 12 | The plastic under the heads gets **1 mm thicker**, see below |
| M3 x 10 with a tall head | M3 x 10 round-head | 17 | Only the seats |
| M2.5 x 8 | M2.5 x 6 | 2 | The speaker's clamp, see below |

Round heads are 5.7 mm wide instead of 5.5 and 1.65 mm tall instead of 3, and take a 2 mm key instead of 2.5 (`BUTTON` and `SOCKET` in `design_rules.py`). So a seat drawn for a tall head has to be 0.2 mm wider. What is drawn with `screw_hole()` follows by itself when it says `"button"`.

## M3 x 5 to M3 x 6: the parts that get 1 mm thicker
Only under the heads, in a ring at least 5.7 mm wide. **A screw that sticks out further than today goes through the servo's free horn and scrapes its case,** so the part and the number in `horns()` in `screws.py` have to change together, together with the length there from 5 to 6.

| Part | At which horn | Screws | Head rests this far from the horn, now and then |
|---|---|---|---|
| `neck_head_link` | `head_pitch_horn` | 4 | 2.4, 3.4 mm: **no room yet**, see below |
| `left_thigh_inner_plate`, `right_thigh_inner_plate` | `*_hip_pitch_free_horn` | 8 | 2.35, 3.35 mm |

The heads then stand 1 mm further out. The neck cover and the hip bracket are close to them, so run `check.py` in all poses afterward.

**The left cheek of `neck_head_link` is the hard one.** Its heads end 22.95 mm from the middle today (`LEFT`, `THIN` in `hardware/body/frame/neck_links.py`, and 1.65 mm for the head), and the neck's plates and cover turn past at 24. With 1 mm more, 0.05 mm would be left. So the neck's left plate and cover have to move out there first. If they can't, these four stay M3 x 5, and the kind stays with them: then leave the other 8 as they are too.

The two neck plates have the thicker plastic and the M3 x 6 since neck v4.

## Tall heads to round heads
| Screws | Where it is drawn | To change |
|---|---|---|
| `head_screw_foot_left`, `_right`, M3 x 10 | `tray()` in the same file | `"socket"` becomes `"button"` in the hole and in the screw. The hole is 9 mm deep, so check that a 2 mm key reaches in |
| `deck_screw_1` to `_4`, M3 x 10 | `SHORT` in `new_frame.py`, holes in `hardware/body/frame/trunk_top_back.py` and `trunk_top_front.py` | `SHORT` becomes a round head |
| `power_board_screw_1` to `_4`, M3 x 10 | `SHORT`, and the holes of the power board | The same. The lower heads also give more room over the board |
| `battery_bar_screw`, M3 x 10 | `SHORT`, hole in `hardware/body/frame/battery_cradle.py` | The same |
| `button_screw_1`, `_2`, M3 x 10 | `SHORT`, holes in `hardware/body/frame/power_button.py` | The same |
| `head_yoke_screw_1` to `_4`, M3 x 10 | `short` in `new_neck.py`, holes in `head_neck_link()` in `hardware/body/frame/neck_links.py` | The same |

The eight M3 x 16 keep their tall heads: they carry the hip carrier and the battery, and the bigger key turns them tighter.

## The speaker's clamp
`speaker_holder()` in `new_head.py` puts the heads 2.4 mm over the back cover. An M2.5 x 6 would reach only 3.6 mm into the plastic instead of 5.6. Make the clamp 1.4 mm under the two heads, then it is 4.6 mm. That should do for a speaker this light, but nobody has calculated it. If it doesn't, leave this one as it is: it is two screws.

## Afterward
- `uv run --group dev pytest`, `uv run check.py`, and `judge_frame.py` for the neck links and the thigh plates.
- `hardware/build-page/parts.toml`: take out the rows for the four kinds. The build sheet counts the rest by itself.
- The thicker parts are new versions: say so in [docs/versions.md](../../docs/versions.md).

# Decisions

Newest first. Parts and layouts are not final.

## 2026-12-29
- **12 V servos in every joint** (Feetech STS3215-C018) instead of the 7.4 V ones. They cost the same. In simulation they walk faster and stay within what they can hold for long at 0.25 m/s, and the 7.4 V ones don't.
- **No bigger knee servos.** The STS3250 costs several times more, and at 12 V the ankles are the hottest joint, not the knees.
- **Our own walk** replaces the borrowed one. It leaves the head free to move, so the head can look around on its own.

  Same body, in simulation:

  | | Borrowed walk, 7.4 V | Ours, 7.4 V | Ours, 12 V |
  |---|---|---|---|
  | Top speed | 0.10 m/s | 0.41 m/s | 0.50 m/s |
  | Shoves survived, of 288 | 232 | 269 | 277 |
  | Hottest servo at 0.25 m/s, against its long-term limit | 2.8x (at 0.10 m/s) | 1.7x | 0.9x |

## 2026-12-28
- **Our own body:** closed armor in off-white and black. See [`hardware/body/`](../hardware/body/).
- **Keep six frame parts from two community mods for now**, credited in [IMPORTS.md](../IMPORTS.md). Maybe replace them with our own later. Adding screw mounts would be a good time.
- **One repo for the whole project.** No fork of Open Duck Mini or microduck. Parts of other projects are imported as they are needed.
- **Split by where code runs:** `robot/` and `server/`, with everything they must agree on in `shared/`.
- **Public from the start**, under the name `open-wigeon`.
- **Simulation first.** Model the robot, mock the sensors and prove the [goals](goals.md) in simulation before ordering or printing parts.
- **MIT for our own work.** Imported files keep their original license. See [IMPORTS.md](../IMPORTS.md).

## 2026-12-07
- **Robot:** Open Duck Mini v2 as the starting point for the body.
- **Stereo microphones**, no projector.
- **Depth sensor** (VL53L8CX) in the head instead of a spinning lidar.
- **More compute** than the stock Pi Zero 2W. Current pick: Radxa Zero 3W, 4 GB.

## Open questions
- The 12 V battery: three cells or six, and which protection board and charger? Can the rest of the electronics run from it?
- Should the neck keep the head level while walking? A simple version cut the sway from 20 to about 5 degrees in simulation.
- Is the depth sensor enough for navigation? Microduck's notes say theirs mostly sees under 1 m.
- What do the robot and server say to each other, and what does the robot do when the link drops?

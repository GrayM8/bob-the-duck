# Decisions

Newest first. Parts and layouts are not final.

## 2026-12-28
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
- Is the depth sensor enough for navigation? Microduck's notes say theirs mostly sees under 1 m.
- Are the 7.4 V servos fast enough for the legs? See [Open Duck Mini issue #48](https://github.com/apirrone/Open_Duck_Mini/issues/48).
- What do the robot and server say to each other, and what does the robot do when the link drops?

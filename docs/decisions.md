# Decisions

Newest first. Parts and layouts are not final.

## 2026-12-29
- **12 V servos in every joint** (Feetech STS3215-C018) instead of the 7.4 V ones. They cost the same. In simulation they walk faster and stay within what they can hold for long at 0.25 m/s, and the 7.4 V ones don't.
- **A ready-made battery pack** (three lithium cells in a row, 11.1 V, protection built in) instead of loose cells in holders. Less to wire and nothing to shake loose. The servo adapter, 5 V regulator and power switch we picked can all take the higher voltage.
- **The battery, charging jack and power switch stay in the body** on one printed cradle, instead of on the tail. The tail comes off without any wires on it.
- **No bigger knee servos.** The STS3250 costs several times more, and at 12 V the ankles are the hottest joint, not the knees.
- **Our own walk** replaces the borrowed one. It leaves the head free to move, so the head can look around on its own.

  Same body, in simulation:

  | | Borrowed walk, 7.4 V | Ours, 7.4 V | Ours, 12 V |
  |---|---|---|---|
  | Top speed | 0.10 m/s | 0.41 m/s | 0.50 m/s |
  | Shoves survived, of 288 | 232 | 269 | 277 |
  | Hottest servo at 0.25 m/s, against its long-term limit | 2.8x (at 0.10 m/s) | 1.7x | 0.9x |
- **A second policy for getting up after a fall**, separate from the walk. In simulation it got up from all 500 test falls on this body and walked on, 200 of them with random weights, weaker servos, delays, noisy sensors and slippery floors. It takes about 2 s, 5 s at worst. It props itself on its forehead and swings up, so the head takes about 80 N each time and up to about 180 N, mostly on the front of the hood, and has to be built for that. Now and then an eye ring touches the floor too.
- **Round screens for eyes** instead of LEDs behind plastic discs: two Waveshare RP2350-Touch-LCD-1.28, 38.5 mm across. Each has its own small processor and draws its own eye, so the robot's computer only sends short messages, over one serial wire that both eyes share. Their USB-C ports are only for loading software and sit under the black corner pads of the head, which come off as caps. A diode in each eye's 5 V wire keeps a plugged-in cable from powering the rest of the robot.
- **Joints turn less far than on the stock robot**, because our shells are in the way: the knee stops at 42 degrees backward, the ankle at 54 to 60 degrees either way and the neck at 33 degrees backward. The simulation now uses these limits, and the robot's own parts can bump into each other.
- **The new head gets the "Calm" face,** picked from three: all off-white, close to the first head, with the sensors in a tidy grid between the eyes. The eye screens stay blank in pictures until their style is designed. It is 5 mm longer than the first head (227 x 196 x 70 mm) and about 200 g heavier, at about 710 g. A thinner speaker, 2 watts instead of 5, keeps it that short. The echo cancelling was tuned for the bigger speaker, so both get tested on real parts.
- **A bigger depth sensor:** the RealSense D421, about $91, instead of the VL53L8CX. The small one sees 64 spots, the D421 thousands of points, enough to make out the legs of a table. It costs about 54 g with its heat plate, needs USB, and has no color, so the camera for driving stays a separate part. Whether a VL53L8CX stays beside it, for things closer than 20 cm, is being tested in simulation.
- **Driving from a web page the robot serves itself**, see [`robot/`](../robot/). Python on the robot, TypeScript for the page, a WebSocket for commands and state, WebRTC for video, Tailscale from outside the home, no ROS 2. The page doesn't need the server, so it lives in `robot/`.
- **All safety is on the robot, not in the page.** It stops walking after 0.3 s without commands. That answers what it does when the link drops.
- **Video is H.264, encoded once for everybody watching,** because the Radxa has hardware for it. In software it would be too slow.

## 2026-12-28
- **Our own body:** closed armor in off-white and black. See [`hardware/body/`](../hardware/body/).
- **Keep six frame parts from two community mods for now**, credited in [IMPORTS.md](../IMPORTS.md). Maybe replace them with our own later. Adding screw mounts would be a good time.
- **One repo for the whole project.** No fork of Open Duck Mini or microduck. Parts of other projects are imported as they are needed.
- **Split by where code runs:** `robot/` and `server/`, with everything they must agree on in `shared/`.
- **Public from the start**, under the name `open-wigeon`. Renamed `bob-the-duck` on 2026-12-29.
- **Simulation first.** Model the robot, mock the sensors and prove the [goals](goals.md) in simulation before ordering or printing parts.
- **MIT for our own work.** Imported files keep their original license. See [IMPORTS.md](../IMPORTS.md).

## 2026-12-07
- **Robot:** Open Duck Mini v2 as the starting point for the body.
- **Stereo microphones**, no projector.
- **Depth sensor** (VL53L8CX) in the head instead of a spinning lidar.
- **More compute** than the stock Pi Zero 2W. Current pick: Radxa Zero 3W, 4 GB.

## Open questions
- How does the robot stay awake while charging, and later use a walk-on charging mat? The charger only knows the pack is full when nothing else draws power, so the robot's computer would have to watch the battery and switch the charger off.
- Should the neck keep the head level while walking? A simple version cut the sway from 19 to about 3 degrees in simulation (`training/level_head.py`).
- Raspberry Pi 5 or Radxa Zero 3W? The D421 speaks for the Pi 5: people run cameras of its kind on one, and we found nobody running it on the Radxa.
- What do the robot and server say to each other? The page that drives it has its [messages](../shared/messages.json), the server doesn't yet.

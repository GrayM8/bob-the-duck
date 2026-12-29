# shared

The one place for anything the robot and the server must agree on: message definitions, joint names, limits and the robot model. The simulator uses the same definitions.

- `messages.json`: what the robot and the page that drives it say to each other, as a [JSON Schema](https://json-schema.org). The robot checks every message against it, and the page's TypeScript types are made from it. Raise `version` when a change would confuse the other side. The robot hangs up on a page with another version, and the page asks to be reloaded.
- `servos.json`: which way every servo's driving horn turns when its joint's angle grows, for today's legs and for our own. `uv run new_legs.py` in `hardware/model/` writes it from the 3D model. The servo driver isn't written yet: it will also need which way the servos count, which nobody has measured.

# Goals

What the robot should be able to do. This list decides the parts, the software and what the simulator has to prove. Which items make the first version is still to be decided.

## Moving
- Walk reliably without falling over constantly.
- Get up after a fall, if the body turns out to be mechanically able to. The simulator should tell us.
- Sit or rest with the motors off, and sit down safely when the battery is low.
- Notice when it is stuck or has been picked up.

## Driving it remotely
- **Must work:** a Bluetooth Xbox controller, paired directly to the robot so it works without wifi.
- **Stretch:** keyboard control from other computers, and an iOS app.
- Live video and basic telemetry on computers and phones, usable from outside the home over a private network such as Tailscale.
- Two-way audio while driving.
- A light that shows when the camera is live.

## Getting around by itself
- Avoid walls and anything else that could damage it.
- Don't fall off things it stands on, like a table or a step, if that is easy to build in.
- Wander safely.
- Know where it is in the home and go to a named room.
- Stay out of places marked as no-go zones, such as a thick rug.
- Maybe: find and look at a named object.
- No-go areas.

## Talking
How it could be done is in [a plan for hearing and speaking](hearing-and-speaking.md). It is a proposal, not decided.

- Hold a spoken conversation, using a local or a cloud model.
- Wake word, detected on the robot. Nothing is recorded or sent before it.
- A light or sound shows when the mic turns on and off. Once awake, no need to repeat the wake word. After a quiet period the mic turns off with a tone.
- Can be interrupted mid-sentence. "Stop" always works, even offline.
- Turn to face whoever is speaking.
- Reach the owner's other agents and tools, with a setting for read and write permission.
- Speak up by itself when something needs attention, with quiet hours.

## Personality
Secondary to everything above. Details to be decided.
- Expressive eyes, maybe small LCD panels.
- Antennas and sounds that match the mood, such as curiosity or anger.
- A headlamp for dark rooms.

## When things go wrong
- If the connection drops, it stops safely and doesn't damage itself. The wake word gives a recorded "can't connect" reply.
- It can still be walked somewhere and parked with the controller.
- When several things want control, the order is: stop, controller, app, voice, wandering.

## Open questions
- Does navigation between rooms need a lidar or a longer-range depth camera?
- How much battery does it need, and should it have a charging dock?
- Which parts, if any, should be metal instead of printed?

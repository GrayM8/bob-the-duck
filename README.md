# Bob the Duck

A small walking robot, based on the look of [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini), with its own software for talking, music, navigation and spatial awareness.

**Status:** planning. No parts or layouts are final and nothing has been built yet. The simulated robot can already be [driven from a phone or laptop](robot/README.md).

<img src="docs/bob.jpg" width="420" alt="Bob from the front, white and black, with two dark round eyes and two antennas">

A picture of the 3D model, taken with `hardware/body/pictures/photo.py`.

## How it is wired

![Bob's wiring: battery, power board, legs, neck and head](hardware/model/wiring.png)

Drawn from the robot's own model by `hardware/model/wiring_picture.py`, so it stays up to date. Nothing in it is built yet.

**Look at the hip and knee cables about every 20 hours of walking.** Every step bends them, and copper tires from that. With the wire and the ways we chose, they last at least 1,700 hours [by our calculation](hardware/model/bending_wire.md), but nobody has measured it, and the shop doesn't say how thin the wire's strands are. So look and feel for kinks, soft spots and worn covers at both hips and knees. Switch him off and take the battery out first. A break takes the force out of a leg, so he falls. This only holds for cables made from the wire with 168 thin strands: with ordinary wire, look after every 5 hours.

## What to buy

Nothing yet. [Bob's page](hardware/viewer/) shows him in 3D and lists every part with its price, shop and the day of the price. It also has the build steps and the [four checks](docs/results.md#to-do-on-the-real-parts) that come with them. All of it is made from the 3D model, so it fits the robot as he is drawn now.

## Versions

Every part and program has a number, listed in [docs/versions.md](docs/versions.md) with what is in use now and what changed when. Always say "head v3", never "the old head". A change that deserves one brings it along: `python docs/versions.py add head "What changed and why." --state "in use"`, in the same pull request.

**The whole robot** has versions with three numbers, such as Bob v0.2.1. Each is one fixed set of part versions that were checked together, with a tag and a [release](https://github.com/GrayM8/bob-the-duck/releases) that holds the 3D model, the parts list and what changed:

| Number | Goes up when |
|---|---|
| First | 1 is the first printed robot. After that: a robot that has to be built anew in large parts |
| Middle | Something bigger changed, such as the head, the walk or the frame |
| Last | Small things that nobody would notice from outside |

`python tools/release.py "What this robot is."` makes the next one out of what is in use, but only while all tests pass and the clash check is as new as the model. With `--try` it only shows what it would do.

## Test results

[docs/results.md](docs/results.md) has what came out of everything we have tested: how well he walks, gets up and wanders, which parts hold, what falls short, and the four things to check on the real parts. So far all of it is calculated or simulated. Older results stay, so versions can be compared. Whoever tests something adds it: `python docs/results.py add shoves "282 of 288" --on "walk v2" --from training/README.md`.

## How a change gets in

Every change comes to `main` through a pull request, which goes in by itself once its tests have passed. Nobody has to look at it first. Commit, then:

    python tools/ship.py "What changes, in one line" "What and why, in a sentence or two." --wait

It opens the pull request, waits for the tests, which takes up to six minutes, says what failed if something did, and brings your branch up to date afterward. `main` gets each one as a single commit. It refuses commits that would undo what others brought to `main`, so bring your branch up with `git rebase origin/main`, never with `git reset`. [`tools/which_tests.py`](tools/which_tests.py) says which tests a change starts, and the check "All tests" sums them up.

**Long calculations on several computers:** [`tools/spread.py`](tools/spread.py) spreads a list of jobs over this computer and others, Linux or Windows, and brings the results back. It can be stopped and goes on later, gives work to whoever has run dry, and deletes everything there at the end. Which computers there are stays in a file on yours: see [`computers.example.toml`](tools/computers.example.toml).

Before you clear a temp folder or a borrowed computer, `python tools/not_in_git.py <folder>` lists the files in it whose contents aren't in git yet, also over ssh. [`tools/guest.sh`](tools/guest.sh) keeps everything you do on a borrowed Linux computer in one folder and deletes it at a set time.

## Layout

| Folder | What goes in it |
|---|---|
| `robot/` | Runs on the robot: motors, balance, sensors, camera, audio in and out, safety, and the page to drive it |
| `server/` | Runs off the robot: agent, speech, music, navigation planning, memory |
| `shared/` | What both sides must agree on: messages, joint names, limits, robot model |
| `training/` | Simulation and walking policies |
| `hardware/` | 3D files, wiring, parts list, and the page that shows all of it |
| `tools/` | Getting changes into `main`, releases, jobs on several computers, setup, calibration, deploying to the robot |
| `docs/` | Decisions, versions, test results and notes |

A folder appears once something goes in it.

Anything that has to keep working when the wifi drops belongs in `robot/`.

Code and files taken from other projects are listed in [IMPORTS.md](IMPORTS.md).

## License

[MIT](LICENSE), except for files taken or adapted from other projects. Those keep their original license, which is named in [IMPORTS.md](IMPORTS.md) and, where the format allows, at the top of the file.

Every printed part of the robot is our own drawing. The idea and the look come from [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini) by Antoine Pirrone and everyone who worked on it, and from the mods by Jaime Machuca and Justin Andrews. Thank you!

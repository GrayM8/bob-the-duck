# Imports

Everything copied or adapted from another project, one line each, added in the same commit as the import.

Our own work is MIT. Imported files keep the license they came with, including after we change them.

When importing:

1. Check the license first. If there isn't one, link to the source instead of copying it.
2. Keep imported code in its own files, not pasted into ours.
3. Keep the original copyright notices, and add an `SPDX-License-Identifier` line where the format allows. If we change the file, say so at the top.
4. Put the full license text in `LICENSES/` the first time that license is used, and carry over the source's `NOTICE` file if it has one.
5. Add a line below.

| What | Where it is here | Source | Version or commit | License | Changed? |
|---|---|---|---|---|---|
| Open Duck Mini v2 robot model, its 3D shapes and one trained walking policy | `training/open_duck/` | [apirrone/Open_Duck_Mini](https://github.com/apirrone/Open_Duck_Mini) (`mini_bdx/robots/open_duck_mini_v2/` and `BEST_WALK_ONNX_2.onnx`) | `b23317a` | [Apache-2.0](LICENSES/Apache-2.0.txt) | Not these files. `hardware/model/parts/adapted.py` makes changed copies of some: both neck plates get a hole for the screw of the neck cover, the upper hip blocks slanted corners and the lower ones countersunk holes. The hip brackets, thigh plates and spacers in `hardware/body/frame/` are our own drawings that hold the same servos in the same places. The sole in `hardware/body/frame/feet.py` is our own drawing with the size and rounded edges of `foot_bottom_tpu` |
| Head bearing mount from Justin Andrews' (Codezombie23) park-style head mod | `bearing_mount` in `hardware/body/frame/` and `hardware/body/design/frame/` | [apirrone/Open_Duck_Mini](https://github.com/apirrone/Open_Duck_Mini/tree/v2/print/mods/Justins_Park_Head_Mod) | `05abe57` | [Apache-2.0](LICENSES/Apache-2.0.txt) | File format (STEP to BREP and OBJ). `hardware/body/design/new_head.py` cuts two pockets for nuts into it |
| Three trunk frame parts and two shin plates from Jaime Machuca's (jmachuca77) mods, which aim for a look closer to Disney's BD-X | `trunk_*` and `*_shin_plate` in `hardware/body/frame/` and `hardware/body/design/frame/` | [apirrone/Open_Duck_Mini](https://github.com/apirrone/Open_Duck_Mini/tree/v2/print/mods/v2_Jaimes_Mods) | `374bc37` | [Apache-2.0](LICENSES/Apache-2.0.txt) | File format (STEP to BREP and OBJ), and four screw holes in the OBJ of `trunk_top_back` |
| [Inter](https://github.com/rsms/inter) and [Space Grotesk](https://github.com/floriankarsten/space-grotesk) fonts | embedded in `hardware/build-page/index.html` | [google/fonts](https://github.com/google/fonts) (`ofl/inter/`, `ofl/spacegrotesk/`) | `dbfdcd6`, `00a38a5` | [OFL-1.1](LICENSES/OFL-1.1.txt) | Cut down to the characters and weights the page uses |
| [three.js](https://github.com/mrdoob/three.js), [three-mesh-bvh](https://github.com/gkjohnson/three-mesh-bvh) and the [B612](https://github.com/polarsys/b612) font | not in the repo: npm installs them, and the built page of `hardware/viewer/` contains them, with their licenses in `licenses.txt` | npm (`three`, `three-mesh-bvh`, `@fontsource/b612`) | 0.187.0, 0.10.1, 5.3.1 | MIT, MIT, [OFL-1.1](LICENSES/OFL-1.1.txt) | No |
| How a servo's friction is described and written into MuJoCo, and five solver settings that keep that friction stiff. No code | `training/servo.py`, `training/learn/servo_actuator.py` | [Rhoban/bam](https://github.com/Rhoban/bam) (`bam/mjlab.py`, `docs/theory/`) | `1a5cd29` | [Apache-2.0](LICENSES/Apache-2.0.txt) | Yes, rewritten for this servo |

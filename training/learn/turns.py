"""Writes into a walk's own file how much turning to ask it for, when it always turns a fixed share faster or slower than told.

    python turns.py walk.onnx 0.83 corrected.onnx     # told to turn by 0.5 rad/s, it is asked for 0.415

robot/mind.py reads it from there. It is another walk then: judge all of it again, turning left and right, slowly and fast, and curves.
"""

import sys

import onnx


def main():
    source, share, target = sys.argv[1:]
    model = onnx.load(source)
    kept = [one for one in model.metadata_props if one.key != "ask_to_turn"]
    del model.metadata_props[:]
    model.metadata_props.extend(kept)
    model.metadata_props.add(key="ask_to_turn", value=str(float(share)))
    onnx.save(model, target)
    print(target, "is asked for", float(share), "of the turning he is told")


if __name__ == "__main__":
    main()

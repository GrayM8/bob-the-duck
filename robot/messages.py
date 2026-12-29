"""Reads and checks messages against shared/messages.json."""

import json
from pathlib import Path

import fastjsonschema

SCHEMA = json.loads(
    (Path(__file__).parent.parent / "shared" / "messages.json").read_text(encoding="utf-8")
)
VERSION = SCHEMA["version"]


class BadMessage(ValueError):
    pass


def checks(side: str) -> dict:
    """A check for each type of message that one side may send."""
    names = [one["$ref"].split("/")[-1] for one in SCHEMA["definitions"][side]["oneOf"]]
    parts = {name: SCHEMA["definitions"][name] for name in names}
    return {
        part["properties"]["type"]["const"]: fastjsonschema.compile(
            {**part, "definitions": SCHEMA["definitions"]}
        )
        for part in parts.values()
    }


TO_ROBOT = checks("ToRobot")
FROM_ROBOT = checks("FromRobot")


def check(message, allowed=TO_ROBOT) -> dict:
    kind = message.get("type") if isinstance(message, dict) else None
    if not isinstance(kind, str) or kind not in allowed:
        raise BadMessage("unknown type")
    try:
        return allowed[kind](message)
    except fastjsonschema.JsonSchemaException as error:
        raise BadMessage(str(error)) from None


def no_such_number(text: str):
    raise BadMessage(f"{text} is not a number")  # Python would take NaN and Infinity


def read(text: str) -> dict:
    """A message from a page, or BadMessage."""
    try:
        return check(json.loads(text, parse_constant=no_such_number))
    except (json.JSONDecodeError, RecursionError) as error:
        raise BadMessage(str(error)) from None

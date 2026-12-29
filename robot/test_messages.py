import pytest

from messages import FROM_ROBOT, TO_ROBOT, BadMessage, read

DRIVE = (
    '{"type": "drive", "number": 1, "seen": 5, "forward": 0.5, "left": 0, "turn_left": -1,'
    ' "look_up": 0, "look_left": 0}'
)


def test_reads_good_messages():
    assert read(DRIVE)["forward"] == 0.5
    assert read('{"type": "stop"}') == {"type": "stop"}


@pytest.mark.parametrize(
    "text",
    [
        "", "stop", "null", "[]", "7", '"stop"', "{}", "[" * 100_000,
        '{"type": "fly"}', '{"type": ["stop"]}', '{"type": null}', '{"type": "state"}',
        '{"type": "stop", "please": true}',
        '{"type": "take_control"}', '{"type": "take_control", "take_over": 1}',
        DRIVE.replace("0.5", "1.01"), DRIVE.replace("0.5", "-7"), DRIVE.replace("0.5", "1e999"),
        DRIVE.replace("0.5", "NaN"), DRIVE.replace("0.5", "Infinity"),
        DRIVE.replace("0.5", '"0.5"'), DRIVE.replace("0.5", "true"), DRIVE.replace("0.5", "null"),
        DRIVE.replace('"number": 1', '"number": 1.5'), DRIVE.replace('"number": 1', '"number": -1'),
        DRIVE.replace('"number": 1, ', ""),
    ],
)  # fmt: skip
def test_refuses_bad_ones(text):
    with pytest.raises(BadMessage):
        read(text)


def test_every_type_belongs_to_one_side():
    assert set(TO_ROBOT) & set(FROM_ROBOT) == {"hello"}

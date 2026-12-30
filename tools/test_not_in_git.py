"""Does it find what git doesn't have, and only that?"""

from not_in_git import files, missing, names


def test_names_are_gits_own():
    assert names(b"hello\n")[0] == "ce013625030ba8dba906f756967f9e9ca394464a"  # what `git hash-object` says
    assert names(b"hello\r\n")[1] == names(b"hello\n")[0]


def test_finds_only_what_is_missing(tmp_path):
    (tmp_path / "libs").mkdir()
    for name, text in {"saved.py": "a\r\n", "lost.py": "b", "lost_copy.py": "b", "picture.png": "c", "libs/other.py": "d"}.items():
        (tmp_path / name).write_bytes(text.encode())
    lines = files(str(tmp_path), ["py"], ["libs"], 3)
    assert len(lines) == 3
    found = missing(lines, {names(b"a\n")[0]})
    assert len(found) == 1 and "/lost" in found[0][4]

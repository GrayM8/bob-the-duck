"""release.py from "what is in use now" to a release, with a repo on disk and a stand-in for GitHub (pretend_gh.py)."""

import json
import shutil
import sys

import pytest
import release
import ship
from test_ship import DOCS, HERE, Desk, lock_main

ABOUT = {
    "parts": [
        {"id": "head_hood", "name": "Head hood", "kind": "printed", "material": "ASA", "maker": "", "version": "Head v4.4", "grams": 78.4},
        *[{"id": f"screw_{n}", "name": "M3 x 10 screw", "kind": "screw", "material": "steel", "maker": "", "version": "", "grams": 0.9} for n in range(3)],
        {"id": "horn", "name": "Horn", "kind": "bought", "material": "", "maker": "", "version": "", "grams": 2},
    ],
    "rows": [
        {"name": "ASA filament, 1 kg", "parts": ["head_hood"], "with": []},
        {"name": "M3 x 10 round-head screw", "parts": ["screw_0", "screw_1", "screw_2"], "with": []},
        {"name": "Big servo", "parts": [], "with": ["horn"]},
    ],
    "clashes": [{"ok": True, "gap": -0.2}, {"ok": False, "gap": -1.5}, {"ok": False, "gap": 0.4}],
}
WHAT = "The first whole robot that is worth keeping."


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A helper's folder with the real list of versions, and release.py working in it."""
    desk = Desk(tmp_path)
    shutil.copytree(DOCS, desk.work / "docs", ignore=shutil.ignore_patterns("__pycache__"))
    listed = desk.work / "docs" / "versions.json"
    data = json.loads(listed.read_text(encoding="utf-8"))
    data.pop("robot", None)  # so that the next one is the first, whatever there is by now
    listed.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    (desk.work / "docs" / "versions.md").write_text(release.versions.page(data), encoding="utf-8", newline="\n")
    desk.commit({".gitignore": "tools/_out/\n__pycache__/\n"}, "The list")
    desk.git("push", "-q", "origin", "HEAD:main")
    monkeypatch.chdir(desk.work)
    monkeypatch.setenv("PRETEND_GH", str(desk.state))
    monkeypatch.setattr(ship, "GH", [sys.executable, str(HERE / "pretend_gh.py")])
    monkeypatch.setattr(ship, "EVERY", 0)
    monkeypatch.setattr(release, "ROOT", desk.work)
    for name in ("HERE", "DATA", "PAGE", "PICTURES"):
        monkeypatch.setattr(release.versions, name, desk.work / getattr(release.versions, name).relative_to(DOCS.parent))
    monkeypatch.setattr(release, "clash_check_is_new", lambda: True)

    def model_files(folder):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "robot.glb").write_bytes(b"glTF")
        return ABOUT

    monkeypatch.setattr(release, "model_files", model_files)
    monkeypatch.setattr(release, "shopping_list", lambda folder: (folder / "shopping-list.csv").write_text("Got it"))
    monkeypatch.setattr(release, "print_files", lambda folder: (folder / "print-files.zip").write_bytes(b"PK"))
    return desk


def make(monkeypatch, *words):
    monkeypatch.setattr(sys, "argv", ["release.py", *words])
    release.main()


def test_from_what_is_in_use_to_a_release(desk, monkeypatch, capsys):
    desk.set(events=["running", "passed"], main=["in_progress", "success"])
    make(monkeypatch, WHAT)
    out = desk.get("releases")["v0.1.0"]
    assert out["files"] == ["robot.glb", "parts.csv", "shopping-list.csv", "print-files.zip"]
    head = release.versions.in_use(release.versions.load()["head"])["version"]
    assert f"| Head | {head} |" in out["notes"] and "2 open: 1 times something overlaps" in out["notes"] and "Nothing of this robot is printed" in out["notes"]
    commit = desk.git("rev-parse", "main", at=desk.get("origin"))
    assert f"{commit}/docs/versions/head-" in out["notes"]
    assert desk.git("rev-parse", "v0.1.0^{commit}", at=desk.get("origin")) == commit
    assert desk.git("log", "-1", "--format=%s", "main", at=desk.get("origin")) == "Bob v0.1.0, a version of the whole robot (#1)"
    assert "v0.1.0" in desk.on_main("docs/versions.md")
    with pytest.raises(SystemExit, match="Nothing in use has changed"):
        make(monkeypatch, "The same once more, please.")
    with pytest.raises(SystemExit, match="has its release already"):
        make(monkeypatch, "--go-on")


def test_a_part_that_comes_to_main_meanwhile_goes_in_too(desk, monkeypatch, capsys):
    data = release.versions.load()
    was = release.versions.in_use(data["head"])
    data["head"]["versions"].append({**was, "version": release.versions.next_version(data["head"], False), "what": "A lower hood."})
    release.versions.set_state(data["head"], data["head"]["versions"][-1], "in use")
    new = data["head"]["versions"][-1]["version"]
    theirs = {"docs/versions.json": json.dumps(data, indent=2, ensure_ascii=False) + "\n", "docs/versions.md": release.versions.page(data)}
    desk.set(events=["running", theirs, "running", "passed", "running", "passed"])
    make(monkeypatch, WHAT)
    said = capsys.readouterr().out
    assert f"head {was['version']} to {new}. That goes in too" in said, said
    listed = json.loads(desk.on_main("docs/versions.json"))
    assert listed["robot"]["versions"][-1]["parts"]["head"] == new and len(listed["robot"]["versions"]) == 1
    assert f"| Head | {new} |" in desk.get("releases")["v0.1.0"]["notes"]
    assert desk.git("rev-parse", "v0.1.0^{commit}", at=desk.get("origin")) == desk.git("rev-parse", "main", at=desk.get("origin"))
    assert desk.get("number") == 2


def test_the_second_one_says_what_changed(desk, monkeypatch):
    data = release.versions.load()
    release.versions.next_robot(data, WHAT)
    head = data["head"]["versions"]
    was = release.versions.in_use(data["head"])
    head.append({**was, "version": release.versions.next_version(data["head"], False), "what": "A lower hood."})
    release.versions.set_state(data["head"], head[-1], "in use")
    one = release.versions.next_robot(data, "A friendlier head.")
    assert one["version"] == "v0.2.0"
    said = release.notes(data, one, ABOUT, [], "a" * 40)
    assert f"- **Head {head[-1]['version']}** (was {was['version']}): A lower hood." in said


@pytest.mark.parametrize("state, answer", [("failure", "didn't pass"), ("cancelled", "didn't pass")])
def test_not_while_main_is_red(desk, monkeypatch, state, answer):
    desk.set(main=[state])
    with pytest.raises(SystemExit, match=answer):
        make(monkeypatch, WHAT)
    assert desk.get("number") == 0 and not desk.get("releases")


def test_not_with_an_old_clash_check(desk, monkeypatch):
    monkeypatch.setattr(release, "clash_check_is_new", lambda: False)
    with pytest.raises(SystemExit, match="older than the model"):
        make(monkeypatch, WHAT)
    assert desk.get("number") == 0


def test_not_with_commits_of_my_own(desk, monkeypatch):
    desk.commit({"hood.txt": "low\n"}, "Lower")
    with pytest.raises(SystemExit, match="is made from main"):
        make(monkeypatch, WHAT)


def test_only_showing_it_changes_nothing(desk, monkeypatch):
    make(monkeypatch, WHAT, "--try")
    folder = desk.work / "tools" / "_out" / "v0.1.0"
    assert sorted(file.name for file in folder.iterdir()) == ["notes.md", "parts.csv", "print-files.zip", "robot.glb", "shopping-list.csv", "versions.md"]
    assert desk.git("status", "--porcelain") == "" and desk.get("calls") == []


def test_the_parts_list():
    lines = release.parts_list(ABOUT).splitlines()
    assert lines[1:] == ['1,Head hood,printed,ASA,,Head v4.4,78.4,"ASA filament, 1 kg"', "1,Horn,bought,,,,2,comes with Big servo", "3,M3 x 10 screw,screw,steel,,,0.9,M3 x 10 round-head screw"]


def test_it_waits_while_another_worktree_fetches(desk, monkeypatch):
    desk.set(events=["passed"])
    waits = lock_main(desk, monkeypatch, gone_after=2)
    make(monkeypatch, WHAT)
    assert len(waits) >= 2 and "v0.1.0" in desk.get("releases")

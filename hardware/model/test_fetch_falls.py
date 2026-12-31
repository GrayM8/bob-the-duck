"""Do the falls that every frame part is judged on arrive whole and in the right place?"""
import gzip
import hashlib
import json

import fetch_falls
import loads
import pytest


@pytest.fixture
def release(tmp_path, monkeypatch):
    """A release on this disk, with two small files."""
    texts = {"day.json.gz": {"recording": "today"}, "night.json.gz": {"recording": "older"}}
    folder = tmp_path / "release"
    folder.mkdir()
    known = {}
    for name, text in texts.items():
        data = gzip.compress(json.dumps(text).encode(), mtime=0)
        (folder / name).write_bytes(data)
        known[name] = fetch_falls.FALLS[name][0], hashlib.sha256(data).hexdigest()
    monkeypatch.setattr(fetch_falls, "FALLS", known)
    monkeypatch.setattr(loads, "recording", lambda: "today")
    return folder


def test_every_file_lands_where_it_belongs(release, tmp_path):
    assert fetch_falls.fetch(tmp_path / "out", release.as_uri())
    assert json.loads((tmp_path / "out" / "single_events.json").read_text())["recording"] == "today"
    assert json.loads((tmp_path / "out" / "earlier" / "the night.json").read_text())["recording"] == "older"


def test_a_damaged_file_changes_nothing(release, tmp_path):
    (release / "night.json.gz").write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError, match="checksum"):
        fetch_falls.fetch(tmp_path / "out", release.as_uri())
    assert not (tmp_path / "out").exists()


def test_falls_for_other_loads_change_nothing(release, tmp_path, monkeypatch):
    monkeypatch.setattr(loads, "recording", lambda: "tomorrow")
    assert not fetch_falls.fetch(tmp_path / "out", release.as_uri())
    assert not (tmp_path / "out").exists()


def test_what_is_packed_can_be_fetched(tmp_path, capsys):
    out = tmp_path / "out"
    (out / "earlier").mkdir(parents=True)
    (out / "single_events.json").write_text("{}")
    (out / "earlier" / "the night.json").write_text("[]")
    fetch_falls.pack(tmp_path / "packed", out)
    data = (tmp_path / "packed" / "the-night.json.gz").read_bytes()
    assert gzip.decompress(data) == b"[]" and hashlib.sha256(data).hexdigest() in capsys.readouterr().out

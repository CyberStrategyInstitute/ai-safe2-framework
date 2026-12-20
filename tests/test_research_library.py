"""Protect stable report IDs, historical lookup and current links."""

import json

import pytest

from scripts import research_library as library


@pytest.mark.parametrize("title", ["v35 C86", "C63", "v3.1 Governance", "C63 Clause Evidence"])
def test_reject_version_or_decision_in_filename(title):
    with pytest.raises(ValueError):
        library.filename("087", title)


def test_name_and_number_are_stable():
    assert library.filename("087", "Revision-Bound Clause Evidence and Source Disposition") == (
        "087-Revision-Bound-Clause-Evidence-and-Source-Disposition.md"
    )
    rows = library.records()
    assert rows["087"]["decision"] == "C63"
    assert rows["024"]["next"] == rows["025"]["path"]
    assert rows["025"]["previous"] == rows["024"]["path"]


def test_duplicate_number_is_rejected(tmp_path, monkeypatch):
    source = json.loads((library.LIB / "notes.json").read_bytes())
    (tmp_path / "notes.json").write_text(json.dumps(source + [source[0]]), encoding="utf8")
    monkeypatch.setattr(library, "LIB", tmp_path)
    with pytest.raises(ValueError, match="Duplicate ID"):
        library.records()


@pytest.mark.parametrize("target", ["retired", "missing", "anchor"])
def test_broken_research_links_fail(tmp_path, monkeypatch, target):
    rows = library.records()
    old = rows["087"]["aliases"][0]
    ref = {"retired": old, "missing": "999-Missing-Topic.md",
           "anchor": rows["087"]["path"].split("/")[-1] + "#missing"}[target]
    (tmp_path / "README.md").write_text(f"[Read](research/{ref})", encoding="utf8")
    monkeypatch.setattr(library, "ROOT", tmp_path)
    monkeypatch.setattr(library, "LIB", tmp_path / "research")
    library.LIB.mkdir()
    for row in rows.values():
        (tmp_path / row["path"]).write_text(library.header(row), encoding="utf8")
    monkeypatch.setattr(library.subprocess, "check_output", lambda *a, **kw: b"README.md")
    with pytest.raises(ValueError, match={"retired": "obsolete", "missing": "unregistered",
                                          "anchor": "missing anchor"}[target]):
        library.validate(rows)

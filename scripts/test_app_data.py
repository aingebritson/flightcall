#!/usr/bin/env python3
"""Tests for build_app_data.py: its rules, and the app.json of every live county."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_app_data import (
    MIN_YEARS_RECORDED,
    better_here,
    build,
    load_json,
    project_root,
    where_to_look,
    years_recorded,
)

ROOT = project_root()


def test_one_time_visitors_are_not_specialties():
    """A crowd-drawing one-off is left out; a scarce bird of most years stays in."""
    birds = {
        "Limpkin": {"c": "limpki", "y": 1},
        "Louisiana Waterthrush": {"c": "louwat", "y": 10},
        "Kentucky Warbler": {"c": "kenwar", "y": MIN_YEARS_RECORDED - 1},
        "Rock Pigeon": {"c": "rocpig", "y": None},
    }
    species = [{"common_name": n, "lift": 9.0, "detection_count": 50} for n in birds]
    assert [code for code, _ in better_here(species, birds)] == ["louwat", "rocpig"]
    print("✓ One-time visitors are left out of 'Better here than elsewhere'")


def test_years_unknown_is_not_zero():
    presence = {"Mourning Warbler": {"years": 10, "last_year": 2025}}
    assert years_recorded("Mourning Warbler", presence, "passage") == 10
    assert years_recorded("Rock Pigeon", presence, "year") is None
    assert years_recorded("Limpkin", presence, "rare") == 0
    assert years_recorded("Limpkin", {}, "rare") is None
    print("✓ A regular bird missing from the year counts is unknown, not absent")


def test_where_to_look_relaxes_only_when_needed():
    def spots(*counts):
        return [{"locality_id": f"L{n}", "occurrence_rate": .5, "lift": 1, "detection_count": n}
                for n in counts]
    assert [h[0] for h in where_to_look(spots(6, 30, 40, 50))] == ["L30", "L40", "L50"]
    assert [h[0] for h in where_to_look(spots(6, 12, 40))] == ["L6", "L12", "L40"]
    assert where_to_look(spots(1, 2)) == []
    print("✓ Hotspot rankings prefer well-supported records")


def test_live_counties():
    """Files are current, and every link in them leads to a page that exists."""
    live = [c["slug"] for c in load_json(ROOT / "counties.json")["counties"] if c["status"] == "live"]
    for slug in live:
        data = load_json(ROOT / slug / "data" / "app.json")
        assert data == build(ROOT, slug), f"{slug}: app.json is stale; run build_app_data.py"

        codes = {s["c"] for s in data["species"]}
        ids = {h["i"] for h in data["hotspots"]}
        assert len(codes) == len(data["species"]), f"{slug}: duplicate species codes"
        assert len(ids) == len(data["hotspots"]), f"{slug}: duplicate hotspots"
        for s in data["species"]:
            assert len(s["f"]) == 48, f"{slug}: {s['n']} does not have 48 weeks"
            assert {h[0] for h in s["h"]} <= ids, f"{slug}: {s['n']} links to a missing hotspot"
        for h in data["hotspots"]:
            assert {x[0] for x in h["a"] + h["m"]} <= codes, f"{slug}: {h['n']} links to a missing bird"
    print(f"✓ app.json is current and fully linked in {len(live)} live counties")


if __name__ == "__main__":
    print("Running app data tests...\n")
    test_one_time_visitors_are_not_specialties()
    test_years_unknown_is_not_zero()
    test_where_to_look_relaxes_only_when_needed()
    test_live_counties()
    print("\n✓ All app data tests passed!")

#!/usr/bin/env python3
"""
Tests that a species has one code per county, in every file that carries codes.

The county app joins species data and hotspot data by code, so a mismatch shows
the wrong bird's hotspots or a "Species not found" page. The data tests read the
files served for every live county and compare them by common name.
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from utils.species_codes import (
    assign_species_codes,
    load_code_registry,
    region_species_codes,
)

ROOT = Path(__file__).resolve().parent.parent


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def live_counties():
    counties = load_json(ROOT / 'counties.json')['counties']
    return [c['slug'] for c in counties if c['status'] == 'live']


def coded_entries(data):
    """Yield (common name, code) for every coded species entry in a data file."""
    if isinstance(data, list):
        for item in data:
            yield from coded_entries(item)
    elif isinstance(data, dict):
        if 'code' in data:
            yield data.get('common_name', data.get('name')), data['code']
        for value in data.values():
            yield from coded_entries(value)


def hotspot_entries(slug):
    """Yield (file name, common name, code) from a county's hotspot files."""
    data_dir = ROOT / slug / 'data'

    top = load_json(data_dir / 'top_hotspots_by_species.json')['species']
    assert top, f"{slug}: no species in top_hotspots_by_species.json"
    for code, entry in top.items():
        yield 'top_hotspots_by_species.json', entry['common_name'], code

    for filename in ('notable_species_by_hotspot.json', 'common_species_by_hotspot.json'):
        entries = list(coded_entries(load_json(data_dir / filename)))
        assert entries, f"{slug}: no species in {filename}"
        for name, code in entries:
            yield filename, name, code


def test_live_county_codes_match():
    """Codes are unique, and hotspot files use the species page's code for each bird."""
    problems = []
    for slug in live_counties():
        species = load_json(ROOT / slug / 'data' / 'species_data.json')
        page_codes = {s['name']: s['code'] for s in species}
        if len(set(page_codes.values())) != len(species):
            problems.append(f"{slug}: duplicate codes in species_data.json")

        for filename, name, code in set(hotspot_entries(slug)):
            if name not in page_codes:
                problems.append(f"{slug}: {filename} links to {name}, which has no species page")
            elif page_codes[name] != code:
                problems.append(f"{slug}: {name} is {page_codes[name]} in species_data.json "
                                f"but {code} in {filename}")

    assert not problems, (
        f"{len(problems)} species code problem(s); "
        "run python3 scripts/sync_species_codes.py\n  " + "\n  ".join(sorted(problems))
    )
    print(f"✓ Codes match by name in {len(live_counties())} live counties")


def test_all_files_match_registry():
    """Every other generated file agrees with the region's registry too."""
    problems = []
    for slug in live_counties():
        region = ROOT / 'regions' / slug
        registry = load_code_registry(region)
        assert registry, f"{slug}: no species code registry"

        output = region / 'hotspot_guide_output'
        paths = [
            region / f'{slug}_species_data.json',
            *(ROOT / slug / 'data').glob('*species*.json'),
            *(output / 'index').glob('*species*.json'),
            *(output / 'hotspots').glob('*.json'),
            *(output / 'species').glob('*.json'),
        ]
        for path in paths:
            data = load_json(path)
            entries = set(coded_entries(data))
            # washtenaw/data/species.json also lists hybrids, which have no
            # registered code; they still must not reuse another bird's code
            wrong = [(n, c) for n, c in entries if registry.get(n, c) != c]
            if wrong or len({c for _, c in entries}) != len(entries):
                problems.append(f"{path.relative_to(ROOT)}: {wrong or 'duplicate codes'}")
            if path.parent.name == 'species' and path.stem != data['species']['code']:
                problems.append(f"{path.relative_to(ROOT)}: file name does not match code")

        for entry in load_json(output / 'index' / 'species_index.json')['species']:
            if not (output / entry['file']).exists():
                problems.append(f"{slug}: species_index.json points at missing {entry['file']}")

    assert not problems, (
        f"{len(problems)} file(s) disagree with the registry; "
        "run python3 scripts/sync_species_codes.py\n  " + "\n  ".join(problems[:20])
    )
    print("✓ All generated files match their region's registry")


def test_pipelines_agree_in_any_order():
    """Two pipelines with different species lists get the same code for each bird."""
    all_species = ['American Golden-Plover', 'American Goldfinch', 'Black-throated Gray Warbler',
                   'Black-throated Green Warbler', 'Blackburnian Warbler', 'Blackpoll Warbler']
    at_hotspots = ['American Goldfinch', 'Black-throated Green Warbler', 'Blackburnian Warbler',
                   'Blackpoll Warbler']
    assert assign_species_codes(at_hotspots).items() - assign_species_codes(all_species).items(), \
        "Test species must collide, or this test proves nothing"

    for first, second in ((all_species, at_hotspots), (at_hotspots, all_species)):
        with tempfile.TemporaryDirectory() as tmp:
            first_codes = region_species_codes(Path(tmp), first)
            second_codes = region_species_codes(Path(tmp), second)
            for name in at_hotspots:
                assert first_codes[name] == second_codes[name], f"{name} changed code"
            assert len(set(second_codes.values())) == len(all_species), "Codes not unique"
    print("✓ Codes do not depend on which pipeline runs first")


def test_new_species_keeps_existing_codes():
    """A newly recorded species never takes over or shifts an existing code."""
    before = assign_species_codes(['American Goldfinch'])
    after = assign_species_codes(['American Golden-Plover', 'American Goldfinch'], before)
    assert after['American Goldfinch'] == before['American Goldfinch'] == 'amegol'
    assert after['American Golden-Plover'] != 'amegol'
    print("✓ New species do not shift existing codes")


if __name__ == "__main__":
    print("Running species code consistency tests...\n")

    test_pipelines_agree_in_any_order()
    test_new_species_keeps_existing_codes()
    test_live_county_codes_match()
    test_all_files_match_registry()

    print("\n✓ All species code consistency tests passed!")

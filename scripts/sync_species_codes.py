#!/usr/bin/env python3
"""
Rewrite species codes in generated data files to match each region's registry.

regions/<region>/species_codes.json maps common name -> code and is what the
pipelines read. This script applies it to files that already exist, matching by
common name, so codes can be repaired without the eBird Basic Dataset. A region
with no registry gets one seeded from its species data, which keeps the public
species.html?code=... URLs unchanged.

Usage:
    python3 scripts/sync_species_codes.py              # all live counties
    python3 scripts/sync_species_codes.py kent wayne   # specific counties
    python3 scripts/sync_species_codes.py --check      # report, change nothing
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from utils.species_codes import assign_species_codes, load_code_registry, save_code_registry


def project_root():
    return Path(__file__).resolve().parent.parent


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def recode(data, codes):
    """Return data with every species code replaced by the one registered for its name."""
    if isinstance(data, list):
        return [recode(item, codes) for item in data]
    if not isinstance(data, dict):
        return data

    result = {key: recode(value, codes) for key, value in data.items()}
    name = result.get("common_name", result.get("name"))
    if "code" in result and name in codes:
        result["code"] = codes[name]
        if "file" in result:  # species_index.json entries point at species/<code>.json
            result["file"] = f"species/{codes[name]}.json"

    # top_hotspots_by_species.json is keyed by code
    species = result.get("species")
    if isinstance(species, dict) and "common_name" not in species:
        result["species"] = {
            codes.get(entry["common_name"], code): entry for code, entry in species.items()
        }
        if len(result["species"]) != len(species):
            raise ValueError("Two species ended up with the same code")
    return result


def region_codes(root, slug):
    """Return (registry on disk, registry covering every species in the region's data)."""
    region = root / "regions" / slug
    known = load_code_registry(region)
    species_data = load_json(region / f"{slug}_species_data.json")
    codes = known or {s["name"]: s["code"] for s in species_data}

    names = {s["name"] for s in species_data}
    index = region / "hotspot_guide_output" / "index" / "species_index.json"
    if index.exists():
        names |= {s["common_name"] for s in load_json(index)["species"]}
    return known, assign_species_codes(names, codes)


def coded_files(root, slug):
    """List the generated files of a region that may contain species codes."""
    region = root / "regions" / slug
    output = region / "hotspot_guide_output"
    return [
        region / f"{slug}_species_data.json",
        *sorted((root / slug / "data").glob("*species*.json")),
        *sorted((output / "index").glob("*species*.json")),
        *sorted((output / "hotspots").glob("*.json")),
        *sorted((output / "species").glob("*.json")),
    ]


def plan_changes(root, slug, codes):
    """Return {old path: (new path, new data)} for files that need rewriting."""
    changes = {}
    for path in coded_files(root, slug):
        data = load_json(path)
        new_data = recode(data, codes)
        new_path = path
        if path.parent.name == "species":  # one file per species, named by code
            new_path = path.with_name(f"{new_data['species']['code']}.json")
        if new_data != data or new_path != path:
            changes[path] = (new_path, new_data)
    return changes


def main():
    parser = argparse.ArgumentParser(description="Apply each region's species code registry to its data files")
    parser.add_argument("regions", nargs="*", help="Region slugs (default: all live counties)")
    parser.add_argument("--check", action="store_true",
                        help="Report files with wrong codes without changing anything")
    args = parser.parse_args()

    root = project_root()
    slugs = args.regions or [
        c["slug"] for c in load_json(root / "counties.json")["counties"] if c["status"] == "live"
    ]

    total = 0
    for slug in slugs:
        known, codes = region_codes(root, slug)
        changes = plan_changes(root, slug, codes)
        count = len(changes) + (codes != known)
        total += count

        if not args.check:
            if codes != known:
                save_code_registry(root / "regions" / slug, codes)
            for new_path, data in changes.values():
                new_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            # Codes can swap between species, so only remove names nobody took over
            for path in set(changes) - {new_path for new_path, _ in changes.values()}:
                path.unlink()

        status = "would update" if args.check else "updated"
        print(f"  {slug}: {f'{status} {count} file(s)' if count else 'in sync'}")

    if args.check and total:
        print(f"\n{total} file(s) out of sync. Run without --check to fix.")
        sys.exit(1)
    print("\n✓ Done")


if __name__ == "__main__":
    main()

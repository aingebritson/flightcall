#!/usr/bin/env python3
"""
Build <county>/data/app.json, the one data file the county app loads.

The pipelines write several large files per county. This step reduces them to
what the pages show, and adds two things the pages need:

- Field guide order, taken from the order of species in the eBird barchart.
- "Better here than elsewhere" lists for hotspots, limited to birds recorded in
  the county in most years, so a one-time visitor that drew a crowd is left out.

Birds are matched between files by common name, never by species code.

Usage:
    python3 scripts/build_app_data.py              # all live counties
    python3 scripts/build_app_data.py kent wayne   # specific counties
    python3 scripts/build_app_data.py --check      # report stale files, change nothing

app.json uses short keys to keep the download small:
    species:  n name, c code, k kind, y years recorded (of the last 10, null if
              unknown), t timing, f weekly frequency (1 = 0.01% of checklists),
              h where to look [[locId, permille of checklists, lift], ...]
              (listed in field guide order)
    hotspots: i locId, n name, s species count, l complete checklists,
              la/ln position, a better here [[code, lift], ...],
              m seen most often [[code, percent], ...], and optional info
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from utils.region_config import load_region_config

# "Better here than elsewhere": most of the last 10 years, well above the
# county rate, and enough records at the hotspot to mean something
MIN_YEARS_RECORDED = 6
MIN_LIFT = 2
MIN_DETECTIONS = 6

# "Where to look": ask for solid records first, and accept fewer only where
# that leaves almost nothing to show (small counties, scarce birds)
HOTSPOT_DETECTION_TIERS = (25, 10, 5)
ENOUGH_HOTSPOTS = 3

LIST_LENGTH = 10
INFO_KEYS = ("howToBird", "hours", "fee", "tips", "links")


def project_root():
    return Path(__file__).resolve().parent.parent


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def field_guide_order(barchart_path):
    """Map common name -> position in the barchart, which is in taxonomic order."""
    order = {}
    for line in barchart_path.read_text(encoding="utf-8").splitlines():
        name = re.sub(r"\s*\(<em.*", "", line.split("\t")[0]).strip()
        if name:
            order.setdefault(name, len(order))
    return order


def species_kind(species):
    """When a bird is here: year, summer, winter, passage, or rare."""
    if species["category"] == "single-season":
        timing = species["timing"]
        if "spring_peak" in timing or "fall_peak" in timing:
            return "passage"  # passes through once
        return "winter" if "winter_arrival" in timing else "summer"
    return {"resident": "year", "two-passage-migrant": "passage", "vagrant": "rare"}[species["category"]]


def years_recorded(name, presence, kind):
    """
    Years with a record in the last 10, or None if that is not known.

    A few regular birds are missing from the counts because the eBird Basic
    Dataset names them differently (Rock Pigeon). Only a rare bird's absence
    from the counts is taken to mean no records.
    """
    if name in presence:
        return presence[name]["years"]
    return 0 if presence and kind == "rare" else None


def where_to_look(top_hotspots):
    """Pick the best hotspots for a bird, relaxing the record minimum if needed."""
    for minimum in HOTSPOT_DETECTION_TIERS:
        found = [h for h in top_hotspots if h["detection_count"] >= minimum]
        if len(found) >= ENOUGH_HOTSPOTS:
            break
    return [[h["locality_id"], round(h["occurrence_rate"] * 1000), round(h.get("lift") or 0, 1)]
            for h in found[:LIST_LENGTH]]


def better_here(hotspot_species, birds):
    """Birds reported here far more than across the county, regulars only."""
    def qualifies(entry):
        bird = birds.get(entry["common_name"])
        return (bird is not None
                and (entry["lift"] or 0) > MIN_LIFT
                and entry["detection_count"] >= MIN_DETECTIONS
                and (bird["y"] is None or bird["y"] >= MIN_YEARS_RECORDED))

    found = sorted(filter(qualifies, hotspot_species), key=lambda e: -e["lift"])
    return [[birds[e["common_name"]]["c"], round(e["lift"], 1)] for e in found[:LIST_LENGTH]]


def build(root, slug):
    """Return the app data for one county."""
    data_dir = root / slug / "data"
    region = root / "regions" / slug
    pattern = load_region_config(slug, root).get_path("input_pattern", "ebird_*.txt")
    order = field_guide_order(sorted(region.glob(pattern))[0])
    presence_file = region / "intermediate" / f"{slug}_annual_presence.json"
    presence = load_json(presence_file) if presence_file.exists() else {}
    top = {entry["common_name"]: entry["top_hotspots"]
           for entry in load_json(data_dir / "top_hotspots_by_species.json")["species"].values()}

    # Rankings can include places that eBird no longer lists as public hotspots
    # (some are private land), so only send people to ones it still lists
    places = load_json(data_dir / f"{slug}_hotspots_enriched.json")
    listed = {p["locId"] for p in places}
    top = {name: [h for h in spots if h["locality_id"] in listed] for name, spots in top.items()}

    birds = {}
    source = load_json(data_dir / "species_data.json")
    for s in sorted(source, key=lambda s: (order.get(s["name"], len(order)), s["name"])):
        kind = species_kind(s)
        birds[s["name"]] = {
            "n": s["name"], "c": s["code"], "k": kind,
            "y": years_recorded(s["name"], presence, kind),
            "t": s["timing"],
            "f": [round(v * 10000) for v in s["weekly_frequency"]],
            "h": where_to_look(top.get(s["name"], [])),
        }

    at_hotspot = {}
    for path in sorted((region / "hotspot_guide_output" / "hotspots").glob("*.json")):
        entry = load_json(path)
        at_hotspot[entry["hotspot"]["locality_id"]] = entry["species"]
    common = load_json(data_dir / "common_species_by_hotspot.json")["hotspots"]
    index = {h["locality_id"]: h for h in load_json(data_dir / "hotspot_index.json")["hotspots"]}

    hotspots = []
    for p in places:
        i = p["locId"]
        spot = {
            "i": i, "n": p["name"].replace(" -- ", ", ").replace("--", ", "),
            "s": p["numSpecies"], "l": index.get(i, {}).get("total_checklists", 0),
            "la": p["lat"], "ln": p["lng"],
            "a": better_here(at_hotspot.get(i, []), birds),
            "m": [[birds[c["common_name"]]["c"], round(c["occurrence_rate"] * 100)]
                  for c in common.get(i, {}).get("common_species", [])
                  if c["common_name"] in birds][:LIST_LENGTH],
        }
        info = {k: p[k] for k in INFO_KEYS if p.get(k)}
        if (p.get("parking") or {}).get("notes"):
            info["parking"] = p["parking"]["notes"]
        if info:
            spot["info"] = info
        hotspots.append(spot)

    return {"species": list(birds.values()), "hotspots": hotspots}


def main():
    parser = argparse.ArgumentParser(description="Build the data file the county app loads")
    parser.add_argument("regions", nargs="*", help="County slugs (default: all live counties)")
    parser.add_argument("--check", action="store_true",
                        help="Report out-of-date files without changing anything")
    args = parser.parse_args()

    root = project_root()
    slugs = args.regions or [
        c["slug"] for c in load_json(root / "counties.json")["counties"] if c["status"] == "live"
    ]

    stale = 0
    for slug in slugs:
        path = root / slug / "data" / "app.json"
        text = json.dumps(build(root, slug), separators=(",", ":"), ensure_ascii=False) + "\n"
        current = path.exists() and path.read_text(encoding="utf-8") == text
        stale += not current
        if not current and not args.check:
            path.write_text(text, encoding="utf-8")
        status = "up to date" if current else "out of date" if args.check else "written"
        print(f"  {slug}: {status} ({len(text.encode()) // 1024} KB)")

    if args.check and stale:
        print(f"\n{stale} file(s) out of date. Run without --check to fix.")
        sys.exit(1)
    print("\n✓ Done")


if __name__ == "__main__":
    main()

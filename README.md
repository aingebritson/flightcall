# Flightcall

*Know what to find, and where to look.*

A bird phenology web application that displays migration timing, detection probabilities, and birding hotspots for species in your region. Built with eBird data. The root landing page serves as a county directory; each county's app lives in its own subdirectory.

**Live Example:** Washtenaw County, Michigan (327 species, 315 hotspots)

## Features

- **This Week View**: See which species are arriving, at peak, or departing this week
- **Browse All Species**: Search and filter by migration category
- **Species Detail Pages**: View annual frequency charts, migration timing, and top hotspots
- **Hotspot Directory**: Browse birding locations with species counts and detailed guides
- **Hotspot Detail Pages**: See which birds are better there than elsewhere, plus parking, hours, and tips where written
- **One Shared Year**: Every bird is drawn on the same 48-week axis; drag the marker to browse any week
- **Dark and Light Themes**: Dark by default, with a remembered switch
- **Responsive Design**: Works on desktop and mobile

## Quick Start

### View the Web Application

Serve with a local server from the repo root (serves both landing page and county app):
```bash
python3 -m http.server 8000
# Landing page:  http://localhost:8000
# County app:    http://localhost:8000/washtenaw/
```

### Process Data for Your Region

1. Download eBird barchart data for your region from [eBird](https://ebird.org/barchart)
2. Create a region directory and place the `.txt` file in it:
```bash
mkdir -p regions/[region_name]
mv ebird_*.txt regions/[region_name]/
```

3. Run the pipeline:
```bash
python3 scripts/run_pipeline.py [region_name]
```

4. Build the file the web app loads (needs the hotspot pipelines too; `run_all.py` does all of this in one shot):
```bash
python3 scripts/build_app_data.py [region_name]
```

## Project Structure

```
.
├── index.html                   # Landing page — county directory (Flightcall home)
├── counties.json                # County manifest: slug, name, eBird code, status
│                                #   (drives landing page cards/map and the deploy workflow)
├── washtenaw/                   # Canonical county app (synced to all other county dirs)
│   ├── index.html              # This Week view (main page)
│   ├── browse.html             # Species list
│   ├── species.html            # Species detail
│   ├── hotspots.html           # Hotspot directory
│   ├── hotspot-detail.html     # Individual hotspot details
│   ├── css/
│   │   └── styles.css          # All styles (index.html and about.html use it too)
│   ├── js/
│   │   ├── app.js              # Draws every county page from data/app.json
│   │   └── theme.js            # Dark/light theme (index.html and about.html use it too)
│   └── data/
│       ├── app.json                         # The only data file the app loads (built from the rest)
│       ├── species_data.json                # Species pipeline output
│       ├── washtenaw_hotspots.json          # Base hotspot data from eBird
│       ├── washtenaw_hotspots_enriched.json # Hotspots with manual content
│       ├── hotspot_index.json               # Hotspot metadata index
│       ├── common_species_by_hotspot.json   # Top 15 species per hotspot
│       ├── notable_species_by_hotspot.json  # High-lift species per hotspot, one-time visitors included
│       └── top_hotspots_by_species.json     # Best hotspots for each species
├── scripts/                     # Data processing pipeline
│   ├── new_county.py           # Scaffold a new county (config + manifest + app dir)
│   ├── sync_counties.py        # Propagate the shared app to all county dirs
│   ├── sync_species_codes.py   # Apply each region's species code registry to existing data
│   ├── run_tests.py            # Run all test suites (includes live data checks)
│   ├── run_all.py              # Run all pipelines for a region in one shot
│   ├── run_pipeline.py         # Run species data pipeline
│   ├── parse_ebird_data.py     # Step 1: Parse eBird barchart file
│   ├── calculate_annual_presence.py    # Step 2: Annual presence from EBD (optional)
│   ├── classify_migration_patterns.py  # Step 3: Classify species
│   ├── calculate_arrival_departure.py  # Step 4: Calculate timing
│   ├── merge_to_json.py        # Step 5: Merge to JSON
│   ├── fetch_hotspots.py       # Fetch eBird hotspot data via API
│   ├── build_enriched_hotspots.py      # Merge content with hotspot data
│   ├── new_hotspot_content.py  # Scaffold new hotspot content files
│   ├── run_hotspot_guide.py    # Build hotspot guides
│   ├── build_app_data.py       # Reduce all outputs to <county>/data/app.json
│   └── utils/                  # Shared utilities
│       ├── region_config.py    # Region configuration management
│       ├── valley_detection.py # Valley detection algorithm
│       ├── timing_helpers.py   # Timing calculation helpers
│       ├── constants.py        # Migration classification constants
│       ├── validation.py       # Data validation utilities
│       ├── species_codes.py    # Species code generation
│       └── tests/              # Unit tests
├── regions/                     # Region-specific data
│   └── [region_name]/          # e.g., washtenaw/
│       ├── ebird_*.txt         # Input: eBird barchart file
│       ├── species_codes.json  # Species name -> code registry (shared by all pipelines)
│       ├── [region]_species_data.json  # Output: Final species JSON
│       ├── intermediate/       # Processing intermediate files
│       └── hotspots/
│           ├── [region]_hotspots.json  # Base eBird hotspot data
│           ├── content/        # Manual hotspot content (Markdown)
│           │   ├── _template.md
│           │   └── L123456.md  # Per-hotspot content files
│           └── raw/            # Timestamped API responses
├── .github/
│   └── workflows/
│       └── deploy-gh-pages.yml # GitHub Actions auto-deployment
├── .env.example                # Template for eBird API key
├── requirements.txt            # Python dependencies
└── README.md
```

## Web Application

### Pages

**This Week** ([washtenaw/index.html](washtenaw/index.html))
- Birds arriving, at peak, or leaving in the marked week, then everything else on at least 2% of checklists
- When a section is empty, it names the next bird due
- Move the week by dragging the marker, clicking the year, or using the arrows (`?week=1` to `48` in the URL)

**Species** ([washtenaw/browse.html](washtenaw/browse.html))
- Field guide order by default; also by arrival date or name
- Search, and filter by when the bird is here
- Birds recorded in fewer than 6 of the last 10 years are dimmed and marked "rare"

**Species Detail** ([washtenaw/species.html](washtenaw/species.html))
- Dates in a sentence, the year as a chart, and the best hotspots
- Links use `?code=`; `?name=` also works, and is used when switching counties because codes can differ

**Hotspots** ([washtenaw/hotspots.html](washtenaw/hotspots.html))
- Search, and sort by checklists, species count, or name

**Hotspot Detail** ([washtenaw/hotspot-detail.html](washtenaw/hotspot-detail.html))
- "Better here than elsewhere": at least 6 records and more than twice the county rate, limited to birds recorded in the county in at least 6 of the last 10 years, so one-time visitors are left out
- Birds seen most often, directions, and any written notes, tips, hours, and parking

### Design System

Defined as CSS variables at the top of [washtenaw/css/styles.css](washtenaw/css/styles.css).

- **Color**: muted slate and yellow. Yellow only means "here" or "now": the marked week, the current page, the county being pointed at. No pure white in either theme.
- **Type**: Source Sans 3 for everything; National Park only for the Flightcall name.
- **Layout**: no cards or badges. Lists share one year axis, so timing can be compared by eye.

### Adding a New County

Everything is driven by the root `counties.json` manifest — the landing page cards, the Michigan map, and the deploy workflow all read it. County app files are identical across counties (pages derive the county slug from the URL and the display name from the manifest), so there is nothing to hand-edit.

All 83 Michigan counties are already scaffolded, so for those start at step 2.

**1. Scaffold (before data arrives):**
```bash
python3 scripts/new_county.py genesee US-MI-049
```
This writes `regions/genesee/config.json`, adds a "coming soon" entry to `counties.json`, and creates `genesee/` from the shared app. Commit and push — the coming-soon page and map shading deploy automatically.

**2. When the eBird data arrives:**
```bash
# Barchart .txt        -> regions/genesee/
# EBD download folder  -> regions/genesee/   (release-named ebd_* folder is auto-renamed)
python3 scripts/run_all.py genesee
```

**3. Go live:** flip `"status": "soon"` to `"live"` in `counties.json`, commit, and push all pipeline outputs.

### Updating the Shared County App

`washtenaw/` is the canonical copy of the app. Edit HTML/JS/CSS there, then propagate:
```bash
python3 scripts/sync_counties.py           # copy to all county dirs (data/ untouched)
python3 scripts/sync_counties.py --check   # report drift without changing anything
```

`index.html` and `about.html` load their styles and theme script from `washtenaw/`, so they follow the same edits.

## Data Processing Pipeline

The pipeline processes raw eBird barchart data into structured JSON for the web application.

### Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up eBird API key (for hotspot fetching)
cp .env.example .env
# Edit .env and add: EBIRD_API_KEY=your_key_here
```

Get a free eBird API key at: https://ebird.org/api/keygen

### Species Data Pipeline

```bash
# Run complete pipeline for a region
python3 scripts/run_pipeline.py [region_name]

# Or run steps individually:
python3 scripts/parse_ebird_data.py [region_name]            # Step 1: Parse eBird barchart
python3 scripts/calculate_annual_presence.py [region_name]   # Step 2: Annual presence from EBD (optional)
python3 scripts/classify_migration_patterns.py [region_name] # Step 3: Classify species
python3 scripts/calculate_arrival_departure.py [region_name] # Step 4: Calculate timing
python3 scripts/merge_to_json.py [region_name]               # Step 5: Generate final JSON
```

### Hotspot Data Pipeline

```bash
# Fetch hotspot data from eBird API
python3 scripts/fetch_hotspots.py [region_name]

# Create content file for a new hotspot
python3 scripts/new_hotspot_content.py L320822

# Build enriched hotspot JSON (merges content with base data)
python3 scripts/build_enriched_hotspots.py [region_name]
```

Or run every pipeline (species, hotspots, hotspot guide) in one shot:

```bash
python3 scripts/run_all.py [region_name]
```

### App Data

The pages load one file, `<county>/data/app.json`. `run_all.py` rebuilds it as its last step. After running a single pipeline, or changing content files, rebuild it yourself:

```bash
python3 scripts/build_app_data.py              # all live counties (no EBD needed)
python3 scripts/build_app_data.py --check      # report out-of-date files
```

`scripts/run_tests.py` fails if a live county's `app.json` is out of date. The rules for rarity, hotspot rankings, and list lengths are constants at the top of the script.

### Pipeline Steps

**1. parse_ebird_data.py**
- Parses eBird barchart `.txt` file
- Filters out unidentified species (sp.) and hybrids
- Outputs JSON and CSV formats

**2. calculate_annual_presence.py** *(optional — skips gracefully if EBD not present)*
- Reads the eBird Basic Dataset (EBD) for the region
- Counts distinct years in which each species was recorded (last 10 complete years)
- Outputs `[region]_annual_presence.json` — used by the classify step

**3. classify_migration_patterns.py**
- Uses valley detection to classify species
- Categories: Resident, Single-season, Two-passage Migrant, Vagrant
- Valley = 4+ consecutive weeks below 15% of peak frequency
- Species recorded in ≤ 3 of the last 10 years are reclassified as vagrant (requires step 2)
- Species reported in fewer than 10 weeks of the year, or whose valleys fit no pattern, are vagrant, unless they are regular: recorded in ≥ 6 of the last 10 years and peaking at ≥ 2% of checklists
  - a regular species can pass through in a few weeks (its year count must be known, so this needs step 2)
  - for a regular species whose valleys fit no pattern, small bumps between valleys are ignored until a season fits (flagged `best_fit_season`)
- Regular species that don't migrate (`NON_MIGRATORY_SPECIES` in `constants.py`) are always Resident; ones recorded in fewer than 6 years are never given migration dates (Vagrant instead)
- `settle_season()` finishes seasonal birds with four rules, none of them about particular species (thresholds in `constants.py`):
  - a visit of fewer than 5 checklists is stray records and is ignored
  - a single gap of 7 weeks or less is a dip: Resident
  - every other visit keeps its dates, whatever the bird is called
  - the label (`pattern`) only picks the wording: here in June is `summer`, here in January is `winter`; otherwise two visits is `two-passage` and one is `spring`, `fall`, `summer` or `winter` by its best week
  - June is measured against the bird's best week, so a big migration can hide a bird that stays all summer: one visit that runs through June and July, with reports in every week of June, is also `summer`

**4. calculate_arrival_departure.py**
- Calculates arrival, peak, and departure timing
- Converts week numbers to date ranges
- Threshold: 10% of peak frequency or 0.1% absolute
- Gaps are measured against the year's peak, which can clip a smaller visit, so each visit is widened by up to one week at either end if that week has at least half of the visit's own peak (`widen_visit()`)
- A bird with two visits gets `spring_*` and `fall_*` dates, even if its label is `summer` or `winter`

**5. merge_to_json.py**
- Merges all data into final JSON
- Assigns unique 6-character species codes from the region's registry (see below)
- Structures timing by category

### Species Codes

The app joins species data and hotspot data by species code, so each bird must have the same code in every file. `regions/[region]/species_codes.json` maps common name to code. Both the species pipeline and the hotspot guide pipeline read it and add new species to it; existing entries never change, so `species.html?code=...` links stay valid. Commit it with the other pipeline outputs.

```bash
python3 scripts/sync_species_codes.py --check   # report files with codes that differ from the registry
python3 scripts/sync_species_codes.py           # rewrite them by common name (no EBD needed)
python3 scripts/run_tests.py                    # includes a code check across all live counties
```

### Output Files

**Final outputs:**
- `regions/[region]/[region]_species_data.json` - Species data for web app
- `regions/[region]/hotspots/[region]_hotspots.json` - Hotspot data

**Intermediate files** (in `regions/[region]/intermediate/`):
- `[region]_ebird_data.json` - Parsed frequency data
- `[region]_annual_presence.json` - Years recorded per species (last 10 complete years)
- `[region]_migration_pattern_classifications.csv` - Species classifications
- `[region]_migration_timing.csv` - Arrival/departure timing

## Hotspot Content Authoring

Hotspot content files are Markdown with YAML frontmatter. See `regions/washtenaw/hotspots/content/_template.md` for the full template.

```markdown
---
parking: "Free lot off Geddes Ave"
hours: "Dawn to dusk"
fee: "Free"
features:
  - Restrooms at Nature Center
  - Paved and unpaved trails
habitats:
  - Mature oak-hickory forest
  - River edge
tips:
  - Check the river overlook for waterfowl
  - Warblers peak in mid-May
links:
  - label: "Official Website"
    url: "https://example.org"
lastUpdated: "2025-01-15"
---

Additional notes about the hotspot can go here as free-form Markdown.
```

## Requirements

- **Web Application**: Modern web browser (Chrome, Firefox, Safari, Edge)
- **Data Processing**: Python 3.6+
- **Python packages**: `python-dotenv`, `requests`, `python-frontmatter`

## Deployment

### GitHub Pages (Automated)

The repository is configured for automatic deployment:

1. Push changes to `main` branch
2. GitHub Actions deploys to `gh-pages` branch:
   - `index.html`, `about.html`, `CNAME`, `counties.json` → site root (`/`)
   - every county listed in `counties.json` → `/<county>/` subdirectory
3. Site updates at `https://flight-call.org` (the commit step no-ops when nothing changed)

New counties deploy automatically once they appear in `counties.json` — the workflow never needs editing.

**Setup** (one-time):
1. Repository Settings → Pages
2. Source: Deploy from branch `gh-pages`, folder `/ (root)`

### Other Hosting

**Netlify / Vercel / Cloudflare Pages:**
- Publish directory: repo root
- No build command needed
- Both `index.html` and `washtenaw/` will be served correctly

**Traditional hosting:**
- Upload `index.html`, `about.html`, and the county directories to web root
- Ensure `counties.json` and each `<county>/data/app.json` are included

## License

Free to use and modify for your birding projects.

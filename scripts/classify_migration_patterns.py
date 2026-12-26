#!/usr/bin/env python3
"""
Classify bird species by valley detection (absence periods):
- Resident: 0 valleys (always present)
- Vagrant: < 10 weeks total presence
- Single-season summer: 1 valley in winter
- Single-season winter: 1 valley in summer (overwintering)
- Two-passage migrant: 2 valleys (summer + winter)
- Irregular: 3+ valleys or valleys that don't fit patterns

Then, for a bird recorded in most recent years (see classify_with_history):
- one that does not migrate is a resident
- one whose valleys fit no pattern gets its best-fitting season

Last, settle_season corrects seasons the valleys alone get wrong: short dips,
birds that stay for a season, stray records, and birds that pass through once.
"""

import csv
import json
from pathlib import Path
import sys

# Add parent directory to path to import utils
sys.path.insert(0, str(Path(__file__).parent))
from utils.valley_detection import (
    detect_valleys,
    classify_valley_season,
    valley_is_winter,
    serialize_valleys,
)
from utils.timing_helpers import week_range
from utils.validation import (
    ValidationError,
    validate_frequency_array,
    validate_species_name,
    validate_category,
    validate_pattern_type,
    validate_file_exists,
    validate_region_name,
    validate_valley_tuple,
    validate_week_index
)
from utils.constants import (
    # Valley-season windows (single source of truth)
    VALLEY_WINTER_WEEKS, VALLEY_SUMMER_WEEKS,
    # Thresholds
    MIN_WEEKS_PRESENCE,
    MIN_PEAK_FREQUENCY,
    RESIDENT_MIN_MAX_RATIO_THRESHOLD,
    RESIDENT_SEASONAL_VARIATION_THRESHOLD,
    OVERWINTERING_MIN_WEEKS,
    ARRIVAL_THRESHOLD_ABSOLUTE,
    MAX_VAGRANT_ANNUAL_YEARS,
    MIN_REGULAR_ANNUAL_YEARS,
    MIN_BEST_FIT_PEAK_FREQUENCY,
    SPECIES_WITHOUT_ANNUAL_COUNT,
    NON_MIGRATORY_SPECIES,
    MAX_YEAR_ROUND_GAP_WEEKS,
    MIN_PASSAGE_CHECKLISTS,
    JUNE_WEEKS,
    JANUARY_WEEKS,
    MIN_WEEKS_TO_STAY,
    MAX_QUIET_SPELL_WEEKS,
    MAX_BLIP_SHARE,
    MAX_MIDWINTER_LULL_WEEKS,
    FAR_NORTHERN_BREEDERS,
    SOUTHBOUND_SPLIT_WEEKS,
    VALLEY_THRESHOLD_PEAK_RATIO,
    VALLEY_THRESHOLD_ABSOLUTE,
    WEEKS_PER_YEAR,
    # Categories
    CATEGORY_RESIDENT,
    CATEGORY_SINGLE_SEASON,
    CATEGORY_TWO_PASSAGE,
    CATEGORY_VAGRANT,
    CATEGORY_IRREGULAR,
    # Pattern types
    PATTERN_YEAR_ROUND,
    PATTERN_IRREGULAR,
    PATTERN_TWO_PASSAGE,
    PATTERN_SUMMER,
    PATTERN_WINTER,
    PATTERN_SPRING,
    PATTERN_FALL,
    # Valley types
    VALLEY_TYPE_WINTER,
    VALLEY_TYPE_SUMMER,
    # Flags
    FLAG_LOW_PEAK_FREQUENCY,
    FLAG_SEASONAL_VARIATION,
    FLAG_MIN_MAX_NEAR_BOUNDARY,
    FLAG_CLASSIC_BIMODAL,
    FLAG_OVERWINTERING,
    FLAG_THREE_VALLEYS_IRREGULAR,
    FLAG_CLOSE_VALLEYS,
    FLAG_WINTER_BREEDING,
    FLAG_LOW_ANNUAL_PRESENCE,
    FLAG_BEST_FIT_SEASON,
    FLAG_NON_MIGRATORY,
    FLAG_SHORT_GAP,
    FLAG_PRESENT_ALL_SEASON,
    FLAG_STRAY_RECORDS
)


def classify_valley_timing(valley_start, valley_end):
    """
    Classify when a valley primarily occurs.

    Returns: 'winter', 'summer', or 'mixed'

    Thin wrapper over the shared valley-season classifier so that this stage and
    the timing stage always agree on what "winter" and "summer" mean.
    """
    return classify_valley_season(valley_start, valley_end)


def detect_overwintering(frequencies):
    """
    Detect if a species is overwintering (present in winter but absent in summer).

    Criteria:
    - Frequency > ARRIVAL_THRESHOLD_ABSOLUTE in both week 0 AND week 47
    - Has at least OVERWINTERING_MIN_WEEKS consecutive weeks < ARRIVAL_THRESHOLD_ABSOLUTE in middle of year

    Returns: True if overwintering, False otherwise
    """
    threshold = ARRIVAL_THRESHOLD_ABSOLUTE

    # Check if present at both ends of the year
    if frequencies[0] <= threshold or frequencies[47] <= threshold:
        return False

    # Find longest consecutive stretch below threshold
    max_consecutive_low = 0
    current_consecutive = 0

    for freq in frequencies:
        if freq < threshold:
            current_consecutive += 1
            max_consecutive_low = max(max_consecutive_low, current_consecutive)
        else:
            current_consecutive = 0

    return max_consecutive_low >= OVERWINTERING_MIN_WEEKS


def calculate_metrics(species_data):
    """Calculate all classification metrics for a species"""

    frequencies = species_data['frequencies']
    species_name = species_data['species']

    # Validate input data
    validate_species_name(species_name)
    validate_frequency_array(frequencies, species_name)

    # Basic frequency metrics
    peak_frequency = max(frequencies)
    min_frequency = min(frequencies)

    # Min/max ratio
    min_max_ratio = min_frequency / peak_frequency if peak_frequency > 0 else 0

    # Weeks with presence (frequency > 0)
    weeks_with_presence = sum(1 for f in frequencies if f > 0)

    # Detect valleys
    valleys = detect_valleys(frequencies)
    num_valleys = len(valleys)

    # Classify valley timing if applicable
    valley_types = []
    for valley in valleys:
        validate_valley_tuple(valley, species_name)
        valley_start, valley_end = valley
        valley_type = classify_valley_timing(valley_start, valley_end)
        valley_types.append(valley_type)

    # Check for overwintering
    is_overwintering = detect_overwintering(frequencies)

    return {
        'species': species_name,
        'frequencies': frequencies,
        'peak_frequency': peak_frequency,
        'min_frequency': min_frequency,
        'min_max_ratio': min_max_ratio,
        'weeks_with_presence': weeks_with_presence,
        'num_valleys': num_valleys,
        'valleys': valleys,
        'valley_types': valley_types,
        'is_overwintering': is_overwintering
    }


def classify_species(metrics):
    """
    Classify species based on valley detection.

    Classification order:
    1. Resident: 0 valleys
    2. Vagrant: < 10 weeks presence
    3. Two-passage: 2 valleys (one summer, one winter)
    4. Single-season summer: 1 valley in winter
    5. Single-season winter: 1 valley in summer (overwintering)
    6. Irregular: 3+ valleys or valleys that don't fit patterns

    Returns: (category, pattern_type, flags)
    """

    category = None
    pattern_type = None
    flags = []

    # 1. Resident: 0 valleys (never has 4+ consecutive weeks below 15% of peak)
    if metrics['num_valleys'] == 0:
        category = CATEGORY_RESIDENT
        pattern_type = PATTERN_YEAR_ROUND

        # Flag if there's seasonal variation
        if metrics['min_max_ratio'] < 0.5:
            flags.append(FLAG_SEASONAL_VARIATION)

    # 2. Vagrant: Fewer than MIN_WEEKS_PRESENCE weeks with any presence OR peak frequency below MIN_PEAK_FREQUENCY
    elif metrics['weeks_with_presence'] < MIN_WEEKS_PRESENCE or metrics['peak_frequency'] < MIN_PEAK_FREQUENCY:
        category = CATEGORY_VAGRANT
        pattern_type = PATTERN_IRREGULAR
        if metrics['peak_frequency'] < MIN_PEAK_FREQUENCY:
            flags.append(FLAG_LOW_PEAK_FREQUENCY)

    # 3. Two-passage migrant: 2 valleys (one summer, one winter)
    elif metrics['num_valleys'] == 2:
        valley_types = metrics['valley_types']
        valleys = metrics['valleys']

        # Check if we have one summer and one winter valley
        if 'summer' in valley_types and 'winter' in valley_types:
            category = 'two-passage-migrant'
            pattern_type = 'two-passage'
            flags.append('classic_bimodal')
        # Also accept if valleys are well-separated (>= 12 weeks apart) even if one is "mixed"
        elif len(valleys) == 2:
            valley1_start, valley1_end = valleys[0]
            valley2_start, valley2_end = valleys[1]

            # Calculate separation between valleys
            if valley2_start > valley1_end:
                separation = valley2_start - valley1_end
            else:
                # Valleys wrap around year
                separation = (48 - valley1_end) + valley2_start

            # If valleys are well separated (>= 12 weeks), treat as two-passage
            if separation >= 12:
                # Determine which is winter and which is summer based on midpoint
                valley1_mid = (valley1_start + valley1_end) // 2
                valley2_mid = (valley2_start + valley2_end) // 2

                # If one valley midpoint is in roughly winter and the other in summer
                winter_weeks = VALLEY_WINTER_WEEKS
                summer_weeks = VALLEY_SUMMER_WEEKS

                valley1_is_winter = valley1_mid in winter_weeks
                valley2_is_winter = valley2_mid in winter_weeks
                valley1_is_summer = valley1_mid in summer_weeks
                valley2_is_summer = valley2_mid in summer_weeks

                if (valley1_is_winter and valley2_is_summer) or (valley1_is_summer and valley2_is_winter):
                    category = 'two-passage-migrant'
                    pattern_type = 'two-passage'
                    flags.append('separated_valleys')
                else:
                    category = 'vagrant'
                    pattern_type = 'irregular'
                    flags.append('two_valleys_same_season')
            else:
                # Valleys too close together
                # Special case: if both valleys are in summer, this is likely an overwintering species
                # with a brief dip in mid-summer - treat as single-season winter
                if valley_types == ['summer', 'summer']:
                    # Merge the two summer valleys into one conceptual valley
                    # and treat as winter resident
                    category = 'single-season'
                    pattern_type = 'winter'
                    flags.append('overwintering|two_summer_valleys_merged')
                else:
                    category = 'vagrant'
                    pattern_type = 'irregular'
                    flags.append('two_valleys_close')

    # 4. Single-season: 1 valley
    elif metrics['num_valleys'] == 1:
        valley_type = metrics['valley_types'][0]
        valley_start, valley_end = metrics['valleys'][0]

        # Valley in winter = summer migrant
        if valley_type == 'winter':
            category = 'single-season'
            pattern_type = 'summer'
        # Valley in summer = winter resident/migrant (overwintering)
        elif valley_type == 'summer':
            category = 'single-season'
            pattern_type = 'winter'
            flags.append('overwintering')
        # Valley is "mixed" - check which season it leans towards based on midpoint
        else:
            valley_mid = (valley_start + valley_end) // 2

            winter_weeks = VALLEY_WINTER_WEEKS
            summer_weeks = VALLEY_SUMMER_WEEKS

            if valley_mid in winter_weeks:
                # Valley leans winter, so it's a summer migrant
                category = 'single-season'
                pattern_type = 'summer'
                flags.append('mixed_valley_winter_lean')
            elif valley_mid in summer_weeks:
                # Valley leans summer, so it's a winter resident
                category = 'single-season'
                pattern_type = 'winter'
                flags.append('overwintering|mixed_valley_summer_lean')
            else:
                # Valley truly in the middle (spring/fall)
                category = 'vagrant'
                pattern_type = 'irregular'
                flags.append('one_valley_mixed_season')

    # 5. Special case: 3 valleys in pattern winter-summer-winter = two-passage migrant
    # This happens when species are only present during brief migration windows
    elif metrics['num_valleys'] == 3:
        valley_types = metrics['valley_types']

        # Check for winter-summer-winter pattern (or summer-winter-summer)
        if (valley_types == ['winter', 'summer', 'winter'] or
            valley_types == ['summer', 'winter', 'summer']):
            category = 'two-passage-migrant'
            pattern_type = 'two-passage'
            flags.append('three_valley_migrant')
        else:
            category = 'vagrant'
            pattern_type = 'irregular'
            flags.append('three_valleys_irregular')

    # 6. Vagrant/Irregular: 4+ valleys or other edge cases
    else:
        category = 'vagrant'
        pattern_type = 'irregular'

        if metrics['num_valleys'] >= 4:
            flags.append('many_valleys')

    # Additional edge case flags

    # Flag species with few weeks of presence (just above vagrant threshold)
    if 10 <= metrics['weeks_with_presence'] < 15:
        flags.append('low_presence')

    # Flag residents near the threshold
    if category == 'resident' and metrics['min_max_ratio'] < 0.20:
        flags.append('min_max_near_boundary')

    return category, pattern_type, flags


# Flags meaning "the gaps fit no known pattern", as opposed to "barely recorded"
UNMATCHED_SHAPE_FLAGS = {
    'two_valleys_same_season', 'two_valleys_close', 'three_valleys_irregular',
    'many_valleys', 'one_valley_mixed_season',
}


def _presence_between(frequencies, valley, next_valley):
    """Total frequency in the weeks between one valley and the next (wraps the year)."""
    total = 0
    week = (valley[1] + 1) % WEEKS_PER_YEAR
    while week != next_valley[0]:
        total += frequencies[week]
        week = (week + 1) % WEEKS_PER_YEAR
    return total


def fit_best_season(metrics):
    """
    Classify a regular species whose valleys fit no pattern.

    Joins neighbouring valleys, ignoring the small bump between them, until the
    rest fit a pattern. Same-season neighbours are joined first, then whichever
    pair has the least presence between them. A single valley in neither season
    is a short dip in a bird that is otherwise always here: year-round.

    Returns: (category, pattern_type, flags, valleys)
    """
    frequencies = metrics['frequencies']
    valleys = sorted(metrics['valleys'])
    while True:
        types = [classify_valley_season(*v) for v in valleys]
        category, pattern_type, flags = classify_species(
            {**metrics, 'valleys': valleys, 'valley_types': types, 'num_valleys': len(valleys)})
        if not UNMATCHED_SHAPE_FLAGS & set(flags):
            return category, pattern_type, flags + [FLAG_BEST_FIT_SEASON], valleys
        if len(valleys) == 1:
            return CATEGORY_RESIDENT, PATTERN_YEAR_ROUND, [FLAG_BEST_FIT_SEASON], valleys

        count = len(valleys)
        first = min(range(count), key=lambda i: (
            types[i] != types[(i + 1) % count],
            _presence_between(frequencies, valleys[i], valleys[(i + 1) % count])))
        second = (first + 1) % count
        joined = (valleys[first][0], valleys[second][1])
        valleys = sorted([v for i, v in enumerate(valleys) if i not in (first, second)] + [joined])


def _presence_windows(valleys):
    """Weeks between each valley and the next, for valleys sorted by start week."""
    count = len(valleys)
    return [week_range((valleys[i][1] + 1) % WEEKS_PER_YEAR, valleys[(i + 1) % count][0])
            for i in range(count)]


def _join_across(valleys, index):
    """Join valley `index` to the next one, dropping the presence between them."""
    following = (index + 1) % len(valleys)
    rest = [v for i, v in enumerate(valleys) if i not in (index, following)]
    return sorted(rest + [(valleys[index][0], valleys[following][1])])


def _valley_length(valley):
    return (valley[1] - valley[0]) % WEEKS_PER_YEAR + 1


def _well_reported_in_june(frequencies, present):
    """Present through June at more than a trace, as a scarce winter bird is not."""
    return sum(week in present and frequencies[week] >= VALLEY_THRESHOLD_ABSOLUTE
               for week in JUNE_WEEKS) >= MIN_WEEKS_TO_STAY


def _one_window_pattern(metrics, valley, present):
    """Pattern for a bird with a single absence: year-round, a season, or one passage."""
    window = week_range((valley[1] + 1) % WEEKS_PER_YEAR, valley[0])
    if WEEKS_PER_YEAR - len(window) <= MAX_YEAR_ROUND_GAP_WEEKS:
        return PATTERN_YEAR_ROUND

    peak = max(window, key=lambda week: metrics['frequencies'][week])
    if metrics['species'] in FAR_NORTHERN_BREEDERS and 8 <= peak < 44:
        return PATTERN_SPRING if peak < 24 else PATTERN_FALL

    peaks_midwinter = peak >= 44 or peak < 4
    # At its peak in midwinter and still well reported in June: here all year
    if peaks_midwinter and _well_reported_in_june(metrics['frequencies'], present):
        return PATTERN_YEAR_ROUND
    midwinter = [week for week in window if (week >= 44 or week < 8) and week in present]
    june_july = [week for week in window if 20 <= week < 28]
    if not peaks_midwinter and (len(june_july) >= 4
                                or (set(window) & set(JUNE_WEEKS) and peak < 40)):
        return PATTERN_SUMMER
    if (len(midwinter) >= 4 or peak >= 44 or peak < 8
            or set(window).issuperset(JANUARY_WEEKS)):
        return PATTERN_WINTER
    return PATTERN_SPRING if peak < 24 else PATTERN_FALL


def _stays_for(month_weeks, present, valleys):
    """
    True if a bird stays through a month: no gap touches it, and it is present
    in at least MIN_WEEKS_TO_STAY of the four weeks (one can be thin by chance).
    """
    in_gap = {week for start, end in valleys
              for week in week_range(start, (end + 1) % WEEKS_PER_YEAR)}
    return (not in_gap & set(month_weeks)
            and len(present & set(month_weeks)) >= MIN_WEEKS_TO_STAY)


def settle_season(metrics, category, pattern_type):
    """
    Correct a season that the valleys alone get wrong.

    A two-passage bird loses the gaps that are not real absences:
    - present through June or January: it stays for that season, so the gaps on
      that side are quiet spells (breeding birds are hard to find in
      late summer)
    - a "passage" that is only a few stray records, or that peaks at a time of
      year when nothing migrates that way

    A bird left with one gap is then year-round if the gap is short, a summer or
    winter bird if it is here in that season, and otherwise passes through once.

    Returns: (category, pattern_type, flags, valleys)
    """
    unchanged = category, pattern_type, [], metrics['valleys']
    if category not in (CATEGORY_SINGLE_SEASON, CATEGORY_TWO_PASSAGE):
        return unchanged

    frequencies = metrics['frequencies']
    # Relative to its own peak only: the 0.5% minimum used to find gaps would call a
    # scarce bird absent in weeks when it is simply scarce
    threshold = max(frequencies) * VALLEY_THRESHOLD_PEAK_RATIO
    present = {week for week, value in enumerate(frequencies) if value >= threshold}
    valleys = sorted(metrics['valleys'])

    if category == CATEGORY_SINGLE_SEASON:
        if len(valleys) > 1:  # two summer valleys, already read as one gap
            valleys = [(valleys[0][0], valleys[-1][1])]
        pattern = _one_window_pattern(metrics, valleys[0], present)
        if pattern == PATTERN_YEAR_ROUND:
            return CATEGORY_RESIDENT, pattern, [FLAG_SHORT_GAP], valleys
        if pattern in (PATTERN_SPRING, PATTERN_FALL):
            return category, pattern, [], valleys
        return unchanged

    flags = []

    def keep_side(winter, flag):
        """Keep only the valleys on one side of the year, if there are any."""
        nonlocal valleys
        kept = [v for v in valleys if valley_is_winter(*v) == winter]
        if kept and len(kept) < len(valleys):
            valleys = kept
            flags.append(flag)

    far_northern = metrics['species'] in FAR_NORTHERN_BREEDERS
    stays_june = not far_northern and _stays_for(JUNE_WEEKS, present, valleys)
    stays_january = _stays_for(JANUARY_WEEKS, present, valleys)
    if stays_june and stays_january and _well_reported_in_june(frequencies, present):
        return CATEGORY_RESIDENT, PATTERN_YEAR_ROUND, [FLAG_PRESENT_ALL_SEASON], valleys

    # A blip after a very long absence is not the end of the bird's summer
    if stays_june and len(valleys) == 2:
        windows = _presence_windows(valleys)
        totals = [sum(frequencies[week] for week in window) for window in windows]
        least = totals.index(min(totals))
        quiet = next((v for v in valleys if not valley_is_winter(*v)), None)
        if (quiet and _valley_length(quiet) > MAX_QUIET_SPELL_WEEKS
                and min(totals) < MAX_BLIP_SHARE * sum(totals)):
            valleys = _join_across(valleys, least)
            flags.append(FLAG_STRAY_RECORDS)
    if stays_june:
        keep_side(True, FLAG_PRESENT_ALL_SEASON)
    if stays_january:
        keep_side(False, FLAG_PRESENT_ALL_SEASON)

    # Join valleys across stray records, then any left on the same side of the year
    checklists = metrics.get('sample_sizes')
    while len(valleys) > 1:
        windows = _presence_windows(valleys)
        amounts = [round(sum(frequencies[week] * (checklists[week] if checklists else 1)
                             for week in window), 3) for window in windows]
        least = min(range(len(valleys)), key=lambda i: amounts[i])
        if checklists and amounts[least] < MIN_PASSAGE_CHECKLISTS:
            valleys = _join_across(valleys, least)
            flags.append(FLAG_STRAY_RECORDS)
            continue
        same_side = [i for i in range(len(valleys))
                     if valley_is_winter(*valleys[i])
                     == valley_is_winter(*valleys[(i + 1) % len(valleys)])]
        if not same_side:
            break
        valleys = _join_across(valleys, min(same_side, key=lambda i: amounts[i]))

    # One winter and one summer gap left: each passage must peak in its season
    if len(valleys) == 2:
        winter_gap_length = next(_valley_length(v) for v in valleys if valley_is_winter(*v))
        for valley, window in zip(valleys, _presence_windows(valleys)):
            peak = max(window, key=lambda week: frequencies[week])
            spring = valley_is_winter(*valley)
            # February is midwinter for a fall bird, but an early start to spring
            if peak >= 44 or peak < (4 if spring else 8):
                if winter_gap_length <= MAX_MIDWINTER_LULL_WEEKS:
                    keep_side(False, FLAG_PRESENT_ALL_SEASON)
            elif (peak >= 24) if spring else (peak < 24 and not far_northern):
                keep_side(True, FLAG_PRESENT_ALL_SEASON)

    # A far-northern shorebird heads south from early July. If it is too common then
    # to leave a gap, its two passages still split at its quietest early-summer week.
    if len(valleys) == 2 and far_northern:
        winter_gap, summer_gap = sorted(valleys, key=lambda v: not valley_is_winter(*v))
        if summer_gap[0] > max(SOUTHBOUND_SPLIT_WEEKS):
            quietest = min(SOUTHBOUND_SPLIT_WEEKS, key=lambda week: frequencies[week])
            valleys = sorted([winter_gap, (quietest, quietest)])

    if len(valleys) > 1:
        return category, pattern_type, flags, valleys
    pattern = _one_window_pattern(metrics, valleys[0], present)
    category = CATEGORY_RESIDENT if pattern == PATTERN_YEAR_ROUND else CATEGORY_SINGLE_SEASON
    return category, pattern, flags, valleys


def classify_with_history(metrics, years_present):
    """
    Classify a species from its weekly pattern and how many of the last 10
    complete years it was recorded in (None when that is unknown).

    When a bird's valleys are joined to fit a season, metrics is updated so the
    saved valleys match and the timing stage uses them too.

    Returns: (category, pattern_type, flags)
    """
    category, pattern_type, flags = classify_species(metrics)
    regular = years_present is None or years_present >= MIN_REGULAR_ANNUAL_YEARS
    unmatched = bool(UNMATCHED_SHAPE_FLAGS & set(flags))

    if regular and metrics['species'] in NON_MIGRATORY_SPECIES:
        # Its gaps come from thin data, not absence. One that is barely
        # recorded at all (too few weeks, too low a peak) stays a vagrant.
        if unmatched or category not in (CATEGORY_RESIDENT, CATEGORY_VAGRANT):
            return CATEGORY_RESIDENT, PATTERN_YEAR_ROUND, flags + [FLAG_NON_MIGRATORY]
    elif regular and unmatched and metrics['peak_frequency'] >= MIN_BEST_FIT_PEAK_FREQUENCY:
        category, pattern_type, flags, valleys = fit_best_season(metrics)
        metrics['valleys'] = valleys
        metrics['num_valleys'] = len(valleys)
        metrics['valley_types'] = [classify_valley_season(*v) for v in valleys]

    # Recorded in too few recent years: vagrant whatever the barchart shows.
    # Residents are excluded: a genuine year-round species may have thin recent
    # records in a small county without being a vagrant.
    if (years_present is not None and years_present <= MAX_VAGRANT_ANNUAL_YEARS
            and category != CATEGORY_RESIDENT):
        category, pattern_type = CATEGORY_VAGRANT, PATTERN_IRREGULAR
        flags.append(FLAG_LOW_ANNUAL_PRESENCE)

    category, pattern_type, settled, valleys = settle_season(metrics, category, pattern_type)
    if valleys != metrics['valleys']:
        metrics['valleys'] = valleys
        metrics['num_valleys'] = len(valleys)
        metrics['valley_types'] = [classify_valley_season(*v) for v in valleys]
    return category, pattern_type, flags + settled


def main():
    import sys

    if len(sys.argv) < 2:
        print("Usage: python3 classify_migration_patterns.py <region_name>")
        sys.exit(1)

    region_name = sys.argv[1]

    # Validate region name
    try:
        validate_region_name(region_name)
    except ValidationError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Determine project root (go up from scripts/ if needed)
    if Path.cwd().name == 'scripts':
        project_root = Path.cwd().parent
    else:
        project_root = Path.cwd()

    region_path = project_root / "regions" / region_name
    intermediate_path = region_path / "intermediate"

    # Load the JSON data
    json_file = intermediate_path / f"{region_name}_ebird_data.json"

    # Validate input file exists
    try:
        validate_file_exists(json_file, "eBird data JSON file")
    except ValidationError as e:
        print(f"Error: {e}")
        sys.exit(1)

    print(f"Loading data from: {json_file}")
    with open(json_file, 'r') as f:
        data = json.load(f)

    sample_sizes = data['sample_sizes']
    species_data = data['species_data']

    # Load annual presence data from EBD pre-processing step (optional)
    annual_presence = {}
    annual_presence_file = intermediate_path / f"{region_name}_annual_presence.json"
    if annual_presence_file.exists():
        with open(annual_presence_file, 'r') as f:
            annual_presence = json.load(f)
        print(f"Loaded annual presence data ({len(annual_presence)} species, threshold: ≤{MAX_VAGRANT_ANNUAL_YEARS} years → vagrant)")
    else:
        print("No annual presence file found — using barchart-only classification")

    print(f"Processing {len(species_data)} species...")

    # Load old classifications if they exist
    old_classifications = {}
    old_file = intermediate_path / f"{region_name}_migration_pattern_classifications.csv"
    if old_file.exists():
        with open(old_file, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                old_classifications[row['species']] = row['category']

    # Calculate metrics and classify each species
    results = []
    changes = []

    for species in species_data:
        metrics = calculate_metrics(species)
        metrics['sample_sizes'] = sample_sizes
        years_present = None  # unknown
        if annual_presence and metrics['species'] not in SPECIES_WITHOUT_ANNUAL_COUNT:
            years_present = annual_presence.get(metrics['species'], {}).get('years', 0)
        category, pattern_type, flags = classify_with_history(metrics, years_present)

        # Track changes
        old_category = old_classifications.get(metrics['species'])
        if old_category and old_category != category:
            changes.append({
                'species': metrics['species'],
                'old': old_category,
                'new': category,
                'pattern_type': pattern_type,
                'flags': '|'.join(flags) if flags else ''
            })

        results.append({
            'species': metrics['species'],
            'category': category,
            'pattern_type': pattern_type,
            'peak_frequency': round(metrics['peak_frequency'], 6),
            'min_frequency': round(metrics['min_frequency'], 6),
            'min_max_ratio': round(metrics['min_max_ratio'], 4),
            'weeks_with_presence': metrics['weeks_with_presence'],
            'num_valleys': metrics['num_valleys'],
            # Serialized so the timing stage reuses these exact valleys instead
            # of re-detecting them (keeps the two stages from ever disagreeing).
            'valleys': serialize_valleys(metrics['valleys']),
            'valley_types': '|'.join(metrics['valley_types']) if metrics['valley_types'] else '',
            'is_overwintering': 'Yes' if metrics['is_overwintering'] else 'No',
            'edge_case_flags': '|'.join(flags) if flags else ''
        })

    # Save to CSV
    output_file = intermediate_path / f"{region_name}_migration_pattern_classifications.csv"

    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        fieldnames = [
            'species', 'category', 'pattern_type', 'peak_frequency', 'min_frequency',
            'min_max_ratio', 'weeks_with_presence', 'num_valleys', 'valleys', 'valley_types',
            'is_overwintering', 'edge_case_flags'
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)

        writer.writeheader()
        writer.writerows(results)

    print(f"\n✓ Classification complete!")
    print(f"Results saved to: {output_file}")

    # Print summary statistics
    category_counts = {}
    pattern_counts = {}
    edge_case_count = 0

    for result in results:
        cat = result['category']
        pat = result['pattern_type']
        category_counts[cat] = category_counts.get(cat, 0) + 1
        pattern_counts[pat] = pattern_counts.get(pat, 0) + 1
        if result['edge_case_flags']:
            edge_case_count += 1

    print("\n=== Summary ===")
    print("By category:")
    for category in ['resident', 'vagrant', 'two-passage-migrant', 'single-season', 'irregular']:
        count = category_counts.get(category, 0)
        print(f"  {category}: {count}")

    print("\nBy pattern type:")
    for pattern in ['year-round', 'irregular', 'two-passage', 'summer', 'winter', 'spring', 'fall']:
        count = pattern_counts.get(pattern, 0)
        print(f"  {pattern}: {count}")

    print(f"\nEdge cases flagged: {edge_case_count}")

    # Show changes from previous classification
    if changes:
        print(f"\n=== Species that changed categories ({len(changes)}) ===")
        for change in changes[:20]:  # Show first 20
            print(f"{change['species']}: {change['old']} → {change['new']} ({change['pattern_type']})")
            if change['flags']:
                print(f"  Flags: {change['flags']}")
        if len(changes) > 20:
            print(f"  ... and {len(changes) - 20} more")

    # Show examples from each category
    print("\n=== Examples from each category ===")

    for category in ['resident', 'vagrant', 'two-passage-migrant', 'single-season', 'irregular']:
        examples = [r for r in results if r['category'] == category][:3]
        if not examples:
            continue

        print(f"\n{category}:")
        for ex in examples:
            flags = f" [{ex['edge_case_flags']}]" if ex['edge_case_flags'] else ""
            print(f"  - {ex['species']} ({ex['pattern_type']}){flags}")
            print(f"    min/max: {ex['min_max_ratio']}, weeks_present: {ex['weeks_with_presence']}, " +
                  f"valleys: {ex['num_valleys']} ({ex['valley_types']}), overwinter: {ex['is_overwintering']}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Constants for BirdFinder data processing pipeline.

This module centralizes all magic numbers and threshold values used throughout
the pipeline, making them easier to understand, maintain, and adjust.
"""

# ==============================================================================
# WEEK STRUCTURE
# ==============================================================================

# eBird uses a 48-week calendar system (4 weeks per month)
WEEKS_PER_YEAR = 48
WEEKS_PER_MONTH = 4
MONTHS_PER_YEAR = 12

# Week index range (zero-indexed)
WEEK_INDEX_MIN = 0
WEEK_INDEX_MAX = 47

# Month names for display
MONTH_NAMES = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
]

# Abbreviated month names for week labels
MONTH_ABBREV = [
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'
]

# ==============================================================================
# SEASONAL WEEK RANGES
# ==============================================================================

# Winter weeks: December through February (weeks 44-47, 0-7)
# Note: This wraps around the year boundary
WINTER_WEEKS_START = 44  # Early December
WINTER_WEEKS_END = 7     # Late February

# Summer weeks: May through August (weeks 16-35)
SUMMER_WEEKS_START = 16  # Early May
SUMMER_WEEKS_END = 35    # Late August

# Spring migration window: March through May (weeks 8-19)
SPRING_WEEKS_START = 8
SPRING_WEEKS_END = 19

# Fall migration window: August through November (weeks 28-43)
FALL_WEEKS_START = 28
FALL_WEEKS_END = 43

# Helper function to check if a week is in winter
def is_winter_week(week):
    """Check if a week falls in winter (wraps around year boundary)."""
    return week >= WINTER_WEEKS_START or week <= WINTER_WEEKS_END

# Helper function to check if a week is in summer
def is_summer_week(week):
    """Check if a week falls in summer."""
    return SUMMER_WEEKS_START <= week <= SUMMER_WEEKS_END


# ==============================================================================
# VALLEY-SEASON CLASSIFICATION WINDOWS (single source of truth)
# ==============================================================================

# A detected absence-valley is labeled winter/summer by which of these windows
# it overlaps most. These windows are intentionally WIDER than the meteorological
# season ranges above so that valleys straddling the migration shoulders still
# resolve to the adjacent season.
#
# IMPORTANT: Both the classification stage (classify_migration_patterns.py) and
# the timing stage (calculate_arrival_departure.py / timing_helpers.py) label
# valley seasons through the shared helpers in valley_detection.py, which read
# these windows. Do NOT redefine winter/summer week ranges anywhere else — a
# second definition is exactly what caused spring/fall labels to disagree
# between the two stages.
VALLEY_WINTER_WEEKS = frozenset(range(40, 48)) | frozenset(range(0, 12))  # Oct–mid-Mar
VALLEY_SUMMER_WEEKS = frozenset(range(16, 36))                            # May–Aug

# A valley is labeled for a season when at least this fraction of its weeks fall
# inside that season's window; otherwise it is 'mixed'.
VALLEY_SEASON_MIN_OVERLAP = 0.4


# ==============================================================================
# VALLEY DETECTION THRESHOLDS
# ==============================================================================

# A valley is a period of low or zero detection frequency, indicating absence

# Minimum length for a valley (consecutive weeks)
VALLEY_MIN_LENGTH_WEEKS = 4

# Valley threshold as ratio of peak frequency
# Weeks below 15% of peak are considered "low"
VALLEY_THRESHOLD_PEAK_RATIO = 0.15

# Absolute valley threshold
# Weeks below 0.5% are always considered "low" regardless of peak
VALLEY_THRESHOLD_ABSOLUTE = 0.005  # 0.5%


# ==============================================================================
# ARRIVAL/DEPARTURE DETECTION THRESHOLDS
# ==============================================================================

# Threshold for detecting arrival/departure as ratio of peak frequency
ARRIVAL_THRESHOLD_PEAK_RATIO = 0.10  # 10% of peak

# Absolute threshold for arrival/departure
ARRIVAL_THRESHOLD_ABSOLUTE = 0.001  # 0.1%

# Minimum peak frequency to be considered "present"
# Species with peak < 0.5% are considered vagrants
MIN_PEAK_FREQUENCY = 0.005  # 0.5%


# ==============================================================================
# SPECIES CLASSIFICATION THRESHOLDS
# ==============================================================================

# Minimum weeks of presence to avoid "vagrant" classification
MIN_WEEKS_PRESENCE = 10

# Minimum frequency ratio (min/max) for resident classification
# If min frequency is > 20% of max, species is likely year-round
RESIDENT_MIN_MAX_RATIO_THRESHOLD = 0.20

# Seasonal variation threshold for residents
# If max/min ratio > 5x, species has strong seasonal variation even if resident
RESIDENT_SEASONAL_VARIATION_THRESHOLD = 5.0

# Overwintering detection threshold
# Need 8+ consecutive weeks in winter above 5% of peak
OVERWINTERING_MIN_WEEKS = 8
OVERWINTERING_FREQUENCY_THRESHOLD = 0.05  # 5% of peak

# Annual presence threshold for vagrant classification
# Species recorded in <= this many of the last 10 complete years are classified as vagrant
# regardless of barchart pattern (requires EBD data via calculate_annual_presence.py)
MAX_VAGRANT_ANNUAL_YEARS = 3

# A species recorded in at least this many of the last 10 complete years is a
# regular bird. If its absence gaps fit no pattern, it gets the best-fitting
# season instead of 'vagrant'.
MIN_REGULAR_ANNUAL_YEARS = 6

# ...as long as it peaks on at least this share of checklists. Below that the
# weekly numbers are too thin to date an arrival or departure.
MIN_BEST_FIT_PEAK_FREQUENCY = 0.02  # 2%

# Common names the EBD step cannot count, so a missing entry means "unknown",
# not "zero years". The EBD files Rock Pigeon under category "domestic", and
# calculate_annual_presence.py counts only "species".
SPECIES_WITHOUT_ANNUAL_COUNT = frozenset({'Rock Pigeon'})

# A gap this short or shorter is a dip in reports, not an absence: year-round.
MAX_YEAR_ROUND_GAP_WEEKS = 7

# A presence between two gaps needs at least this many checklists (all years
# together) to count as a migration passage; fewer are stray records.
MIN_PASSAGE_CHECKLISTS = 5

# A bird present through June is here for the summer, and one present through
# January is here for the winter, whatever its other gaps. "Through" means at
# least this many of the month's four weeks, with no gap touching the month.
JUNE_WEEKS = range(20, 24)
JANUARY_WEEKS = range(0, 4)
MIN_WEEKS_TO_STAY = 3

# A bird that stays for the summer can go quiet afterwards. If it is quiet for
# longer than this and what follows is under this share of its reports, the
# summer ended before the quiet spell.
MAX_QUIET_SPELL_WEEKS = 16
MAX_BLIP_SHARE = 0.10

# A "passage" that peaks in midwinter means the bird winters here if the winter
# gap beside it is no longer than this. After a longer gap it is a late passage.
MAX_MIDWINTER_LULL_WEEKS = 8

# Shorebirds that nest in the Arctic or far north, never in Michigan. In June
# they are late migrants, so June records do not make them summer birds.
FAR_NORTHERN_BREEDERS = frozenset({
    'Black-bellied Plover', 'American Golden-Plover', 'Semipalmated Plover',
    'Hudsonian Whimbrel', 'Hudsonian Godwit', 'Marbled Godwit', 'Ruddy Turnstone',
    'Red Knot', 'Ruff', 'Stilt Sandpiper', 'Sanderling', 'Dunlin',
    "Baird's Sandpiper", 'Least Sandpiper', 'White-rumped Sandpiper',
    'Buff-breasted Sandpiper', 'Pectoral Sandpiper', 'Semipalmated Sandpiper',
    'Western Sandpiper', 'Short-billed Dowitcher', 'Long-billed Dowitcher',
    'Solitary Sandpiper', 'Lesser Yellowlegs', 'Greater Yellowlegs',
    'Red-necked Phalarope', 'Red Phalarope',
})
SOUTHBOUND_SPLIT_WEEKS = range(20, 26)  # June to mid-July

# Birds that do not migrate in Michigan. Dips in their records come from thin
# data, so a regular one is always year-round.
NON_MIGRATORY_SPECIES = frozenset({
    'Rock Pigeon', 'Eurasian Collared-Dove', 'European Starling',
    'House Sparrow', 'Red-bellied Woodpecker', 'Downy Woodpecker',
    'Hairy Woodpecker', 'Pileated Woodpecker', 'Black-backed Woodpecker',
    'Black-capped Chickadee', 'Tufted Titmouse', 'White-breasted Nuthatch',
    'Carolina Wren', 'Northern Cardinal', 'Canada Jay', 'Ruffed Grouse',
    'Spruce Grouse', 'Sharp-tailed Grouse', 'Wild Turkey', 'Ring-necked Pheasant',
    'Northern Bobwhite', 'Great Horned Owl', 'Barred Owl', 'Eastern Screech-Owl',
})


# ==============================================================================
# DATA VALIDATION CONSTANTS
# ==============================================================================

# Frequency values must be in range [0.0, 1.0] (represents 0% to 100%)
FREQUENCY_MIN = 0.0
FREQUENCY_MAX = 1.0

# Species codes must be exactly 6 characters (eBird standard)
SPECIES_CODE_LENGTH = 6


# ==============================================================================
# MIGRATION CATEGORIES
# ==============================================================================

# Valid migration category values
CATEGORY_RESIDENT = 'resident'
CATEGORY_SINGLE_SEASON = 'single-season'
CATEGORY_TWO_PASSAGE = 'two-passage-migrant'
CATEGORY_VAGRANT = 'vagrant'
CATEGORY_IRREGULAR = 'irregular'

VALID_CATEGORIES = {
    CATEGORY_RESIDENT,
    CATEGORY_SINGLE_SEASON,
    CATEGORY_TWO_PASSAGE,
    CATEGORY_VAGRANT,
    CATEGORY_IRREGULAR
}


# ==============================================================================
# PATTERN TYPES
# ==============================================================================

# Valid pattern type values
PATTERN_YEAR_ROUND = 'year-round'
PATTERN_IRREGULAR = 'irregular'
PATTERN_TWO_PASSAGE = 'two-passage'
PATTERN_SUMMER = 'summer'
PATTERN_WINTER = 'winter'
PATTERN_SPRING = 'spring'  # one passage, in spring
PATTERN_FALL = 'fall'      # one passage, in fall

VALID_PATTERN_TYPES = {
    PATTERN_YEAR_ROUND,
    PATTERN_IRREGULAR,
    PATTERN_TWO_PASSAGE,
    PATTERN_SUMMER,
    PATTERN_WINTER,
    PATTERN_SPRING,
    PATTERN_FALL
}


# ==============================================================================
# VALLEY TIMING CLASSIFICATIONS
# ==============================================================================

VALLEY_TYPE_WINTER = 'winter'
VALLEY_TYPE_SUMMER = 'summer'
VALLEY_TYPE_SPRING = 'spring'
VALLEY_TYPE_FALL = 'fall'


# ==============================================================================
# DIAGNOSTIC FLAGS
# ==============================================================================

# Flags added to species data for edge cases and special conditions
FLAG_LOW_PEAK_FREQUENCY = 'low_peak_frequency'
FLAG_SEASONAL_VARIATION = 'seasonal_variation'
FLAG_MIN_MAX_NEAR_BOUNDARY = 'min_max_near_boundary'
FLAG_CLASSIC_BIMODAL = 'classic_bimodal'
FLAG_OVERWINTERING = 'overwintering'
FLAG_THREE_VALLEYS_IRREGULAR = 'three_valleys_irregular'
FLAG_CLOSE_VALLEYS = 'close_valleys'
FLAG_WINTER_BREEDING = 'winter_breeding'
FLAG_LOW_ANNUAL_PRESENCE = 'low_annual_presence'
FLAG_BEST_FIT_SEASON = 'best_fit_season'
FLAG_NON_MIGRATORY = 'non_migratory'
FLAG_SHORT_GAP = 'short_gap'
FLAG_PRESENT_ALL_SEASON = 'present_all_season'
FLAG_STRAY_RECORDS = 'stray_records'


# ==============================================================================
# DISPLAY FORMATTING
# ==============================================================================

# Day ranges for each week in a month
WEEK_DAY_RANGES = [
    (1, 7),    # Week 1: 1st-7th
    (8, 14),   # Week 2: 8th-14th
    (15, 21),  # Week 3: 15th-21st
    (22, 31),  # Week 4: 22nd-31st (or 28/29/30 depending on month)
]

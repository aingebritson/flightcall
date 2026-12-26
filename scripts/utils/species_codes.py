"""
Species code generation utilities.

Generates 6-letter eBird-style species codes from common names.
Used by both the phenology pipeline and hotspot guide pipeline.

Several names share a base code ("American Goldfinch" and "American
Golden-Plover" are both "amegol"), and which bird gets which fallback depends
on the codes already taken. The two pipelines see different species lists, so
they must not assign codes independently. Each region therefore has one
registry, regions/<region>/species_codes.json, mapping common name -> code.
Pipelines get their codes from region_species_codes(), never by calling
generate_species_code() directly.
"""

import json
import re
from pathlib import Path
from typing import Dict, Iterable

REGISTRY_FILENAME = "species_codes.json"


def generate_species_code(species_name: str, existing_codes: set = None) -> str:
    """
    Generate a unique 6-letter eBird-style species code.

    Takes first 3 letters of first word + first 3 letters of last word.
    If collision occurs, uses fallback strategies.

    Args:
        species_name: Common name of the species (e.g., "American Woodcock")
        existing_codes: Set of already-used codes to avoid collisions

    Returns:
        6-letter lowercase species code (e.g., "amewoo")
    """
    if existing_codes is None:
        existing_codes = set()

    # Remove parentheses and their contents
    clean_name = re.sub(r'\([^)]*\)', '', species_name).strip()

    # Treat hyphens as word separators, strip apostrophes and other non-alpha chars
    clean_name = clean_name.replace('-', ' ')
    clean_name = re.sub(r"[^a-zA-Z ]", '', clean_name)

    # Split into words
    words = clean_name.split()

    # Generate base code
    if len(words) == 1:
        # Single word: take first 6 letters, pad with repeated letters if needed
        word = words[0].lower()
        if len(word) >= 6:
            base_code = word[:6]
        else:
            # Pad short words by repeating the word until we have 6 characters
            # e.g., "ruff" -> "ruffruff"[:6] -> "ruffru"
            base_code = (word * ((6 // len(word)) + 1))[:6]
    elif len(words) == 2:
        # Two words: 3 letters from each
        base_code = (words[0][:3] + words[1][:3]).lower()
    else:
        # Multiple words: first 3 of first word + first 3 of last word
        base_code = (words[0][:3] + words[-1][:3]).lower()

    # Check for collision
    if base_code not in existing_codes:
        return base_code

    # Collision detected - try alternatives
    # Strategy 1: Use more letters from last word (up to 4)
    if len(words) >= 2 and len(words[-1]) >= 4:
        alt_code = (words[0][:2] + words[-1][:4]).lower()
        if alt_code not in existing_codes:
            return alt_code

    # Strategy 2: For 3+ word names, use middle word
    if len(words) >= 3:
        alt_code = (words[0][:3] + words[1][:3]).lower()
        if alt_code not in existing_codes:
            return alt_code

    # Strategy 3: Use first 4 letters of first word + first 2 of last
    if len(words) >= 2:
        alt_code = (words[0][:4] + words[-1][:2]).lower()
        if alt_code not in existing_codes:
            return alt_code

    # Fallback: append number
    i = 2
    while f"{base_code[:5]}{i}" in existing_codes:
        i += 1
    return f"{base_code[:5]}{i}"


def assign_species_codes(names: Iterable[str], known: Dict[str, str] = None) -> Dict[str, str]:
    """
    Extend a name -> code mapping to cover every given name.

    Names already in `known` keep their code. New names are assigned in sorted
    order and never take a code that is already in use.
    """
    codes = dict(known or {})
    used = set(codes.values())
    for name in sorted(set(names) - set(codes)):
        codes[name] = generate_species_code(name, used)
        used.add(codes[name])
    return codes


def load_code_registry(region_path: Path) -> Dict[str, str]:
    """Load a region's name -> code registry (empty if it has none yet)."""
    path = Path(region_path) / REGISTRY_FILENAME
    if not path.exists():
        return {}
    codes = json.loads(path.read_text(encoding='utf-8'))
    if len(set(codes.values())) != len(codes):
        raise ValueError(f"Duplicate species codes in {path}")
    return codes


def save_code_registry(region_path: Path, codes: Dict[str, str]) -> None:
    """Write a region's name -> code registry, sorted by name."""
    path = Path(region_path) / REGISTRY_FILENAME
    path.write_text(json.dumps(codes, indent=2, sort_keys=True) + "\n", encoding='utf-8')


def region_species_codes(region_path: Path, names: Iterable[str]) -> Dict[str, str]:
    """
    Get the region's name -> code mapping, registering any new names.

    The registry is append-only: once a species has a code in a region it keeps
    it, whichever pipeline runs first and whatever species are added later.
    """
    known = load_code_registry(region_path)
    codes = assign_species_codes(names, known)
    if codes != known:
        save_code_registry(region_path, codes)
    return codes

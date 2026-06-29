#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Field management utilities for Shapefile attribute handling.

Provides:
- Safe DBF field name truncation (10-byte UTF-8 boundary)
- Attribute value sanitization (null bytes, replacement chars)
- Full GeoDataFrame attribute cleaning
- Field schema validation against an expected structure
"""

import logging
from typing import Dict, List, Optional

import pandas as pd
import geopandas as gpd

logger = logging.getLogger(__name__)


# ==============================================================================
# Safe DBF field name truncation
# ==============================================================================

def safe_dbf_name(name: str, max_bytes: int = 10) -> str:
    """
    Truncate a field name to fit within the DBF 10-byte limit.
    Handles multi-byte UTF-8 characters (e.g. CJK = 3 bytes each)
    so the result never contains a half-split character.

    Args:
        name: Original field name.
        max_bytes: Maximum allowed byte length (default 10 for DBF).

    Returns:
        Truncated, safely-decodable field name.

    Examples:
        safe_dbf_name("OBJECTID")          -> "OBJECTID"
        safe_dbf_name("高标准农田类型")     -> truncated to 10 bytes
    """
    encoded = str(name).encode('utf-8', 'ignore')
    if len(encoded) <= max_bytes:
        return name
    # Truncate and discard any partial multi-byte character
    return encoded[:max_bytes].decode('utf-8', 'ignore')


# ==============================================================================
# Safe string value sanitization
# ==============================================================================

def safe_string_value(val) -> str:
    """
    Deep-clean an attribute value, removing null bytes and replacement chars.
    Handles common Shapefile encoding artefacts:
    - \\x00 null bytes (C string terminator residue)
    - \\ufffd replacement character (failed encoding conversions)
    - bytes values (GBK-encoded DWMC fields)

    Args:
        val: Raw attribute value (str, bytes, numeric, or None).

    Returns:
        Cleaned string; empty string for null/None values.
    """
    # Handle bytes (GBK-encoded village names from some boundary files)
    if isinstance(val, bytes):
        try:
            val = val.decode('gbk')
        except (UnicodeDecodeError, AttributeError):
            try:
                val = val.decode('utf-8')
            except (UnicodeDecodeError, AttributeError):
                val = str(val)

    if pd.isna(val) or val is None:
        return ""

    s = str(val).replace('\x00', '').replace('\ufffd', '').strip()
    return s.encode('utf-8', 'ignore').decode('utf-8')


# ==============================================================================
# Full attribute sanitization for a GeoDataFrame
# ==============================================================================

def sanitize_attributes(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Apply safe_string_value to every non-geometry column in-place.

    Args:
        gdf: Input GeoDataFrame.

    Returns:
        The same GeoDataFrame with sanitized attribute values.
    """
    for col in gdf.columns:
        if col != 'geometry':
            gdf[col] = gdf[col].apply(safe_string_value)
    return gdf


# ==============================================================================
# Field schema validation
# ==============================================================================

def validate_field_schema(
    gdf: gpd.GeoDataFrame,
    expected_fields: List[Dict]
) -> Dict:
    """
    Compare a GeoDataFrame's field structure against an expected schema.

    Each item in expected_fields should be a dict with at least:
        {"name": "FIELD_NAME", "type": "str"}   # type is optional

    Args:
        gdf: GeoDataFrame to validate.
        expected_fields: List of expected field descriptors.

    Returns:
        Dictionary with keys:
        - missing_fields  : list of names present in expected but absent in gdf
        - extra_fields    : list of names present in gdf but not in expected
        - type_mismatches : list of {name, expected, actual} dicts
        - is_valid        : bool, True if no missing fields
    """
    actual_cols = {c: str(gdf[c].dtype) for c in gdf.columns if c != 'geometry'}
    expected_names = {f['name'] for f in expected_fields}

    missing = [n for n in expected_names if n not in actual_cols]
    extra = [n for n in actual_cols if n not in expected_names]

    type_mismatches = []
    for f in expected_fields:
        name = f['name']
        expected_type = f.get('type')
        if expected_type and name in actual_cols:
            if expected_type not in actual_cols[name]:
                type_mismatches.append({
                    'name': name,
                    'expected': expected_type,
                    'actual': actual_cols[name],
                })

    result = {
        'missing_fields': missing,
        'extra_fields': extra,
        'type_mismatches': type_mismatches,
        'is_valid': len(missing) == 0,
    }

    if missing:
        logger.warning(f"Missing fields: {missing}")
    if extra:
        logger.debug(f"Extra fields: {extra}")
    if type_mismatches:
        logger.warning(f"Type mismatches: {type_mismatches}")

    return result


# ==============================================================================
# Safe column rename for Shapefile write
# ==============================================================================

def safe_rename_columns(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Rename all columns to DBF-safe names, resolving duplicates with numeric suffixes.

    Args:
        gdf: Input GeoDataFrame.

    Returns:
        GeoDataFrame with safe column names.
    """
    final_cols = []
    for c in gdf.columns:
        if c == 'geometry':
            final_cols.append(c)
            continue

        base_c = safe_dbf_name(c, 10)
        final_c = base_c
        counter = 1
        while final_c in final_cols:
            suffix = str(counter)
            max_base = 10 - len(suffix.encode('utf-8'))
            final_c = safe_dbf_name(c, max_base) + suffix
            counter += 1
        final_cols.append(final_c)

    gdf.columns = final_cols
    return gdf

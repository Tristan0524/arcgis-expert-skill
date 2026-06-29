#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Validation functions for data quality checks.

Provides:
- Geometry count comparison with tolerance
- CRS verification and common-issue detection
- Field schema integrity checks
- Village name normalization and standard-list matching
"""

import logging
from typing import Dict, List, Optional, Set

import geopandas as gpd

logger = logging.getLogger(__name__)


# ==============================================================================
# Geometry count check
# ==============================================================================

def check_geometry_count(
    before_count: int,
    after_count: int,
    tolerance: float = 0.1
) -> Dict:
    """
    Compare geometry counts before and after an operation.
    Flags unexpected losses or gains beyond a tolerance threshold.

    Args:
        before_count: Feature count before the operation.
        after_count: Feature count after the operation.
        tolerance: Allowed fractional change (default 0.1 = 10%).

    Returns:
        Dictionary with keys: passed, before_count, after_count,
        change_ratio, message.
    """
    if before_count == 0:
        return {
            'passed': after_count == 0,
            'before_count': before_count,
            'after_count': after_count,
            'change_ratio': 0.0,
            'message': 'Before count is zero' if after_count == 0
                       else f'Unexpected gain: 0 -> {after_count}',
        }

    change_ratio = abs(after_count - before_count) / before_count
    passed = change_ratio <= tolerance

    msg = (f"Count check {'PASSED' if passed else 'FAILED'}: "
           f"{before_count} -> {after_count} "
           f"(change={change_ratio:.2%}, tolerance={tolerance:.0%})")

    if not passed:
        logger.warning(msg)
    else:
        logger.info(msg)

    return {
        'passed': passed,
        'before_count': before_count,
        'after_count': after_count,
        'change_ratio': change_ratio,
        'message': msg,
    }


# ==============================================================================
# CRS check
# ==============================================================================

def check_crs(
    gdf: gpd.GeoDataFrame,
    expected_epsg: Optional[int] = None
) -> Dict:
    """
    Verify the CRS of a GeoDataFrame.
    Detects common issues: missing CRS, geographic vs projected, EPSG mismatch.

    Args:
        gdf: GeoDataFrame to check.
        expected_epsg: Expected EPSG code (e.g. 4527 for CGCS2000).

    Returns:
        Dictionary with keys: has_crs, is_projected, epsg_code,
        matches_expected, issues (list of warning strings).
    """
    issues = []

    crs = gdf.crs
    has_crs = crs is not None
    is_projected = False
    epsg_code = None

    if not has_crs:
        issues.append("No CRS defined")
    else:
        is_projected = crs.is_projected
        epsg_code = crs.to_epsg()

        if not is_projected:
            issues.append("CRS is geographic (lat/lon); consider using a projected CRS")

        if expected_epsg and epsg_code != expected_epsg:
            issues.append(
                f"EPSG mismatch: expected {expected_epsg}, got {epsg_code}"
            )

    result = {
        'has_crs': has_crs,
        'is_projected': is_projected,
        'epsg_code': epsg_code,
        'matches_expected': (epsg_code == expected_epsg) if expected_epsg else None,
        'issues': issues,
    }

    if issues:
        for issue in issues:
            logger.warning(f"CRS check: {issue}")
    else:
        logger.info(f"CRS check passed: EPSG={epsg_code}, projected={is_projected}")

    return result


# ==============================================================================
# Field schema check
# ==============================================================================

def check_field_schema(
    gdf: gpd.GeoDataFrame,
    expected_fields: List[str]
) -> Dict:
    """
    Verify that a GeoDataFrame contains all expected fields.

    Args:
        gdf: GeoDataFrame to check.
        expected_fields: List of required field names.

    Returns:
        Dictionary with keys: passed, missing, extra, actual_fields.
    """
    actual = set(c for c in gdf.columns if c != 'geometry')
    expected_set = set(expected_fields)

    missing = sorted(expected_set - actual)
    extra = sorted(actual - expected_set)

    passed = len(missing) == 0

    result = {
        'passed': passed,
        'missing': missing,
        'extra': extra,
        'actual_fields': sorted(actual),
    }

    if missing:
        logger.warning(f"Field schema check FAILED: missing {missing}")
    else:
        logger.info(f"Field schema check passed ({len(actual)} fields)")

    return result


# ==============================================================================
# Village name check
# ==============================================================================

def _normalize_village_name(name: str) -> Optional[str]:
    """
    Normalize a village name by stripping whitespace and keeping only
    CJK characters, digits, and underscores.
    """
    if not name:
        return None
    # Remove all whitespace
    normalized = ''.join(str(name).split())
    # Keep only CJK, digits, underscore
    normalized = ''.join(
        c for c in normalized
        if '\u4e00' <= c <= '\u9fff' or c.isdigit() or c == '_'
    )
    return normalized or None


def check_village_names(
    gdf: gpd.GeoDataFrame,
    name_field: str,
    standard_list: List[str]
) -> Dict:
    """
    Normalize village names in a GeoDataFrame and match against a standard list.

    Args:
        gdf: GeoDataFrame with a village name column.
        name_field: Column name containing village names.
        standard_list: List of standard/correct village names.

    Returns:
        Dictionary with keys:
        - total_records: total row count
        - matched: count of records matching the standard list
        - unmatched: count of records not matching
        - unmatched_names: set of unmatched normalized names
        - standard_matched: set of standard names found in data
        - standard_missing: set of standard names not found in data
    """
    if name_field not in gdf.columns:
        return {
            'total_records': len(gdf),
            'matched': 0,
            'unmatched': len(gdf),
            'unmatched_names': set(),
            'standard_matched': set(),
            'standard_missing': set(standard_list),
            'error': f"Field '{name_field}' not found",
        }

    # Build normalized standard set
    standard_map = {}
    for sn in standard_list:
        norm = _normalize_village_name(sn)
        if norm:
            standard_map[norm] = sn

    # Match each record
    matched_count = 0
    unmatched_names: Set[str] = set()
    standard_matched: Set[str] = set()

    for val in gdf[name_field]:
        norm = _normalize_village_name(str(val) if val else '')
        if norm and norm in standard_map:
            matched_count += 1
            standard_matched.add(standard_map[norm])
        else:
            if norm:
                unmatched_names.add(norm)

    standard_names_set = set(standard_map.values())
    standard_missing = standard_names_set - standard_matched

    result = {
        'total_records': len(gdf),
        'matched': matched_count,
        'unmatched': len(gdf) - matched_count,
        'unmatched_names': unmatched_names,
        'standard_matched': standard_matched,
        'standard_missing': standard_missing,
    }

    logger.info(f"Village name check: {matched_count}/{len(gdf)} matched, "
                f"{len(standard_missing)} standard names missing from data")

    return result

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Topology validation and error detection tools.

Provides:
- Topology rule validation
- Gap detection between polygons
- Overlap detection
- Sliver polygon detection
- Topology report generation
"""

import logging
from typing import Dict, List, Optional, Union

import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import MultiPolygon, Polygon
from shapely.validation import explain_validity

logger = logging.getLogger(__name__)


# ==============================================================================
# Topology validation
# ==============================================================================

def validate_topology(
    gdf: gpd.GeoDataFrame,
    rules: Optional[List[str]] = None
) -> Dict:
    """
    Validate topology of a GeoDataFrame against a set of rules.

    Supported rules:
        - 'no_gaps': No gaps between adjacent polygons.
        - 'no_overlaps': No overlapping polygons.
        - 'no_slivers': No sliver polygons (very thin/small).
        - 'must_be_valid': All geometries must be topologically valid.
        - 'no_self_intersect': No self-intersecting geometries.

    Args:
        gdf: Input GeoDataFrame with polygon geometries.
        rules: List of rule names. Defaults to ['must_be_valid', 'no_overlaps'].

    Returns:
        Dict with keys: 'valid' (bool), 'errors' (list of dicts),
        'summary' (counts per rule).
    """
    try:
        if rules is None:
            rules = ['must_be_valid', 'no_overlaps']

        errors = []
        summary = {}

        # Rule: must_be_valid
        if 'must_be_valid' in rules:
            invalid = []
            for idx, row in gdf.iterrows():
                geom = row.geometry
                if geom is not None and not geom.is_valid:
                    invalid.append({
                        'rule': 'must_be_valid',
                        'feature_index': idx,
                        'message': explain_validity(geom),
                    })
            summary['must_be_valid'] = len(invalid)
            errors.extend(invalid)

        # Rule: no_self_intersect
        if 'no_self_intersect' in rules:
            self_isects = []
            for idx, row in gdf.iterrows():
                geom = row.geometry
                if geom is not None and geom.geom_type in ('Polygon', 'MultiPolygon'):
                    boundary = geom.boundary
                    if not boundary.is_simple:
                        self_isects.append({
                            'rule': 'no_self_intersect',
                            'feature_index': idx,
                            'message': 'Self-intersecting boundary',
                        })
            summary['no_self_intersect'] = len(self_isects)
            errors.extend(self_isects)

        # Rule: no_overlaps
        if 'no_overlaps' in rules:
            overlap_errors = _detect_overlaps_internal(gdf)
            summary['no_overlaps'] = len(overlap_errors)
            errors.extend(overlap_errors)

        # Rule: no_gaps
        if 'no_gaps' in rules:
            gap_errors = _detect_gaps_internal(gdf)
            summary['no_gaps'] = len(gap_errors)
            errors.extend(gap_errors)

        # Rule: no_slivers
        if 'no_slivers' in rules:
            sliver_errors = _detect_slivers_internal(gdf)
            summary['no_slivers'] = len(sliver_errors)
            errors.extend(sliver_errors)

        is_valid = len(errors) == 0

        result = {
            'valid': is_valid,
            'total_errors': len(errors),
            'errors': errors,
            'summary': summary,
        }

        logger.info(
            f"Topology validation: {len(rules)} rules checked, "
            f"{len(errors)} errors found"
        )
        return result

    except Exception as e:
        logger.error(f"Topology validation failed: {e}")
        raise


# ==============================================================================
# Gap detection
# ==============================================================================

def detect_gaps(
    gdf: gpd.GeoDataFrame,
    boundary: Optional[gpd.GeoDataFrame] = None,
    min_gap_area: float = 0
) -> gpd.GeoDataFrame:
    """
    Detect gaps (holes) between polygon features.

    Args:
        gdf: Input polygon GeoDataFrame.
        boundary: Optional boundary polygon. Gaps are computed within this area.
                  If None, the convex hull of all features is used.
        min_gap_area: Minimum gap area to report (filters tiny gaps).

    Returns:
        GeoDataFrame of gap polygons.
    """
    try:
        gaps = _detect_gaps_internal(gdf, boundary, min_gap_area)

        if not gaps:
            logger.info("No gaps detected")
            return gpd.GeoDataFrame(columns=['geometry', 'gap_area'], crs=gdf.crs)

        records = [
            {'geometry': g['geometry'], 'gap_area': g['area']}
            for g in gaps
        ]
        result = gpd.GeoDataFrame(records, crs=gdf.crs)

        logger.info(f"Detected {len(result)} gaps (min_area={min_gap_area})")
        return result

    except Exception as e:
        logger.error(f"Gap detection failed: {e}")
        raise


def _detect_gaps_internal(
    gdf: gpd.GeoDataFrame,
    boundary: Optional[gpd.GeoDataFrame] = None,
    min_gap_area: float = 0
) -> list:
    """Internal gap detection returning list of dicts."""
    # Merge all polygons
    merged = gdf.geometry.unary_union

    # Determine the extent
    if boundary is not None and len(boundary) > 0:
        extent = boundary.geometry.unary_union
    else:
        extent = merged.convex_hull

    # Gaps = extent minus merged polygons
    gaps_geom = extent.difference(merged)

    results = []
    if gaps_geom.is_empty:
        return results

    # Explode multi-geometry
    geoms = []
    if gaps_geom.geom_type == 'MultiPolygon':
        geoms = list(gaps_geom.geoms)
    elif gaps_geom.geom_type == 'Polygon':
        geoms = [gaps_geom]

    for geom in geoms:
        area = geom.area
        if area > min_gap_area:
            results.append({
                'rule': 'no_gaps',
                'geometry': geom,
                'area': area,
                'message': f'Gap with area={area:.4f}',
            })

    return results


# ==============================================================================
# Overlap detection
# ==============================================================================

def detect_overlaps(
    gdf: gpd.GeoDataFrame,
    min_overlap_area: float = 0
) -> gpd.GeoDataFrame:
    """
    Detect overlapping polygon features.

    Args:
        gdf: Input polygon GeoDataFrame.
        min_overlap_area: Minimum overlap area to report.

    Returns:
        GeoDataFrame of overlap polygons with 'idx1' and 'idx2' columns.
    """
    try:
        overlaps = _detect_overlaps_internal(gdf, min_overlap_area)

        if not overlaps:
            logger.info("No overlaps detected")
            return gpd.GeoDataFrame(
                columns=['geometry', 'overlap_area', 'idx1', 'idx2'], crs=gdf.crs
            )

        records = [
            {
                'geometry': o['geometry'],
                'overlap_area': o['area'],
                'idx1': o['idx1'],
                'idx2': o['idx2'],
            }
            for o in overlaps
        ]
        result = gpd.GeoDataFrame(records, crs=gdf.crs)

        logger.info(f"Detected {len(result)} overlaps (min_area={min_overlap_area})")
        return result

    except Exception as e:
        logger.error(f"Overlap detection failed: {e}")
        raise


def _detect_overlaps_internal(
    gdf: gpd.GeoDataFrame,
    min_overlap_area: float = 0
) -> list:
    """Internal overlap detection returning list of dicts."""
    results = []
    sindex = gdf.sindex

    checked = set()
    for i, row_i in gdf.iterrows():
        geom_i = row_i.geometry
        if geom_i is None or geom_i.is_empty:
            continue

        candidates = list(sindex.query(geom_i, predicate='intersects'))
        for ci in candidates:
            j = gdf.index[ci]
            if j <= i:
                continue
            pair = (i, j)
            if pair in checked:
                continue
            checked.add(pair)

            geom_j = gdf.loc[j, 'geometry']
            if geom_j is None or geom_j.is_empty:
                continue

            try:
                intersection = geom_i.intersection(geom_j)
                if not intersection.is_empty:
                    area = intersection.area
                    if area > min_overlap_area:
                        results.append({
                            'rule': 'no_overlaps',
                            'geometry': intersection,
                            'area': area,
                            'idx1': i,
                            'idx2': j,
                            'message': f'Overlap area={area:.4f}',
                        })
            except Exception:
                continue

    return results


# ==============================================================================
# Sliver detection
# ==============================================================================

def detect_slivers(
    gdf: gpd.GeoDataFrame,
    max_sliver_area: float = 1.0
) -> gpd.GeoDataFrame:
    """
    Detect sliver polygons (very thin or small artefacts).

    A polygon is considered a sliver if its area is below max_sliver_area
    or if its shape is extremely elongated (low compactness).

    Args:
        gdf: Input polygon GeoDataFrame.
        max_sliver_area: Maximum area to classify as sliver.

    Returns:
        GeoDataFrame of detected sliver polygons.
    """
    try:
        slivers = _detect_slivers_internal(gdf, max_sliver_area)

        if not slivers:
            logger.info("No slivers detected")
            return gpd.GeoDataFrame(
                columns=['geometry', 'sliver_area', 'compactness'], crs=gdf.crs
            )

        records = [
            {
                'geometry': s['geometry'],
                'sliver_area': s['area'],
                'compactness': s.get('compactness', 0),
            }
            for s in slivers
        ]
        result = gpd.GeoDataFrame(records, crs=gdf.crs)

        logger.info(f"Detected {len(result)} slivers (max_area={max_sliver_area})")
        return result

    except Exception as e:
        logger.error(f"Sliver detection failed: {e}")
        raise


def _detect_slivers_internal(
    gdf: gpd.GeoDataFrame,
    max_sliver_area: float = 1.0
) -> list:
    """Internal sliver detection returning list of dicts."""
    results = []

    for idx, row in gdf.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue

        area = geom.area
        perimeter = geom.length

        # Compactness: 4 * pi * area / perimeter^2
        if perimeter > 0:
            compactness = (4 * np.pi * area) / (perimeter ** 2)
        else:
            compactness = 0

        if area < max_sliver_area or compactness < 0.01:
            results.append({
                'rule': 'no_slivers',
                'geometry': geom,
                'area': area,
                'compactness': compactness,
                'feature_index': idx,
                'message': f'Sliver: area={area:.4f}, compactness={compactness:.4f}',
            })

    return results


# ==============================================================================
# Topology report generation
# ==============================================================================

def generate_topology_report(
    gdf: gpd.GeoDataFrame,
    output_path: str
) -> str:
    """
    Generate a comprehensive topology validation report.

    Args:
        gdf: Input GeoDataFrame.
        output_path: Output text/log file path.

    Returns:
        Output file path.
    """
    try:
        rules = ['must_be_valid', 'no_self_intersect', 'no_overlaps', 'no_gaps', 'no_slivers']
        validation = validate_topology(gdf, rules=rules)

        lines = [
            "=" * 60,
            "TOPOLOGY VALIDATION REPORT",
            "=" * 60,
            f"Total features: {len(gdf)}",
            f"Overall valid: {validation['valid']}",
            f"Total errors: {validation['total_errors']}",
            "",
            "--- Summary ---",
        ]

        for rule, count in validation['summary'].items():
            status = "PASS" if count == 0 else f"FAIL ({count} errors)"
            lines.append(f"  {rule}: {status}")

        lines.append("")
        lines.append("--- Error Details ---")

        for i, err in enumerate(validation['errors'], 1):
            lines.append(
                f"  [{i}] Rule: {err.get('rule', 'N/A')} | "
                f"Feature: {err.get('feature_index', 'N/A')} | "
                f"{err.get('message', '')}"
            )

        lines.append("")
        lines.append("=" * 60)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

        logger.info(f"Topology report -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Topology report generation failed: {e}")
        raise

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Geometry operations for geospatial data processing.

Provides:
- 7-step geometry purification pipeline
- 3-tier safe overlay with fallback strategies
- Multi-feature boundary merging (unary_union)
- Geometry repair and type filtering
"""

import logging
from typing import List, Optional, Union

import geopandas as gpd
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

logger = logging.getLogger(__name__)


# ==============================================================================
# Geometry purification (7-step pipeline)
# ==============================================================================

def purify_geometry(
    gdf: gpd.GeoDataFrame,
    buffer_dist: float = 0.0001,
    simplify_tolerance: float = 0.001,
    min_area: float = 0.000001,
    target_types: Optional[List[str]] = None,
    logger_inst: Optional[logging.Logger] = None
) -> gpd.GeoDataFrame:
    """
    Run a 7-step geometry purification pipeline:
      1. filter null    - remove null geometries
      2. buffer(tiny)   - fix zero-width / self-intersecting geometries
      3. make_valid()   - repair Shapely-invalid geometries
      4. filter         - remove invalid and empty geometries
      5. simplify()     - reduce vertex count for faster overlays
      6. explode+type   - explode multi-part features and filter by geometry type
      7. area filter    - remove tiny fragments below min_area threshold

    Optionally explodes multi-part features and filters by geometry type.

    Args:
        gdf: Input GeoDataFrame.
        buffer_dist: Small buffer distance in CRS units (default 0.0001).
        simplify_tolerance: Simplify tolerance (default 0.001); set 0 to skip.
        min_area: Minimum area threshold (default 0.000001).
        target_types: Allowed geometry types (default ['Polygon','MultiPolygon']).
        logger_inst: Optional logger.

    Returns:
        Purified GeoDataFrame with reset index.
    """
    log = logger_inst or logger

    if gdf.empty:
        return gdf

    original_count = len(gdf)

    if target_types is None:
        target_types = ['Polygon', 'MultiPolygon']

    # Step 1: Filter null geometries
    gdf = gdf[gdf.geometry.notnull()].copy()

    # Step 2: Tiny buffer to fix zero-width geometries
    if buffer_dist > 0:
        gdf['geometry'] = gdf.geometry.buffer(buffer_dist)

    # Step 3: make_valid to repair invalid geometries
    gdf['geometry'] = gdf.geometry.make_valid()

    # Step 4: Filter invalid and empty geometries
    gdf = gdf[gdf.geometry.is_valid]
    gdf = gdf[~gdf.geometry.is_empty]

    # Step 5: Simplify to reduce vertex count
    if simplify_tolerance > 0:
        gdf['geometry'] = gdf.geometry.simplify(simplify_tolerance)

    # Step 6: Explode multi-part and filter by type
    if target_types:
        gdf = gdf.explode(index_parts=False).reset_index(drop=True)
        gdf = gdf[gdf.geometry.geom_type.isin(target_types)]

    # Step 7: Area filter
    if min_area > 0:
        gdf = gdf[gdf.geometry.area > min_area]

    log.info(f"Geometry purification: {original_count} -> {len(gdf)} "
             f"(removed {original_count - len(gdf)})")

    return gdf.reset_index(drop=True)


# ==============================================================================
# Safe overlay with 3-tier fallback
# ==============================================================================

def safe_overlay(
    gdf1: gpd.GeoDataFrame,
    gdf2: gpd.GeoDataFrame,
    how: str = 'intersection',
    logger_inst: Optional[logging.Logger] = None
) -> gpd.GeoDataFrame:
    """
    Perform a spatial overlay with a 3-tier fallback strategy:
      Tier 1: Standard gpd.overlay
      Tier 2: Buffered overlay (buffer gdf2 by a tiny amount to fix topology)
      Tier 3: Per-geometry conservative fallback (row-by-row intersection)

    Args:
        gdf1: Primary GeoDataFrame (features to clip).
        gdf2: Overlay GeoDataFrame (boundary/clip layer).
        how: Overlay method ('intersection', 'union', 'difference').
        logger_inst: Optional logger.

    Returns:
        Overlay result GeoDataFrame.
    """
    log = logger_inst or logger

    # Ensure CRS match
    if gdf1.crs != gdf2.crs and gdf2.crs is not None:
        gdf2 = gdf2.to_crs(gdf1.crs)

    # Tier 1: standard overlay
    try:
        result = gpd.overlay(gdf1, gdf2, how=how)
        if not result.empty:
            log.info(f"Overlay tier 1 (standard) succeeded: {len(result)} features")
            return result
    except Exception as e:
        log.warning(f"Overlay tier 1 failed: {e}")

    # Tier 2: buffered overlay
    try:
        gdf2_buf = gdf2.copy()
        gdf2_buf['geometry'] = gdf2.geometry.buffer(0.0001)
        result = gpd.overlay(gdf1, gdf2_buf, how=how)
        if not result.empty:
            log.info(f"Overlay tier 2 (buffered) succeeded: {len(result)} features")
            return result
    except Exception as e:
        log.warning(f"Overlay tier 2 failed: {e}")

    # Tier 3: per-geometry conservative fallback
    log.warning("Falling back to per-geometry overlay (tier 3)")
    return _per_geometry_overlay(gdf1, gdf2, how, log)


def _per_geometry_overlay(
    gdf1: gpd.GeoDataFrame,
    gdf2: gpd.GeoDataFrame,
    how: str,
    log: logging.Logger
) -> gpd.GeoDataFrame:
    """Row-by-row geometry intersection as a conservative fallback."""
    results = []
    boundary_geom = gdf2.geometry.unary_union

    for idx, row in gdf1.iterrows():
        try:
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            if how == 'intersection':
                clipped = geom.intersection(boundary_geom)
            elif how == 'difference':
                clipped = geom.difference(boundary_geom)
            else:
                clipped = geom.intersection(boundary_geom)

            if clipped is not None and not clipped.is_empty:
                new_row = row.copy()
                new_row['geometry'] = clipped
                results.append(new_row)
        except Exception:
            continue

    if not results:
        return gpd.GeoDataFrame(columns=gdf1.columns, crs=gdf1.crs)

    result_gdf = gpd.GeoDataFrame(results, crs=gdf1.crs)
    log.info(f"Per-geometry overlay produced {len(result_gdf)} features")
    return result_gdf


# ==============================================================================
# Boundary merging (unary_union)
# ==============================================================================

def merge_boundaries(gdf: gpd.GeoDataFrame):
    """
    Merge all features in a GeoDataFrame into a single geometry using unary_union.

    Args:
        gdf: GeoDataFrame with one or more boundary features.

    Returns:
        A single merged Shapely geometry.
    """
    if len(gdf) == 1:
        return gdf.geometry.iloc[0]
    return gdf.geometry.unary_union


# ==============================================================================
# Geometry repair
# ==============================================================================

def repair_geometries(
    gdf: gpd.GeoDataFrame,
    logger_inst: Optional[logging.Logger] = None
) -> gpd.GeoDataFrame:
    """
    Fix invalid geometries and handle mixed geometry types.

    Steps:
    1. Remove null and empty geometries.
    2. Apply make_valid() to repair invalid geometries.
    3. Convert LineString to Polygon via small buffer where mixed types exist.
    4. Filter to valid polygon types.

    Args:
        gdf: Input GeoDataFrame.
        logger_inst: Optional logger.

    Returns:
        Repaired GeoDataFrame with only valid polygon geometries.
    """
    log = logger_inst or logger

    if gdf.empty:
        return gdf

    original_count = len(gdf)

    # Remove null and empty geometries
    gdf = gdf[gdf.geometry.notnull()].copy()
    gdf = gdf[~gdf.geometry.is_empty].copy()

    # Make valid
    gdf['geometry'] = gdf.geometry.make_valid()
    gdf = gdf[gdf.geometry.is_valid].copy()

    # Check for mixed geometry types
    geom_types = set(gdf.geometry.geom_type.unique())
    has_polygons = bool(geom_types & {'Polygon', 'MultiPolygon'})
    has_lines = bool(geom_types & {'LineString', 'MultiLineString'})

    if has_polygons and has_lines:
        log.info(f"Mixed geometry types detected: {geom_types}")

        # Separate polygons and lines
        poly_types = ['Polygon', 'MultiPolygon']
        line_types = ['LineString', 'MultiLineString']

        poly_data = gdf[gdf.geometry.geom_type.isin(poly_types)].copy()
        line_data = gdf[gdf.geometry.geom_type.isin(line_types)].copy()

        # Convert lines to polygons via buffer
        if not line_data.empty:
            try:
                line_data['geometry'] = line_data.geometry.buffer(0.1)
                line_data['geometry'] = line_data.geometry.make_valid()
                line_data = line_data[line_data.geometry.is_valid]
                log.info(f"Converted {len(line_data)} line features to polygons")
            except Exception as e:
                log.warning(f"Line-to-polygon conversion failed: {e}")
                line_data = gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)

        gdf = gpd.GeoDataFrame(
            pd.concat([poly_data, line_data], ignore_index=True),
            crs=gdf.crs
        )

    # Final filter to polygon types only
    valid_types = ['Polygon', 'MultiPolygon']
    gdf = gdf[gdf.geometry.geom_type.isin(valid_types)]

    removed = original_count - len(gdf)
    if removed > 0:
        log.info(f"Geometry repair: {original_count} -> {len(gdf)} (removed {removed})")

    return gdf.reset_index(drop=True)

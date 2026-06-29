#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Spatial analysis utilities with STRtree indexing and clipping.

Provides:
- STRtree spatial index construction
- Best-match feature lookup via STRtree
- Multi-buffer fallback clipping
- Column-collision-safe spatial join
"""

import logging
from typing import List, Optional, Tuple

import geopandas as gpd
import pandas as pd
from shapely.strtree import STRtree

from .field_utils import safe_string_value

logger = logging.getLogger(__name__)


# ==============================================================================
# Spatial index construction
# ==============================================================================

def build_spatial_index(
    gdf: gpd.GeoDataFrame,
    name_field: Optional[str] = None,
    logger_inst: Optional[logging.Logger] = None
) -> Tuple[gpd.GeoDataFrame, STRtree]:
    """
    Build an STRtree spatial index from a GeoDataFrame.
    Automatically filters out null/empty geometries and handles
    bytes-typed attribute values (GBK encoding issue).

    Args:
        gdf: Boundary GeoDataFrame (e.g. village or town boundaries).
        name_field: Name field for matching (e.g. 'DWMC', 'XZQC').
                    If provided, bytes values are decoded.
        logger_inst: Optional logger.

    Returns:
        Tuple of (filtered valid GeoDataFrame, STRtree index).
    """
    log = logger_inst or logger

    # Filter null and empty geometries
    valid_mask = gdf.geometry.notna() & ~gdf.geometry.is_empty
    valid_gdf = gdf[valid_mask].copy()

    # Decode bytes-typed attribute values (GBK-encoded village names)
    if name_field and name_field in valid_gdf.columns:
        if valid_gdf[name_field].dtype == 'object':
            valid_gdf[name_field] = valid_gdf[name_field].apply(
                lambda v: v.decode('gbk') if isinstance(v, bytes) else v
            )

    # Build STRtree
    tree = STRtree(valid_gdf.geometry.values)

    log.info(f"Spatial index built: {len(valid_gdf)} valid geometries")
    return valid_gdf, tree


# ==============================================================================
# Best-match feature lookup
# ==============================================================================

def find_best_match(
    geometry,
    index_gdf: gpd.GeoDataFrame,
    index_tree: STRtree,
    name_field: str = 'DWMC'
) -> Optional[str]:
    """
    Find the best-matching feature name for a given geometry using STRtree.

    Matching strategy:
    1. Query STRtree for all spatially-intersecting candidates.
    2. Compute exact intersection area with each candidate.
    3. Return the name of the candidate with the largest intersection area.

    Args:
        geometry: Shapely geometry to match.
        index_gdf: GeoDataFrame that was indexed.
        index_tree: STRtree index.
        name_field: Column name containing feature names.

    Returns:
        Best-match feature name, or None if no match.
    """
    if geometry is None or geometry.is_empty:
        return None

    try:
        candidate_indices = index_tree.query(geometry, predicate='intersects')

        if len(candidate_indices) == 0:
            return None

        candidates = index_gdf.iloc[candidate_indices]

        best_name = None
        best_area = 0.0

        for idx, row in candidates.iterrows():
            try:
                intersection = geometry.intersection(row.geometry)
                if not intersection.is_empty:
                    area = intersection.area
                    if area > best_area:
                        best_area = area
                        raw_name = row[name_field]
                        # Handle bytes values
                        if isinstance(raw_name, bytes):
                            best_name = raw_name.decode('gbk')
                        else:
                            best_name = str(raw_name) if raw_name else None
            except Exception:
                continue

        return best_name

    except Exception:
        return None


# ==============================================================================
# Clip by boundary with multi-buffer fallback
# ==============================================================================

def clip_by_boundary(
    data_gdf: gpd.GeoDataFrame,
    boundary_gdf: gpd.GeoDataFrame,
    buffer_distances: Optional[List[float]] = None,
    logger_inst: Optional[logging.Logger] = None
) -> gpd.GeoDataFrame:
    """
    Clip data features by a boundary with multi-buffer fallback.

    Strategy:
    1. Spatial join to find intersecting features.
    2. Per-geometry intersection with the original boundary.
    3. If result is empty, retry with progressively larger buffers.

    Args:
        data_gdf: Data to clip (e.g. farmland patches).
        boundary_gdf: Boundary layer (e.g. village boundary).
        buffer_distances: List of buffer distances for fallback
                          (default [0.0001, 0.001]).
        logger_inst: Optional logger.

    Returns:
        Clipped GeoDataFrame with original field structure preserved.
    """
    log = logger_inst or logger

    if buffer_distances is None:
        buffer_distances = [0.0001, 0.001]

    # Ensure CRS match
    if data_gdf.crs != boundary_gdf.crs and boundary_gdf.crs is not None:
        boundary_gdf = boundary_gdf.to_crs(data_gdf.crs)

    # Merge multi-feature boundary into one
    if len(boundary_gdf) > 1:
        merged_geom = boundary_gdf.geometry.unary_union
        boundary_single = gpd.GeoDataFrame(
            {'geometry': [merged_geom]}, crs=boundary_gdf.crs
        )
    else:
        boundary_single = boundary_gdf

    boundary_geom = boundary_single.geometry.iloc[0]

    # Build buffered boundaries for fallback
    buffered_boundaries = [boundary_geom]
    for dist in buffer_distances:
        buffered_boundaries.append(boundary_geom.buffer(dist))

    # Spatial join to find intersecting features
    try:
        sjoin_result = gpd.sjoin(
            data_gdf, boundary_single, how='inner', predicate='intersects'
        )
    except Exception as e:
        log.error(f"Spatial join failed: {e}")
        return gpd.GeoDataFrame(columns=data_gdf.columns, crs=data_gdf.crs)

    if sjoin_result.empty:
        log.info("No intersecting features found")
        return gpd.GeoDataFrame(columns=data_gdf.columns, crs=data_gdf.crs)

    # Get unique intersecting indices
    intersected_indices = sjoin_result.index.unique()
    clipped = data_gdf.loc[intersected_indices].copy()

    log.info(f"Found {len(clipped)} intersecting features, clipping...")

    # Per-geometry clipping with multi-buffer fallback
    def clip_with_fallback(row):
        geom = row.geometry
        for buf_geom in buffered_boundaries:
            try:
                result = geom.intersection(buf_geom)
                if not result.is_empty:
                    return result
            except Exception:
                continue
        return geom  # return original if all fail

    clipped['geometry'] = clipped.apply(clip_with_fallback, axis=1)

    # Remove empty/null geometries
    clipped = clipped[~clipped.geometry.is_empty]
    clipped = clipped[clipped.geometry.notnull()]

    # Make valid
    clipped['geometry'] = clipped.geometry.make_valid()
    clipped = clipped[clipped.geometry.is_valid]

    log.info(f"Clipping result: {len(clipped)} valid features")
    return clipped.reset_index(drop=True)


# ==============================================================================
# Safe spatial join (handles column collisions)
# ==============================================================================

def spatial_join_safe(
    left: gpd.GeoDataFrame,
    right: gpd.GeoDataFrame,
    predicate: str = 'intersects',
    how: str = 'left',
    lsuffix: str = '_left',
    rsuffix: str = '_right',
    logger_inst: Optional[logging.Logger] = None
) -> gpd.GeoDataFrame:
    """
    Perform a spatial join with automatic column collision handling.

    When both GeoDataFrames share column names (other than 'geometry'),
    suffixes are applied to disambiguate.

    Args:
        left: Left GeoDataFrame.
        right: Right GeoDataFrame.
        predicate: Spatial predicate ('intersects', 'within', 'contains').
        how: Join type ('left', 'inner', 'right').
        lsuffix: Suffix for left-side duplicate columns.
        rsuffix: Suffix for right-side duplicate columns.
        logger_inst: Optional logger.

    Returns:
        Spatially joined GeoDataFrame.
    """
    log = logger_inst or logger

    # Ensure CRS match
    if left.crs != right.crs and right.crs is not None:
        right = right.to_crs(left.crs)

    try:
        result = gpd.sjoin(
            left, right,
            how=how,
            predicate=predicate,
            lsuffix=lsuffix,
            rsuffix=rsuffix
        )
        log.info(f"Spatial join ({how}, {predicate}): {len(result)} features")
        return result
    except Exception as e:
        log.error(f"Spatial join failed: {e}")
        return gpd.GeoDataFrame(columns=left.columns, crs=left.crs)

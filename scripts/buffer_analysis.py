#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Buffer analysis tools for GIS spatial operations.

Provides:
- Single buffer creation with configurable cap styles
- Multi-ring buffer generation with optional dissolve
- Variable-distance buffers driven by attribute fields
- Negative (inset/erosion) buffers
"""

import logging
from typing import Optional, Union

import geopandas as gpd
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon

logger = logging.getLogger(__name__)

# Cap style mapping for shapely buffer
_CAP_STYLE_MAP = {
    'round': 1,
    'flat': 2,
    'square': 3,
}


# ==============================================================================
# Single buffer creation
# ==============================================================================

def create_buffer(
    gdf: gpd.GeoDataFrame,
    distance: Union[int, float],
    cap_style: str = 'round'
) -> gpd.GeoDataFrame:
    """
    Create a buffer around all geometries in a GeoDataFrame.

    Args:
        gdf: Input GeoDataFrame.
        distance: Buffer distance (in CRS units).
        cap_style: Cap style — 'round', 'flat', or 'square'.

    Returns:
        New GeoDataFrame with buffered geometries and original attributes.
    """
    try:
        cap = _CAP_STYLE_MAP.get(cap_style, 1)
        result = gdf.copy()
        result['geometry'] = gdf.geometry.buffer(distance, cap_style=cap)
        logger.info(
            f"Created buffer: distance={distance}, cap_style={cap_style}, "
            f"{len(result)} features"
        )
        return result
    except Exception as e:
        logger.error(f"Failed to create buffer: {e}")
        return gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)


# ==============================================================================
# Multi-ring buffer
# ==============================================================================

def create_multi_ring_buffer(
    gdf: gpd.GeoDataFrame,
    distances: list,
    dissolve_rings: bool = False
) -> gpd.GeoDataFrame:
    """
    Create concentric multi-ring buffers around geometries.

    Each ring represents the annular area between two consecutive distances.
    Optionally dissolve all rings at each distance into a single feature.

    Args:
        gdf: Input GeoDataFrame.
        distances: List of buffer distances, sorted ascending.
        dissolve_rings: If True, dissolve all features at each ring distance.

    Returns:
        GeoDataFrame with ring geometries and a 'ring_distance' attribute.
    """
    try:
        sorted_dists = sorted(distances)
        rings = []

        for i, dist in enumerate(sorted_dists):
            outer = gdf.geometry.buffer(dist)
            if i == 0:
                # Innermost ring is just the buffer
                ring_geom = outer
            else:
                inner = gdf.geometry.buffer(sorted_dists[i - 1])
                ring_geom = outer.difference(inner)

            if dissolve_rings:
                merged = ring_geom.unary_union
                rings.append({'geometry': merged, 'ring_distance': dist})
            else:
                for idx, geom in enumerate(ring_geom):
                    row = {'geometry': geom, 'ring_distance': dist}
                    if geom is not None and not geom.is_empty:
                        rings.append(row)

        result = gpd.GeoDataFrame(rings, crs=gdf.crs)
        logger.info(
            f"Multi-ring buffer: {len(sorted_dists)} distances, "
            f"{len(result)} ring features"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to create multi-ring buffer: {e}")
        return gpd.GeoDataFrame(columns=['geometry', 'ring_distance'], crs=gdf.crs)


# ==============================================================================
# Variable-distance buffer
# ==============================================================================

def create_variable_buffer(
    gdf: gpd.GeoDataFrame,
    distance_field: str
) -> gpd.GeoDataFrame:
    """
    Create buffers with distances varying per feature based on an attribute field.

    Args:
        gdf: Input GeoDataFrame.
        distance_field: Column name containing buffer distance values.

    Returns:
        GeoDataFrame with variable-distance buffered geometries.
    """
    try:
        if distance_field not in gdf.columns:
            raise ValueError(f"Field '{distance_field}' not found in GeoDataFrame")

        result = gdf.copy()
        result['geometry'] = gdf.apply(
            lambda row: row.geometry.buffer(float(row[distance_field]))
            if row.geometry is not None and not row.geometry.is_empty
            else row.geometry,
            axis=1
        )

        logger.info(
            f"Variable buffer using '{distance_field}': {len(result)} features"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to create variable buffer: {e}")
        return gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)


# ==============================================================================
# Negative buffer (inset / erosion)
# ==============================================================================

def negative_buffer(
    gdf: gpd.GeoDataFrame,
    distance: Union[int, float]
) -> gpd.GeoDataFrame:
    """
    Apply a negative (inward) buffer to shrink polygon geometries.

    Useful for eroding polygon boundaries. Geometries that disappear
    (shrink to empty) after the negative buffer are excluded.

    Args:
        gdf: Input GeoDataFrame with polygon geometries.
        distance: Positive number representing the inset distance.

    Returns:
        GeoDataFrame with eroded geometries (empty geometries removed).
    """
    try:
        result = gdf.copy()
        result['geometry'] = gdf.geometry.buffer(-abs(distance))

        # Remove empty or null geometries that collapsed
        result = result[~result.geometry.is_empty]
        result = result[result.geometry.notnull()]

        logger.info(
            f"Negative buffer: distance={distance}, "
            f"{len(result)}/{len(gdf)} features remaining"
        )
        return result.reset_index(drop=True)

    except Exception as e:
        logger.error(f"Failed to apply negative buffer: {e}")
        return gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)

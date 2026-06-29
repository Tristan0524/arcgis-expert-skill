#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Proximity analysis tools for measuring spatial distances and relationships.

Provides:
- Near-table computation between source and target features
- Point-to-target distance calculation
- Comprehensive near-table generation with bearing information
"""

import logging
from typing import Optional, Union

import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point

logger = logging.getLogger(__name__)


# ==============================================================================
# Near table (source-to-nearest-target)
# ==============================================================================

def calculate_near_table(
    source_gdf: gpd.GeoDataFrame,
    target_gdf: gpd.GeoDataFrame,
    max_distance: Optional[float] = None
) -> gpd.GeoDataFrame:
    """
    Calculate a near table mapping each source feature to its nearest target feature.

    Uses GeoPandas spatial index for efficient nearest-neighbour lookup.

    Args:
        source_gdf: Source GeoDataFrame.
        target_gdf: Target GeoDataFrame.
        max_distance: Optional maximum search distance. Pairs farther apart
                      are excluded.

    Returns:
        GeoDataFrame with source features plus 'NEAR_ID', 'NEAR_DIST' columns.
    """
    try:
        # Ensure CRS match
        if source_gdf.crs != target_gdf.crs and target_gdf.crs is not None:
            target_gdf = target_gdf.to_crs(source_gdf.crs)

        results = []
        sindex = target_gdf.sindex

        for idx, row in source_gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            centroid = geom.centroid
            # Use spatial index to find candidates within a search radius
            if max_distance is not None:
                candidates_idx = list(sindex.query(centroid.buffer(max_distance)))
            else:
                candidates_idx = list(sindex.query(centroid))

            if not candidates_idx:
                # Fall back to brute-force nearest
                candidates_idx = list(range(len(target_gdf)))

            min_dist = float('inf')
            nearest_id = None

            for ci in candidates_idx:
                try:
                    tgt = target_gdf.iloc[ci]
                    dist = centroid.distance(tgt.geometry)
                    if dist < min_dist:
                        min_dist = dist
                        nearest_id = ci
                except Exception:
                    continue

            if nearest_id is not None and (max_distance is None or min_dist <= max_distance):
                out_row = row.to_dict()
                out_row['NEAR_ID'] = nearest_id
                out_row['NEAR_DIST'] = min_dist
                results.append(out_row)

        result = gpd.GeoDataFrame(results, crs=source_gdf.crs)
        logger.info(
            f"Near table: {len(result)} source features matched "
            f"to {len(target_gdf)} targets"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to calculate near table: {e}")
        return gpd.GeoDataFrame(columns=list(source_gdf.columns) + ['NEAR_ID', 'NEAR_DIST'],
                                crs=source_gdf.crs)


# ==============================================================================
# Point distance (all pairs)
# ==============================================================================

def point_distance(
    points_gdf: gpd.GeoDataFrame,
    target_gdf: gpd.GeoDataFrame
) -> pd.DataFrame:
    """
    Calculate distances from each point to every target feature.

    Returns a DataFrame with columns: SRC_ID, TGT_ID, DISTANCE.

    Args:
        points_gdf: Source point GeoDataFrame.
        target_gdf: Target GeoDataFrame.

    Returns:
        DataFrame of pairwise distances.
    """
    try:
        # Ensure CRS match
        if points_gdf.crs != target_gdf.crs and target_gdf.crs is not None:
            target_gdf = target_gdf.to_crs(points_gdf.crs)

        records = []
        for src_idx, src_row in points_gdf.iterrows():
            src_geom = src_row.geometry
            if src_geom is None or src_geom.is_empty:
                continue
            centroid = src_geom.centroid

            for tgt_idx, tgt_row in target_gdf.iterrows():
                tgt_geom = tgt_row.geometry
                if tgt_geom is None or tgt_geom.is_empty:
                    continue
                dist = centroid.distance(tgt_geom)
                records.append({
                    'SRC_ID': src_idx,
                    'TGT_ID': tgt_idx,
                    'DISTANCE': dist,
                })

        df = pd.DataFrame(records, columns=['SRC_ID', 'TGT_ID', 'DISTANCE'])
        logger.info(f"Point distance: {len(df)} pairs computed")
        return df

    except Exception as e:
        logger.error(f"Failed to compute point distances: {e}")
        return pd.DataFrame(columns=['SRC_ID', 'TGT_ID', 'DISTANCE'])


# ==============================================================================
# Generate near table with bearing
# ==============================================================================

def generate_near_table(
    source_gdf: gpd.GeoDataFrame,
    target_gdf: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    """
    Generate a near table with nearest-target ID, distance, and bearing.

    Bearing is calculated as the compass azimuth (degrees clockwise from north)
    from source centroid to target centroid.

    Args:
        source_gdf: Source GeoDataFrame.
        target_gdf: Target GeoDataFrame.

    Returns:
        GeoDataFrame with 'NEAR_ID', 'NEAR_DIST', 'BEARING' columns.
    """
    try:
        # Ensure CRS match
        if source_gdf.crs != target_gdf.crs and target_gdf.crs is not None:
            target_gdf = target_gdf.to_crs(source_gdf.crs)

        results = []
        sindex = target_gdf.sindex

        for idx, row in source_gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            src_centroid = geom.centroid
            candidates_idx = list(sindex.query(src_centroid))
            if not candidates_idx:
                candidates_idx = list(range(len(target_gdf)))

            min_dist = float('inf')
            nearest_id = None
            nearest_centroid = None

            for ci in candidates_idx:
                try:
                    tgt = target_gdf.iloc[ci]
                    dist = src_centroid.distance(tgt.geometry.centroid)
                    if dist < min_dist:
                        min_dist = dist
                        nearest_id = ci
                        nearest_centroid = tgt.geometry.centroid
                except Exception:
                    continue

            if nearest_id is not None:
                # Calculate bearing
                bearing = _calculate_bearing(src_centroid, nearest_centroid)
                out_row = row.to_dict()
                out_row['NEAR_ID'] = nearest_id
                out_row['NEAR_DIST'] = min_dist
                out_row['BEARING'] = bearing
                results.append(out_row)

        result = gpd.GeoDataFrame(results, crs=source_gdf.crs)
        logger.info(f"Near table generated: {len(result)} features")
        return result

    except Exception as e:
        logger.error(f"Failed to generate near table: {e}")
        return gpd.GeoDataFrame(
            columns=list(source_gdf.columns) + ['NEAR_ID', 'NEAR_DIST', 'BEARING'],
            crs=source_gdf.crs
        )


def _calculate_bearing(from_point: Point, to_point: Point) -> float:
    """
    Calculate compass bearing from one point to another.

    Args:
        from_point: Source Shapely Point.
        to_point: Target Shapely Point.

    Returns:
        Bearing in degrees (0-360, clockwise from north).
    """
    dx = to_point.x - from_point.x
    dy = to_point.y - from_point.y
    bearing = np.degrees(np.arctan2(dx, dy))  # atan2(dx, dy) for compass
    return float(bearing % 360)

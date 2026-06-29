#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dissolve and merge operations for polygon GeoDataFrames.

Provides:
- Dissolve with aggregated statistics
- Eliminate small polygons by merging into neighbours
- Merge multiple layers with conflict resolution
"""

import logging
from typing import Dict, List, Optional, Union

import geopandas as gpd
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon

logger = logging.getLogger(__name__)


# ==============================================================================
# Dissolve with aggregated statistics
# ==============================================================================

def dissolve_with_stats(
    gdf: gpd.GeoDataFrame,
    by_field: str,
    agg_dict: Optional[Dict[str, Union[str, callable]]] = None
) -> gpd.GeoDataFrame:
    """
    Dissolve features by a grouping field with optional aggregate statistics.

    Args:
        gdf: Input GeoDataFrame.
        by_field: Column name to group by.
        agg_dict: Aggregation dictionary, e.g.
                  {'area': 'sum', 'pop': 'mean'}.
                  If None, only geometry dissolve is performed.

    Returns:
        Dissolved GeoDataFrame with one row per unique group value.
    """
    try:
        if by_field not in gdf.columns:
            raise ValueError(f"Field '{by_field}' not found in GeoDataFrame")

        if agg_dict is not None:
            # Filter agg_dict to only include columns that exist
            valid_agg = {k: v for k, v in agg_dict.items() if k in gdf.columns}
            result = gdf.dissolve(by=by_field, aggfunc=valid_agg).reset_index()
        else:
            result = gdf.dissolve(by=by_field).reset_index()

        # Make geometries valid
        result['geometry'] = result.geometry.make_valid()

        logger.info(
            f"Dissolved by '{by_field}': {len(gdf)} -> {len(result)} features"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to dissolve: {e}")
        return gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)


# ==============================================================================
# Eliminate small polygons
# ==============================================================================

def eliminate_small_polygons(
    gdf: gpd.GeoDataFrame,
    min_area: float,
    merge_into: str = 'largest_neighbor'
) -> gpd.GeoDataFrame:
    """
    Merge small polygons into their largest neighbour.

    Args:
        gdf: Input GeoDataFrame with polygon geometries.
        min_area: Minimum area threshold. Polygons smaller than this are
                  candidates for elimination.
        merge_into: Merge strategy — 'largest_neighbor' merges into the
                    biggest adjacent polygon.

    Returns:
        GeoDataFrame with small polygons merged.
    """
    try:
        result = gdf.copy()

        # Build spatial index
        sindex = result.sindex

        # Identify small polygons
        small_mask = result.geometry.area < min_area
        small_indices = result.index[small_mask].tolist()

        if not small_indices:
            logger.info("No small polygons found; nothing to eliminate")
            return result

        merged_count = 0
        for idx in small_indices:
            geom = result.loc[idx, 'geometry']
            if geom is None or geom.is_empty:
                continue

            # Find neighbours via spatial index
            candidates = list(sindex.query(geom, predicate='intersects'))
            # Exclude self
            neighbours = [
                ci for ci in candidates
                if result.index[ci] != idx
                and result.index[ci] not in small_indices
            ]

            if not neighbours:
                continue

            if merge_into == 'largest_neighbor':
                # Find the largest neighbour
                best_idx = None
                best_area = -1
                for ni in neighbours:
                    n_area = result.iloc[ni].geometry.area
                    if n_area > best_area:
                        best_area = n_area
                        best_idx = result.index[ni]

                if best_idx is not None:
                    merged_geom = result.loc[best_idx, 'geometry'].union(geom)
                    result.loc[best_idx, 'geometry'] = merged_geom
                    result.loc[idx, 'geometry'] = None
                    merged_count += 1

        # Remove merged (null geometry) rows
        result = result[result.geometry.notnull()].reset_index(drop=True)

        logger.info(
            f"Eliminated {merged_count}/{len(small_indices)} small polygons "
            f"(min_area={min_area})"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to eliminate small polygons: {e}")
        return gdf.copy()


# ==============================================================================
# Merge layers
# ==============================================================================

def merge_layers(
    gdf_list: List[gpd.GeoDataFrame],
    resolve_conflicts: str = 'keep_first'
) -> gpd.GeoDataFrame:
    """
    Merge multiple GeoDataFrames into a single layer.

    Args:
        gdf_list: List of GeoDataFrames to merge.
        resolve_conflicts: Strategy for schema mismatches:
            - 'keep_first': Keep columns from the first layer; fill missing
              with None for others.
            - 'union': Union of all columns; fill missing with None.

    Returns:
        Merged GeoDataFrame.
    """
    try:
        if not gdf_list:
            return gpd.GeoDataFrame()

        if len(gdf_list) == 1:
            return gdf_list[0].copy()

        # Determine target CRS from first layer
        target_crs = gdf_list[0].crs

        # Reproject all layers to target CRS
        reprojected = []
        for gdf in gdf_list:
            if gdf.crs != target_crs and gdf.crs is not None and target_crs is not None:
                gdf = gdf.to_crs(target_crs)
            reprojected.append(gdf)

        if resolve_conflicts == 'union':
            # Union of all columns
            result = pd.concat(reprojected, ignore_index=True, sort=False)
            result = gpd.GeoDataFrame(result, crs=target_crs)
        else:
            # Keep columns from the first layer
            target_cols = list(reprojected[0].columns)
            aligned = []
            for gdf in reprojected:
                # Add missing columns as None
                for col in target_cols:
                    if col not in gdf.columns:
                        gdf = gdf.copy()
                        gdf[col] = None
                aligned.append(gdf[target_cols])
            result = pd.concat(aligned, ignore_index=True)
            result = gpd.GeoDataFrame(result, crs=target_crs)

        logger.info(
            f"Merged {len(gdf_list)} layers: {len(result)} total features"
        )
        return result

    except Exception as e:
        logger.error(f"Failed to merge layers: {e}")
        return gpd.GeoDataFrame()

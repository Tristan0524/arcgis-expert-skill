#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Feature selection tools for spatial and attribute queries.

Provides:
- Select by attribute (SQL-like expressions)
- Select by location (spatial predicates)
- Split features by attribute into separate files
"""

import os
import logging
from pathlib import Path
from typing import List, Optional, Union

import geopandas as gpd
import pandas as pd

logger = logging.getLogger(__name__)


# ==============================================================================
# Select by attribute
# ==============================================================================

def select_by_attribute(
    gdf: gpd.GeoDataFrame,
    expression: str
) -> gpd.GeoDataFrame:
    """
    Select features matching an attribute expression.

    The expression follows pandas query syntax, e.g.:
        'AREA > 100', 'NAME == "Beijing"', 'POP >= 5000 and TYPE == "urban"'

    Args:
        gdf: Input GeoDataFrame.
        expression: Query expression string (pandas .query() syntax).

    Returns:
        GeoDataFrame of matching features.
    """
    try:
        result = gdf.query(expression)

        logger.info(
            f"Select by attribute: '{expression}' -> "
            f"{len(result)}/{len(gdf)} features"
        )
        return result.copy().reset_index(drop=True)

    except Exception as e:
        # Fallback: try Python eval for more complex expressions
        try:
            mask = gdf.eval(expression)
            result = gdf[mask]
            logger.info(
                f"Select by attribute (eval): '{expression}' -> "
                f"{len(result)}/{len(gdf)} features"
            )
            return result.copy().reset_index(drop=True)
        except Exception as e2:
            logger.error(f"Select by attribute failed: {e2}")
            return gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)


# ==============================================================================
# Select by location
# ==============================================================================

def select_by_location(
    gdf: gpd.GeoDataFrame,
    select_features: gpd.GeoDataFrame,
    predicate: str = 'intersects'
) -> gpd.GeoDataFrame:
    """
    Select features based on spatial relationship with another layer.

    Args:
        gdf: Input GeoDataFrame to select from.
        select_features: GeoDataFrame defining the selection geometry.
        predicate: Spatial predicate — 'intersects', 'within', 'contains',
                   'touches', 'crosses', 'overlaps'.

    Returns:
        GeoDataFrame of selected features matching the spatial predicate.
    """
    try:
        # Ensure CRS match
        if gdf.crs != select_features.crs and select_features.crs is not None:
            select_features = select_features.to_crs(gdf.crs)

        # Merge selection features into one geometry for efficiency
        if len(select_features) > 1:
            merged_geom = select_features.geometry.unary_union
            select_single = gpd.GeoDataFrame(
                {'geometry': [merged_geom]}, crs=gdf.crs
            )
        else:
            select_single = select_features

        # Spatial join to find matching features
        sjoin_result = gpd.sjoin(
            gdf, select_single, how='inner', predicate=predicate
        )

        # Get unique indices from the original GeoDataFrame
        selected_indices = sjoin_result.index.unique()
        result = gdf.loc[selected_indices].copy().reset_index(drop=True)

        logger.info(
            f"Select by location ({predicate}): "
            f"{len(result)}/{len(gdf)} features selected"
        )
        return result

    except Exception as e:
        logger.error(f"Select by location failed: {e}")
        return gpd.GeoDataFrame(columns=gdf.columns, crs=gdf.crs)


# ==============================================================================
# Split by attribute
# ==============================================================================

def split_by_attribute(
    gdf: gpd.GeoDataFrame,
    split_field: str,
    output_dir: str
) -> List[str]:
    """
    Split a GeoDataFrame into separate shapefiles based on a categorical field.

    Each unique value of the field produces one output file named after the value.

    Args:
        gdf: Input GeoDataFrame.
        split_field: Categorical field to split by.
        output_dir: Output directory for the split shapefiles.

    Returns:
        List of output shapefile paths.
    """
    try:
        if split_field not in gdf.columns:
            raise ValueError(f"Field '{split_field}' not found in GeoDataFrame")

        os.makedirs(output_dir, exist_ok=True)

        output_files = []
        unique_values = gdf[split_field].dropna().unique()

        for value in unique_values:
            subset = gdf[gdf[split_field] == value].copy().reset_index(drop=True)

            if subset.empty:
                continue

            # Sanitize filename
            safe_name = str(value).replace('/', '_').replace('\\', '_')
            safe_name = safe_name.replace(' ', '_').replace(':', '_')
            # Limit length
            if len(safe_name) > 50:
                safe_name = safe_name[:50]

            out_path = os.path.join(output_dir, f"{safe_name}.shp")
            subset.to_file(out_path, driver='ESRI Shapefile', encoding='utf-8')
            output_files.append(out_path)

        logger.info(
            f"Split by '{split_field}': {len(gdf)} features -> "
            f"{len(output_files)} files in {output_dir}"
        )
        return output_files

    except Exception as e:
        logger.error(f"Split by attribute failed: {e}")
        return []

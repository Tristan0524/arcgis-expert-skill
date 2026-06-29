#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Spatial statistics tools for spatial pattern analysis.

Provides:
- Hot spot analysis (Getis-Ord Gi*)
- Global spatial autocorrelation (Moran's I, Geary's C)
- Local Moran's I (LISA)
- Standard deviational ellipse
- Mean center calculation
"""

import logging
from typing import Dict, List, Optional, Union

import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point

logger = logging.getLogger(__name__)


# ==============================================================================
# Hot spot analysis (Getis-Ord Gi*)
# ==============================================================================

def hot_spot_analysis(
    gdf: gpd.GeoDataFrame,
    field: str,
    weight_type: str = 'queen'
) -> gpd.GeoDataFrame:
    """
    Perform Getis-Ord Gi* hot spot analysis.

    Args:
        gdf: Input GeoDataFrame.
        field: Numeric field to analyse.
        weight_type: Spatial weight type — 'queen' or 'rook'.

    Returns:
        GeoDataFrame with 'Gi', 'Gi_pvalue', 'Gi_zscore' columns appended.
    """
    try:
        from libpysal.weights import Queen, Rook
        from esda import G_Local

        if field not in gdf.columns:
            raise ValueError(f"Field '{field}' not found in GeoDataFrame")

        # Build spatial weights
        if weight_type == 'rook':
            w = Rook.from_dataframe(gdf)
        else:
            w = Queen.from_dataframe(gdf)

        w.transform = 'r'  # row-standardize

        values = gdf[field].values.astype(float)
        g_local = G_Local(values, w)

        result = gdf.copy()
        result['Gi'] = g_local.Gs
        result['Gi_pvalue'] = g_local.p_sim if hasattr(g_local, 'p_sim') else g_local.p_norm
        result['Gi_zscore'] = g_local.z_sim if hasattr(g_local, 'z_sim') else g_local.z_norm

        logger.info(f"Hot spot analysis on '{field}': {len(result)} features")
        return result

    except ImportError:
        logger.error("libpysal and esda are required for hot spot analysis")
        raise
    except Exception as e:
        logger.error(f"Hot spot analysis failed: {e}")
        raise


# ==============================================================================
# Global spatial autocorrelation
# ==============================================================================

def spatial_autocorrelation(
    gdf: gpd.GeoDataFrame,
    field: str,
    method: str = 'moran'
) -> Dict:
    """
    Compute global spatial autocorrelation statistics.

    Args:
        gdf: Input GeoDataFrame.
        field: Numeric field to analyse.
        method: Method — 'moran' (Moran's I) or 'geary' (Geary's C).

    Returns:
        Dict with keys: 'statistic', 'p_value', 'z_score', 'expected'.
    """
    try:
        from libpysal.weights import Queen
        from esda import Moran, Geary

        if field not in gdf.columns:
            raise ValueError(f"Field '{field}' not found in GeoDataFrame")

        w = Queen.from_dataframe(gdf)
        w.transform = 'r'

        values = gdf[field].values.astype(float)

        if method == 'geary':
            gc = Geary(values, w)
            result = {
                'statistic': gc.C,
                'p_value': gc.p_sim if hasattr(gc, 'p_sim') else gc.p_norm,
                'z_score': gc.z_sim if hasattr(gc, 'z_sim') else gc.z_norm,
                'expected': gc.EC,
                'method': 'Geary_C',
            }
        else:
            mi = Moran(values, w)
            result = {
                'statistic': mi.I,
                'p_value': mi.p_sim if hasattr(mi, 'p_sim') else mi.p_norm,
                'z_score': mi.z_sim if hasattr(mi, 'z_sim') else mi.z_norm,
                'expected': mi.EI,
                'method': 'Moran_I',
            }

        logger.info(
            f"Spatial autocorrelation ({result['method']}): "
            f"I/C={result['statistic']:.4f}, p={result['p_value']:.4f}"
        )
        return result

    except ImportError:
        logger.error("libpysal and esda are required for spatial autocorrelation")
        raise
    except Exception as e:
        logger.error(f"Spatial autocorrelation failed: {e}")
        raise


# ==============================================================================
# Local Moran's I (LISA)
# ==============================================================================

def local_moran(
    gdf: gpd.GeoDataFrame,
    field: str
) -> gpd.GeoDataFrame:
    """
    Compute Local Moran's I (LISA) statistics for cluster/outlier detection.

    Args:
        gdf: Input GeoDataFrame.
        field: Numeric field to analyse.

    Returns:
        GeoDataFrame with 'LISA_I', 'LISA_pvalue', 'LISA_type' columns.
        LISA_type: 'HH' (high-high), 'LL' (low-low),
                   'HL' (high-low), 'LH' (low-high), 'ns' (not significant).
    """
    try:
        from libpysal.weights import Queen
        from esda import Moran_Local

        if field not in gdf.columns:
            raise ValueError(f"Field '{field}' not found in GeoDataFrame")

        w = Queen.from_dataframe(gdf)
        w.transform = 'r'

        values = gdf[field].values.astype(float)
        lisa = Moran_Local(values, w)

        result = gdf.copy()
        result['LISA_I'] = lisa.Is
        result['LISA_pvalue'] = lisa.p_sim if hasattr(lisa, 'p_sim') else lisa.p_norm

        # Classify cluster types
        q = lisa.q  # quadrant assignment: 1=HH, 2=LH, 3=LL, 4=HL
        sig = result['LISA_pvalue'].values < 0.05

        type_map = {1: 'HH', 2: 'LH', 3: 'LL', 4: 'HL'}
        lisa_types = []
        for qi, si in zip(q, sig):
            if si:
                lisa_types.append(type_map.get(qi, 'ns'))
            else:
                lisa_types.append('ns')

        result['LISA_type'] = lisa_types

        logger.info(f"Local Moran's I on '{field}': {len(result)} features")
        return result

    except ImportError:
        logger.error("libpysal and esda are required for local Moran analysis")
        raise
    except Exception as e:
        logger.error(f"Local Moran failed: {e}")
        raise


# ==============================================================================
# Standard deviational ellipse
# ==============================================================================

def standard_deviational_ellipse(
    gdf: gpd.GeoDataFrame,
    weight_field: Optional[str] = None
) -> Dict:
    """
    Compute the standard deviational ellipse for a set of features.

    Args:
        gdf: Input GeoDataFrame.
        weight_field: Optional field for weighting observations.

    Returns:
        Dict with keys: 'center_x', 'center_y', 'semi_major', 'semi_minor',
        'rotation', 'ellipse_wkt'.
    """
    try:
        centroids = gdf.geometry.centroid
        xs = centroids.x.values.astype(float)
        ys = centroids.y.values.astype(float)

        if weight_field and weight_field in gdf.columns:
            weights = gdf[weight_field].values.astype(float)
            weights = weights / weights.sum()
        else:
            weights = np.ones(len(xs)) / len(xs)

        # Weighted mean center
        cx = np.sum(xs * weights)
        cy = np.sum(ys * weights)

        # Centered coordinates
        dx = xs - cx
        dy = ys - cy

        # Weighted covariance matrix
        sxx = np.sum(weights * dx * dx)
        syy = np.sum(weights * dy * dy)
        sxy = np.sum(weights * dx * dy)

        # Rotation angle
        theta = 0.5 * np.arctan2(2 * sxy, sxx - syy)

        # Semi-axes
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)

        sigma_x = np.sqrt(2) * np.sqrt(
            np.sum(weights * (dx * cos_t - dy * sin_t) ** 2)
        )
        sigma_y = np.sqrt(2) * np.sqrt(
            np.sum(weights * (dx * sin_t + dy * cos_t) ** 2)
        )

        semi_major = max(sigma_x, sigma_y)
        semi_minor = min(sigma_x, sigma_y)
        rotation_deg = np.degrees(theta)

        result = {
            'center_x': cx,
            'center_y': cy,
            'semi_major': semi_major,
            'semi_minor': semi_minor,
            'rotation': rotation_deg,
        }

        logger.info(
            f"Standard deviational ellipse: center=({cx:.2f}, {cy:.2f}), "
            f"major={semi_major:.2f}, minor={semi_minor:.2f}"
        )
        return result

    except Exception as e:
        logger.error(f"Standard deviational ellipse failed: {e}")
        raise


# ==============================================================================
# Mean center
# ==============================================================================

def mean_center(
    gdf: gpd.GeoDataFrame,
    weight_field: Optional[str] = None
) -> Dict:
    """
    Calculate the weighted or unweighted mean center of features.

    Args:
        gdf: Input GeoDataFrame.
        weight_field: Optional field for weighting observations.

    Returns:
        Dict with keys: 'x', 'y', 'point' (Shapely Point).
    """
    try:
        centroids = gdf.geometry.centroid
        xs = centroids.x.values.astype(float)
        ys = centroids.y.values.astype(float)

        if weight_field and weight_field in gdf.columns:
            weights = gdf[weight_field].values.astype(float)
            total_w = weights.sum()
            cx = np.sum(xs * weights) / total_w
            cy = np.sum(ys * weights) / total_w
        else:
            cx = np.mean(xs)
            cy = np.mean(ys)

        result = {
            'x': float(cx),
            'y': float(cy),
            'point': Point(cx, cy),
        }

        logger.info(f"Mean center: ({cx:.4f}, {cy:.4f})")
        return result

    except Exception as e:
        logger.error(f"Mean center calculation failed: {e}")
        raise

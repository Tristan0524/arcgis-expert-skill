#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Spatial interpolation tools for geostatistical analysis.

Provides:
- Inverse Distance Weighting (IDW) interpolation
- Ordinary kriging
- Universal kriging
- Spline interpolation
- Variogram computation
"""

import os
import logging
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ==============================================================================
# IDW interpolation
# ==============================================================================

def idw_interpolation(
    points_shp: str,
    value_field: str,
    output_raster: str,
    power: float = 2,
    cell_size: Optional[float] = None
) -> str:
    """
    Perform Inverse Distance Weighting (IDW) interpolation.

    Args:
        points_shp: Path to input point shapefile.
        value_field: Attribute field containing sample values.
        output_raster: Output raster file path.
        power: Distance weighting power (default 2).
        cell_size: Output cell size. If None, auto-calculated from point extent.

    Returns:
        Output file path.
    """
    try:
        import geopandas as gpd
        import rasterio
        from rasterio.transform import from_bounds

        gdf = gpd.read_file(points_shp)

        if value_field not in gdf.columns:
            raise ValueError(f"Field '{value_field}' not found")

        coords = np.array([(p.x, p.y) for p in gdf.geometry.centroid])
        values = gdf[value_field].values.astype(float)

        # Determine output grid
        bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]
        if cell_size is None:
            cell_size = max(bounds[2] - bounds[0], bounds[3] - bounds[1]) / 100.0

        width = int((bounds[2] - bounds[0]) / cell_size) + 1
        height = int((bounds[3] - bounds[1]) / cell_size) + 1

        # Create grid
        x_coords = np.linspace(bounds[0], bounds[2], width)
        y_coords = np.linspace(bounds[3], bounds[1], height)
        xx, yy = np.meshgrid(x_coords, y_coords)

        # IDW computation
        result = np.zeros_like(xx, dtype=np.float64)
        for i in range(height):
            for j in range(width):
                px, py = xx[i, j], yy[i, j]
                dists = np.sqrt((coords[:, 0] - px) ** 2 + (coords[:, 1] - py) ** 2)
                dists = np.maximum(dists, 1e-10)  # avoid division by zero
                weights = 1.0 / (dists ** power)
                result[i, j] = np.sum(weights * values) / np.sum(weights)

        # Write raster
        out_dir = os.path.dirname(output_raster)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        transform = from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], width, height)
        meta = {
            'driver': 'GTiff',
            'height': height,
            'width': width,
            'count': 1,
            'dtype': 'float64',
            'crs': gdf.crs,
            'transform': transform,
        }

        with rasterio.open(output_raster, 'w', **meta) as dst:
            dst.write(result, 1)

        logger.info(f"IDW interpolation -> {output_raster} ({width}x{height})")
        return output_raster

    except Exception as e:
        logger.error(f"IDW interpolation failed: {e}")
        raise


# ==============================================================================
# Ordinary kriging
# ==============================================================================

def ordinary_kriging(
    points_shp: str,
    value_field: str,
    output_raster: str,
    variogram_model: str = 'spherical'
) -> str:
    """
    Perform ordinary kriging interpolation using pykrige.

    Args:
        points_shp: Path to input point shapefile.
        value_field: Attribute field containing sample values.
        output_raster: Output raster file path.
        variogram_model: Variogram model — 'linear', 'power', 'gaussian',
                         'spherical', 'exponential'.

    Returns:
        Output file path.
    """
    try:
        from pykrige.ok import OrdinaryKriging
        import geopandas as gpd
        import rasterio
        from rasterio.transform import from_bounds

        gdf = gpd.read_file(points_shp)

        if value_field not in gdf.columns:
            raise ValueError(f"Field '{value_field}' not found")

        x = np.array([p.x for p in gdf.geometry.centroid])
        y = np.array([p.y for p in gdf.geometry.centroid])
        z = gdf[value_field].values.astype(float)

        # Build kriging model
        ok = OrdinaryKriging(
            x, y, z,
            variogram_model=variogram_model,
            verbose=False,
            enable_plotting=False,
        )

        # Create prediction grid
        bounds = gdf.total_bounds
        n_cells = 100
        xgrid = np.linspace(bounds[0], bounds[2], n_cells)
        ygrid = np.linspace(bounds[1], bounds[3], n_cells)

        z_pred, ss_pred = ok.execute('grid', xgrid, ygrid)

        # Write raster (flip y to match raster convention)
        z_pred = np.flipud(z_pred)
        width = len(xgrid)
        height = len(ygrid)

        out_dir = os.path.dirname(output_raster)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        transform = from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], width, height)
        meta = {
            'driver': 'GTiff',
            'height': height,
            'width': width,
            'count': 1,
            'dtype': 'float64',
            'crs': gdf.crs,
            'transform': transform,
        }

        with rasterio.open(output_raster, 'w', **meta) as dst:
            dst.write(z_pred, 1)

        logger.info(f"Ordinary kriging ({variogram_model}) -> {output_raster}")
        return output_raster

    except ImportError:
        logger.error("pykrige is required for kriging interpolation")
        raise
    except Exception as e:
        logger.error(f"Ordinary kriging failed: {e}")
        raise


# ==============================================================================
# Universal kriging
# ==============================================================================

def universal_kriging(
    points_shp: str,
    value_field: str,
    output_raster: str,
    drift_functions: Optional[List[str]] = None
) -> str:
    """
    Perform universal kriging with drift functions.

    Args:
        points_shp: Path to input point shapefile.
        value_field: Attribute field containing sample values.
        output_raster: Output raster file path.
        drift_functions: List of drift function names supported by pykrige,
                         e.g. ['specf', 'linear']. If None, defaults to
                         regional-linear drift.

    Returns:
        Output file path.
    """
    try:
        from pykrige.uk import UniversalKriging
        import geopandas as gpd
        import rasterio
        from rasterio.transform import from_bounds

        gdf = gpd.read_file(points_shp)

        if value_field not in gdf.columns:
            raise ValueError(f"Field '{value_field}' not found")

        x = np.array([p.x for p in gdf.geometry.centroid])
        y = np.array([p.y for p in gdf.geometry.centroid])
        z = gdf[value_field].values.astype(float)

        drift = drift_functions or []

        uk = UniversalKriging(
            x, y, z,
            variogram_model='spherical',
            drift_terms=drift,
            verbose=False,
            enable_plotting=False,
        )

        bounds = gdf.total_bounds
        n_cells = 100
        xgrid = np.linspace(bounds[0], bounds[2], n_cells)
        ygrid = np.linspace(bounds[1], bounds[3], n_cells)

        z_pred, ss_pred = uk.execute('grid', xgrid, ygrid)
        z_pred = np.flipud(z_pred)
        width = len(xgrid)
        height = len(ygrid)

        out_dir = os.path.dirname(output_raster)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        transform = from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], width, height)
        meta = {
            'driver': 'GTiff',
            'height': height,
            'width': width,
            'count': 1,
            'dtype': 'float64',
            'crs': gdf.crs,
            'transform': transform,
        }

        with rasterio.open(output_raster, 'w', **meta) as dst:
            dst.write(z_pred, 1)

        logger.info(f"Universal kriging -> {output_raster}")
        return output_raster

    except ImportError:
        logger.error("pykrige is required for universal kriging")
        raise
    except Exception as e:
        logger.error(f"Universal kriging failed: {e}")
        raise


# ==============================================================================
# Spline interpolation
# ==============================================================================

def spline_interpolation(
    points_shp: str,
    value_field: str,
    output_raster: str
) -> str:
    """
    Perform spline interpolation using scipy.

    Args:
        points_shp: Path to input point shapefile.
        value_field: Attribute field containing sample values.
        output_raster: Output raster file path.

    Returns:
        Output file path.
    """
    try:
        import geopandas as gpd
        import rasterio
        from rasterio.transform import from_bounds
        from scipy.interpolate import Rbf

        gdf = gpd.read_file(points_shp)

        if value_field not in gdf.columns:
            raise ValueError(f"Field '{value_field}' not found")

        x = np.array([p.x for p in gdf.geometry.centroid])
        y = np.array([p.y for p in gdf.geometry.centroid])
        z = gdf[value_field].values.astype(float)

        # Build radial basis function interpolator
        rbf = Rbf(x, y, z, function='thin_plate')

        # Create output grid
        bounds = gdf.total_bounds
        n_cells = 100
        xgrid = np.linspace(bounds[0], bounds[2], n_cells)
        ygrid = np.linspace(bounds[1], bounds[3], n_cells)
        xx, yy = np.meshgrid(xgrid, ygrid)

        z_pred = rbf(xx, yy)

        width = len(xgrid)
        height = len(ygrid)

        out_dir = os.path.dirname(output_raster)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        transform = from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], width, height)
        meta = {
            'driver': 'GTiff',
            'height': height,
            'width': width,
            'count': 1,
            'dtype': 'float64',
            'crs': gdf.crs,
            'transform': transform,
        }

        with rasterio.open(output_raster, 'w', **meta) as dst:
            dst.write(z_pred, 1)

        logger.info(f"Spline interpolation -> {output_raster}")
        return output_raster

    except Exception as e:
        logger.error(f"Spline interpolation failed: {e}")
        raise


# ==============================================================================
# Variogram computation
# ==============================================================================

def compute_variogram(
    points_shp: str,
    value_field: str,
    nlags: int = 15
) -> Dict:
    """
    Compute an empirical variogram from point data.

    Args:
        points_shp: Path to input point shapefile.
        value_field: Attribute field containing sample values.
        nlags: Number of lag bins.

    Returns:
        Dict with keys: 'lags', 'semivariance', 'counts', 'sill', 'nugget',
        'range'.
    """
    try:
        import geopandas as gpd

        gdf = gpd.read_file(points_shp)

        if value_field not in gdf.columns:
            raise ValueError(f"Field '{value_field}' not found")

        coords = np.array([(p.x, p.y) for p in gdf.geometry.centroid])
        values = gdf[value_field].values.astype(float)
        n = len(values)

        # Compute pairwise distances and squared differences
        distances = []
        sq_diffs = []

        for i in range(n):
            for j in range(i + 1, n):
                d = np.sqrt(
                    (coords[i, 0] - coords[j, 0]) ** 2
                    + (coords[i, 1] - coords[j, 1]) ** 2
                )
                distances.append(d)
                sq_diffs.append((values[i] - values[j]) ** 2)

        distances = np.array(distances)
        sq_diffs = np.array(sq_diffs)

        # Bin into lags
        max_dist = distances.max()
        bins = np.linspace(0, max_dist, nlags + 1)
        bin_centres = (bins[:-1] + bins[1:]) / 2.0

        semivariance = np.zeros(nlags)
        counts = np.zeros(nlags, dtype=int)

        for k in range(nlags):
            mask = (distances >= bins[k]) & (distances < bins[k + 1])
            if mask.any():
                semivariance[k] = np.mean(sq_diffs[mask]) / 2.0
                counts[k] = int(mask.sum())

        # Simple variogram model parameters
        sill = float(np.var(values))
        nugget = float(semivariance[0]) if counts[0] > 0 else 0.0
        # Range: first lag where semivariance >= 95% of sill
        threshold = 0.95 * sill
        range_val = float(bin_centres[-1])
        for k in range(nlags):
            if semivariance[k] >= threshold:
                range_val = float(bin_centres[k])
                break

        result = {
            'lags': bin_centres.tolist(),
            'semivariance': semivariance.tolist(),
            'counts': counts.tolist(),
            'sill': sill,
            'nugget': nugget,
            'range': range_val,
        }

        logger.info(
            f"Variogram: sill={sill:.4f}, nugget={nugget:.4f}, range={range_val:.4f}"
        )
        return result

    except Exception as e:
        logger.error(f"Variogram computation failed: {e}")
        raise

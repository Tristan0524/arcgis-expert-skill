#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Terrain and hydrological analysis tools for DEM processing.

Provides:
- Slope calculation (degree or percent)
- Aspect calculation
- Hillshade generation
- Contour line extraction
- Flow direction (using pysheds)
- Flow accumulation
- Watershed delineation
"""

import os
import logging
from typing import Optional, Tuple, Union

import numpy as np

logger = logging.getLogger(__name__)


# ==============================================================================
# Slope calculation
# ==============================================================================

def calculate_slope(
    dem_path: str,
    output_path: str,
    unit: str = 'degree'
) -> str:
    """
    Calculate slope from a DEM raster.

    Args:
        dem_path: Input DEM raster file path.
        output_path: Output slope raster file path.
        unit: Slope unit — 'degree' or 'percent'.

    Returns:
        Output file path.
    """
    try:
        import rasterio

        with rasterio.open(dem_path) as src:
            dem = src.read(1).astype(np.float64)
            meta = src.meta.copy()
            transform = src.transform

        # Cell size
        dx = abs(transform.a)
        dy = abs(transform.e)

        # Compute gradients
        dy_arr, dx_arr = np.gradient(dem, dy, dx)

        slope_rad = np.arctan(np.sqrt(dx_arr ** 2 + dy_arr ** 2))

        if unit == 'percent':
            slope = np.tan(slope_rad) * 100.0
        else:
            slope = np.degrees(slope_rad)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(slope, 1)

        logger.info(f"Slope ({unit}) -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Calculate slope failed: {e}")
        raise


# ==============================================================================
# Aspect calculation
# ==============================================================================

def calculate_aspect(
    dem_path: str,
    output_path: str
) -> str:
    """
    Calculate aspect (compass direction of slope) from a DEM raster.

    Aspect values range from 0 to 360 degrees, measured clockwise from north.
    Flat areas are assigned -1.

    Args:
        dem_path: Input DEM raster file path.
        output_path: Output aspect raster file path.

    Returns:
        Output file path.
    """
    try:
        import rasterio

        with rasterio.open(dem_path) as src:
            dem = src.read(1).astype(np.float64)
            meta = src.meta.copy()
            transform = src.transform

        dx = abs(transform.a)
        dy = abs(transform.e)

        dy_arr, dx_arr = np.gradient(dem, dy, dx)

        # Aspect: clockwise from north
        aspect_rad = np.arctan2(-dx_arr, dy_arr)
        aspect = np.degrees(aspect_rad)
        aspect = np.mod(aspect, 360.0)

        # Mark flat areas
        slope_mag = np.sqrt(dx_arr ** 2 + dy_arr ** 2)
        aspect[slope_mag < 1e-10] = -1

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(aspect, 1)

        logger.info(f"Aspect -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Calculate aspect failed: {e}")
        raise


# ==============================================================================
# Hillshade
# ==============================================================================

def calculate_hillshade(
    dem_path: str,
    output_path: str,
    azimuth: float = 315,
    altitude: float = 45
) -> str:
    """
    Generate a hillshade (shaded relief) raster from a DEM.

    Args:
        dem_path: Input DEM raster file path.
        output_path: Output hillshade raster file path.
        azimuth: Sun azimuth angle in degrees (0-360, clockwise from north).
        altitude: Sun altitude angle in degrees (0-90).

    Returns:
        Output file path.
    """
    try:
        import rasterio

        with rasterio.open(dem_path) as src:
            dem = src.read(1).astype(np.float64)
            meta = src.meta.copy()
            transform = src.transform

        dx = abs(transform.a)
        dy = abs(transform.e)

        dy_arr, dx_arr = np.gradient(dem, dy, dx)

        # Convert sun position to radians
        azimuth_rad = np.radians(360.0 - azimuth + 90.0)
        altitude_rad = np.radians(altitude)

        # Slope and aspect
        slope = np.arctan(np.sqrt(dx_arr ** 2 + dy_arr ** 2))
        aspect = np.arctan2(-dx_arr, dy_arr)

        # Hillshade formula
        hillshade = (
            np.sin(altitude_rad) * np.cos(slope)
            + np.cos(altitude_rad) * np.sin(slope) * np.cos(azimuth_rad - aspect)
        )

        # Scale to 0-255
        hillshade = np.clip(hillshade * 255, 0, 255).astype(np.uint8)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='uint8', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(hillshade, 1)

        logger.info(f"Hillshade -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Calculate hillshade failed: {e}")
        raise


# ==============================================================================
# Contour generation
# ==============================================================================

def generate_contours(
    dem_path: str,
    output_shp: str,
    interval: float = 10
) -> str:
    """
    Extract contour lines from a DEM raster.

    Args:
        dem_path: Input DEM raster file path.
        output_shp: Output contour shapefile path.
        interval: Contour interval in elevation units.

    Returns:
        Output shapefile path.
    """
    try:
        import rasterio
        import geopandas as gpd
        from shapely.geometry import LineString, MultiLineString

        with rasterio.open(dem_path) as src:
            dem = src.read(1).astype(np.float64)
            transform = src.transform
            crs = src.crs

        # Determine contour levels
        valid = dem[~np.isnan(dem)]
        if len(valid) == 0:
            raise ValueError("DEM contains no valid values")

        min_elev = float(np.floor(valid.min() / interval) * interval)
        max_elev = float(np.ceil(valid.max() / interval) * interval)
        levels = np.arange(min_elev, max_elev + interval, interval)

        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        cs = ax.contour(dem, levels=levels, transform=transform)
        plt.close(fig)

        records = []
        for i, collection in enumerate(cs.collections):
            elev = levels[i] if i < len(levels) else 0
            for path in collection.get_paths():
                if len(path.vertices) >= 2:
                    coords = []
                    for vx, vy in path.vertices:
                        # Convert pixel coords to map coords
                        mx, my = transform * (vx, vy)
                        coords.append((mx, my))
                    if len(coords) >= 2:
                        records.append({
                            'ELEVATION': elev,
                            'geometry': LineString(coords),
                        })

        gdf = gpd.GeoDataFrame(records, crs=crs)

        out_dir = os.path.dirname(output_shp)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_shp, driver='ESRI Shapefile')

        logger.info(f"Contours: {len(gdf)} lines, interval={interval} -> {output_shp}")
        return output_shp

    except Exception as e:
        logger.error(f"Generate contours failed: {e}")
        raise


# ==============================================================================
# Flow direction (pysheds)
# ==============================================================================

def flow_direction(
    dem_path: str,
    output_path: str
) -> str:
    """
    Compute flow direction grid from a DEM using pysheds.

    Args:
        dem_path: Input DEM raster file path.
        output_path: Output flow direction raster path.

    Returns:
        Output file path.
    """
    try:
        from pysheds.grid import Grid

        grid = Grid.from_raster(dem_path)
        dem = grid.read_raster(dem_path)

        # Pit filling
        inflated_dem = grid.fill_pits(dem)
        flooded_dem = grid.fill_depressions(inflated_dem)
        resolved_dem = grid.resolve_flats(flooded_dem)

        # Compute flow direction (D8)
        fdir = grid.flowdir(resolved_dem)

        # Write output
        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        grid.to_raster(fdir, output_path)

        logger.info(f"Flow direction -> {output_path}")
        return output_path

    except ImportError:
        logger.error("pysheds is required for flow direction analysis")
        raise
    except Exception as e:
        logger.error(f"Flow direction failed: {e}")
        raise


# ==============================================================================
# Flow accumulation
# ==============================================================================

def flow_accumulation(
    flow_dir_path: str,
    output_path: str
) -> str:
    """
    Compute flow accumulation grid from a flow direction raster.

    Args:
        flow_dir_path: Input flow direction raster path (from flow_direction()).
        output_path: Output flow accumulation raster path.

    Returns:
        Output file path.
    """
    try:
        from pysheds.grid import Grid

        grid = Grid.from_raster(flow_dir_path)
        fdir = grid.read_raster(flow_dir_path)

        acc = grid.accumulation(fdir)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        grid.to_raster(acc, output_path)

        logger.info(f"Flow accumulation -> {output_path}")
        return output_path

    except ImportError:
        logger.error("pysheds is required for flow accumulation analysis")
        raise
    except Exception as e:
        logger.error(f"Flow accumulation failed: {e}")
        raise


# ==============================================================================
# Watershed delineation
# ==============================================================================

def delineate_watershed(
    flow_dir_path: str,
    pour_point: Tuple[float, float],
    output_shp: str
) -> str:
    """
    Delineate a watershed from a flow direction grid and pour point.

    Args:
        flow_dir_path: Input flow direction raster path.
        pour_point: (x, y) coordinates of the watershed outlet in map CRS.
        output_shp: Output watershed polygon shapefile path.

    Returns:
        Output shapefile path.
    """
    try:
        import geopandas as gpd
        from pysheds.grid import Grid
        from shapely.geometry import MultiPolygon

        grid = Grid.from_raster(flow_dir_path)
        fdir = grid.read_raster(flow_dir_path)

        # Snap pour point to flow accumulation (optional, improves accuracy)
        x, y = pour_point

        # Delineate catchment
        catch = grid.catchment(x=x, y=y, fdir=fdir, xytype='coordinate')

        # Convert catchment grid to polygon
        # Catchment is a boolean mask
        shapes_list = []
        try:
            import rasterio
            from rasterio.features import shapes as rio_shapes
            from rasterio.transform import from_bounds

            catch_array = np.array(catch, dtype=np.uint8)
            height, width = catch_array.shape

            # Build transform from grid
            bounds = grid.viewfinder.bbox
            transform = from_bounds(
                bounds[0], bounds[1], bounds[2], bounds[3], width, height
            )

            for geom, value in rio_shapes(catch_array, transform=transform):
                if value == 1:
                    from shapely.geometry import shape as shapely_shape
                    shapes_list.append(shapely_shape(geom))

            if shapes_list:
                merged = MultiPolygon(shapes_list) if len(shapes_list) > 1 else shapes_list[0]
                gdf = gpd.GeoDataFrame(
                    [{'WATERSHED': 1, 'geometry': merged}],
                    crs=grid.crs or 'EPSG:4326'
                )

                out_dir = os.path.dirname(output_shp)
                if out_dir:
                    os.makedirs(out_dir, exist_ok=True)

                gdf.to_file(output_shp, driver='ESRI Shapefile')

                logger.info(f"Watershed delineated -> {output_shp}")
                return output_shp
            else:
                raise ValueError("No watershed polygons generated")

        except ImportError:
            logger.error("rasterio is required for watershed polygonization")
            raise

    except ImportError:
        logger.error("pysheds is required for watershed delineation")
        raise
    except Exception as e:
        logger.error(f"Watershed delineation failed: {e}")
        raise

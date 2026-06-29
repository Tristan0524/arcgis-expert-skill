#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Raster analysis tools for geospatial processing.

Provides:
- Map algebra / raster calculator
- Zonal statistics
- Raster reclassification
- Euclidean distance raster
- Raster mosaicking
- Raster-vector conversion (raster-to-polygon, polygon-to-raster)
- Focal (neighbourhood) statistics
- Conditional raster evaluation
"""

import os
import logging
from typing import Dict, List, Optional, Union

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ==============================================================================
# Raster calculator (map algebra)
# ==============================================================================

def raster_calculator(
    raster_paths: List[str],
    expression: str,
    output_path: str
) -> str:
    """
    Apply a map-algebra expression across multiple rasters.

    The expression should reference rasters by variable names like
    'r1', 'r2', etc., corresponding to raster_paths indices.

    Args:
        raster_paths: List of input raster file paths.
        expression: Algebra expression, e.g. '(r1 + r2) / 2'.
        output_path: Output raster file path.

    Returns:
        Output file path on success.
    """
    try:
        import rasterio

        # Read all rasters into arrays
        arrays = {}
        ref_meta = None
        for i, path in enumerate(raster_paths):
            with rasterio.open(path) as src:
                data = src.read(1).astype(np.float64)
                arrays[f'r{i + 1}'] = data
                if ref_meta is None:
                    ref_meta = src.meta.copy()

        # Build namespace with numpy and raster arrays
        namespace = {'np': np, 'numpy': np}
        namespace.update(arrays)

        # Evaluate expression
        result = eval(expression, {"__builtins__": {}}, namespace)

        # Write output
        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        ref_meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **ref_meta) as dst:
            dst.write(result, 1)

        logger.info(f"Raster calculator: wrote {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Raster calculator failed: {e}")
        raise


# ==============================================================================
# Zonal statistics
# ==============================================================================

def zonal_statistics(
    zonal_shp: str,
    raster_path: str,
    stats: Optional[List[str]] = None
) -> pd.DataFrame:
    """
    Compute statistics for raster values within each zone polygon.

    Args:
        zonal_shp: Path to the zone polygon shapefile.
        raster_path: Path to the input raster.
        stats: List of statistics to compute, e.g. ['mean', 'sum', 'std'].
               Defaults to ['min', 'max', 'mean', 'std', 'count'].

    Returns:
        DataFrame with one row per zone and a column per statistic.
    """
    try:
        import geopandas as gpd

        # Lazy import for optional dependency
        try:
            from rasterstats import zonal_stats
        except ImportError:
            logger.warning(
                "rasterstats not installed; falling back to manual zonal stats"
            )
            return _zonal_stats_manual(zonal_shp, raster_path, stats)

        if stats is None:
            stats = ['min', 'max', 'mean', 'std', 'count']

        zonal_gdf = gpd.read_file(zonal_shp)
        results = zonal_stats(
            zonal_gdf,
            raster_path,
            stats=stats,
            all_touched=True
        )

        df = pd.DataFrame(results)
        # Merge with original attributes
        for col in zonal_gdf.columns:
            if col != 'geometry':
                df[col] = zonal_gdf[col].values[:len(df)]

        logger.info(f"Zonal statistics: {len(df)} zones, stats={stats}")
        return df

    except Exception as e:
        logger.error(f"Zonal statistics failed: {e}")
        return pd.DataFrame()


def _zonal_stats_manual(
    zonal_shp: str,
    raster_path: str,
    stats: Optional[List[str]]
) -> pd.DataFrame:
    """Fallback zonal statistics without rasterstats dependency."""
    import rasterio
    import geopandas as gpd
    from rasterio.mask import mask

    if stats is None:
        stats = ['min', 'max', 'mean', 'std', 'count']

    zonal_gdf = gpd.read_file(zonal_shp)
    records = []

    with rasterio.open(raster_path) as src:
        for _, row in zonal_gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                records.append({s: np.nan for s in stats})
                continue
            try:
                out_image, _ = mask(src, [geom], crop=True, nodata=np.nan)
                values = out_image[0][~np.isnan(out_image[0])]
            except Exception:
                values = np.array([])

            record = {}
            for s in stats:
                if len(values) == 0:
                    record[s] = np.nan
                elif s == 'min':
                    record[s] = float(np.min(values))
                elif s == 'max':
                    record[s] = float(np.max(values))
                elif s == 'mean':
                    record[s] = float(np.mean(values))
                elif s == 'std':
                    record[s] = float(np.std(values))
                elif s == 'count':
                    record[s] = int(len(values))
                elif s == 'sum':
                    record[s] = float(np.sum(values))
                else:
                    record[s] = np.nan
            records.append(record)

    df = pd.DataFrame(records)
    for col in zonal_gdf.columns:
        if col != 'geometry':
            df[col] = zonal_gdf[col].values[:len(df)]
    return df


# ==============================================================================
# Reclassify raster
# ==============================================================================

def reclassify_raster(
    raster_path: str,
    class_table: Dict,
    output_path: str
) -> str:
    """
    Reclassify raster values according to a class table.

    Args:
        raster_path: Input raster file path.
        class_table: Mapping of {old_value: new_value} or
                     {(low, high): new_value} ranges.
        output_path: Output raster file path.

    Returns:
        Output file path.
    """
    try:
        import rasterio

        with rasterio.open(raster_path) as src:
            data = src.read(1)
            meta = src.meta.copy()

        result = np.full_like(data, fill_value=-9999, dtype=np.float64)

        for key, new_val in class_table.items():
            if isinstance(key, tuple) and len(key) == 2:
                low, high = key
                mask = (data >= low) & (data < high)
            else:
                mask = (data == key)
            result[mask] = new_val

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', nodata=-9999)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(result, 1)

        logger.info(f"Reclassified raster -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Reclassify raster failed: {e}")
        raise


# ==============================================================================
# Euclidean distance raster
# ==============================================================================

def euclidean_distance_raster(
    source_shp: str,
    template_raster: str,
    output_path: str
) -> str:
    """
    Generate a Euclidean distance raster from source features.

    Each cell receives the straight-line distance to the nearest source feature.

    Args:
        source_shp: Path to source features shapefile.
        template_raster: Path to template raster defining the output grid.
        output_path: Output raster file path.

    Returns:
        Output file path.
    """
    try:
        import rasterio
        import geopandas as gpd
        from rasterio.features import geometry_mask
        from scipy.ndimage import distance_transform_edt

        source_gdf = gpd.read_file(source_shp)

        with rasterio.open(template_raster) as src:
            meta = src.meta.copy()
            transform = src.transform
            width = src.width
            height = src.height

        # Rasterize source features as a mask
        geoms = source_gdf.geometry.values
        source_mask = geometry_mask(
            geoms, out_shape=(height, width), transform=transform, invert=True
        )

        # Compute Euclidean distance transform
        distance = distance_transform_edt(~source_mask)

        # Convert pixel distances to map units
        pixel_size = abs(transform.a)
        distance_map = distance * pixel_size

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(distance_map, 1)

        logger.info(f"Euclidean distance raster -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Euclidean distance raster failed: {e}")
        raise


# ==============================================================================
# Mosaic rasters
# ==============================================================================

def mosaic_rasters(
    raster_paths: List[str],
    output_path: str,
    method: str = 'first'
) -> str:
    """
    Mosaic multiple rasters into a single output raster.

    Args:
        raster_paths: List of input raster paths.
        output_path: Output mosaic raster path.
        method: Mosaic method — 'first' (first on top), 'last', 'mean',
                'min', 'max'.

    Returns:
        Output file path.
    """
    try:
        import rasterio
        from rasterio.merge import merge

        # Open all source datasets
        datasets = [rasterio.open(p) for p in raster_paths]

        try:
            mosaic_data, mosaic_transform = merge(
                datasets, method=method if method != 'first' else 'first'
            )

            out_dir = os.path.dirname(output_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)

            profile = datasets[0].profile.copy()
            profile.update(
                height=mosaic_data.shape[1],
                width=mosaic_data.shape[2],
                transform=mosaic_transform,
            )

            with rasterio.open(output_path, 'w', **profile) as dst:
                dst.write(mosaic_data)

        finally:
            for ds in datasets:
                ds.close()

        logger.info(f"Mosaicked {len(raster_paths)} rasters -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Mosaic rasters failed: {e}")
        raise


# ==============================================================================
# Raster to polygon
# ==============================================================================

def raster_to_polygon(
    raster_path: str,
    output_shp: str,
    field_name: str = 'VALUE'
) -> str:
    """
    Convert a raster to polygon features (vectorization).

    Args:
        raster_path: Input raster file path.
        output_shp: Output shapefile path.
        field_name: Attribute field name for the raster values.

    Returns:
        Output shapefile path.
    """
    try:
        import rasterio
        import geopandas as gpd
        from rasterio.features import shapes
        from shapely.geometry import shape as shapely_shape

        with rasterio.open(raster_path) as src:
            data = src.read(1)
            transform = src.transform
            crs = src.crs

        # Extract polygon shapes
        results = []
        for geom, value in shapes(data, transform=transform):
            results.append({
                'geometry': shapely_shape(geom),
                field_name: value,
            })

        gdf = gpd.GeoDataFrame(results, crs=crs)

        out_dir = os.path.dirname(output_shp)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_shp, driver='ESRI Shapefile')

        logger.info(f"Raster to polygon: {len(gdf)} features -> {output_shp}")
        return output_shp

    except Exception as e:
        logger.error(f"Raster to polygon failed: {e}")
        raise


# ==============================================================================
# Polygon to raster
# ==============================================================================

def polygon_to_raster(
    shp_path: str,
    value_field: str,
    template_raster: str,
    output_path: str
) -> str:
    """
    Rasterize polygon features using a template raster grid.

    Args:
        shp_path: Input shapefile path.
        value_field: Attribute field to burn into raster.
        template_raster: Template raster defining the output grid.
        output_path: Output raster file path.

    Returns:
        Output file path.
    """
    try:
        import rasterio
        import geopandas as gpd
        from rasterio.features import rasterize

        gdf = gpd.read_file(shp_path)

        with rasterio.open(template_raster) as src:
            meta = src.meta.copy()
            transform = src.transform
            width = src.width
            height = src.height

        # Build (geometry, value) pairs
        shapes_values = [
            (row.geometry, row[value_field])
            for _, row in gdf.iterrows()
            if row.geometry is not None and not row.geometry.is_empty
        ]

        burned = rasterize(
            shapes_values,
            out_shape=(height, width),
            transform=transform,
            fill=0,
            dtype='float64',
        )

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(burned, 1)

        logger.info(f"Polygon to raster: {len(shapes_values)} features -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Polygon to raster failed: {e}")
        raise


# ==============================================================================
# Focal (neighbourhood) statistics
# ==============================================================================

def focal_statistics(
    raster_path: str,
    output_path: str,
    window_size: int = 3,
    stat: str = 'mean'
) -> str:
    """
    Compute focal (neighbourhood) statistics on a raster.

    Args:
        raster_path: Input raster file path.
        output_path: Output raster file path.
        window_size: Neighbourhood window size (must be odd).
        stat: Statistic to compute — 'mean', 'max', 'min', 'std', 'median'.

    Returns:
        Output file path.
    """
    try:
        import rasterio
        from scipy.ndimage import generic_filter

        with rasterio.open(raster_path) as src:
            data = src.read(1).astype(np.float64)
            meta = src.meta.copy()

        # Select filter function
        filter_funcs = {
            'mean': np.nanmean,
            'max': np.nanmax,
            'min': np.nanmin,
            'std': np.nanstd,
            'median': np.nanmedian,
        }
        func = filter_funcs.get(stat, np.nanmean)

        # Ensure window size is odd
        if window_size % 2 == 0:
            window_size += 1

        result = generic_filter(data, func, size=window_size, mode='constant', cval=np.nan)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(result, 1)

        logger.info(f"Focal statistics ({stat}, window={window_size}) -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Focal statistics failed: {e}")
        raise


# ==============================================================================
# Conditional raster
# ==============================================================================

def conditional_raster(
    raster_path: str,
    condition: str,
    true_value: Union[int, float],
    false_value: Union[int, float],
    output_path: str
) -> str:
    """
    Apply a conditional expression to a raster.

    Args:
        raster_path: Input raster file path.
        condition: Condition expression using 'r' as the raster variable,
                   e.g. 'r > 100', 'r >= 0 and r < 50'.
        true_value: Value to assign where condition is True.
        false_value: Value to assign where condition is False.
        output_path: Output raster file path.

    Returns:
        Output file path.
    """
    try:
        import rasterio

        with rasterio.open(raster_path) as src:
            data = src.read(1).astype(np.float64)
            meta = src.meta.copy()

        # Evaluate condition
        namespace = {'r': data, 'np': np, 'numpy': np}
        cond_result = eval(condition, {"__builtins__": {}}, namespace)

        result = np.where(cond_result, true_value, false_value).astype(np.float64)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        meta.update(dtype='float64', count=1)
        with rasterio.open(output_path, 'w', **meta) as dst:
            dst.write(result, 1)

        logger.info(f"Conditional raster -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Conditional raster failed: {e}")
        raise

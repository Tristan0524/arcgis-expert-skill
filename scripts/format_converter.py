#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Geospatial format conversion tools.

Provides:
- Shapefile <-> GeoJSON
- Shapefile <-> GeoPackage
- CSV <-> spatial data
- Shapefile -> KML
- Batch conversion
- GeoDatabase reading
"""

import os
import logging
from pathlib import Path
from typing import List, Optional, Union

import geopandas as gpd
import pandas as pd

logger = logging.getLogger(__name__)


# ==============================================================================
# Shapefile -> GeoJSON
# ==============================================================================

def shp_to_geojson(
    shp_path: str,
    output_path: str
) -> str:
    """
    Convert a Shapefile to GeoJSON format.

    Args:
        shp_path: Input shapefile path.
        output_path: Output GeoJSON file path.

    Returns:
        Output file path.
    """
    try:
        gdf = gpd.read_file(shp_path)

        # Ensure EPSG:4326 for GeoJSON compatibility
        if gdf.crs and str(gdf.crs) != 'EPSG:4326':
            gdf = gdf.to_crs(epsg=4326)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_path, driver='GeoJSON')

        logger.info(f"Converted {shp_path} -> {output_path} ({len(gdf)} features)")
        return output_path

    except Exception as e:
        logger.error(f"SHP to GeoJSON failed: {e}")
        raise


# ==============================================================================
# GeoJSON -> Shapefile
# ==============================================================================

def geojson_to_shp(
    geojson_path: str,
    output_path: str
) -> str:
    """
    Convert a GeoJSON file to Shapefile format.

    Args:
        geojson_path: Input GeoJSON file path.
        output_path: Output shapefile path.

    Returns:
        Output file path.
    """
    try:
        gdf = gpd.read_file(geojson_path)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_path, driver='ESRI Shapefile', encoding='utf-8')

        logger.info(f"Converted {geojson_path} -> {output_path} ({len(gdf)} features)")
        return output_path

    except Exception as e:
        logger.error(f"GeoJSON to SHP failed: {e}")
        raise


# ==============================================================================
# Shapefile -> GeoPackage
# ==============================================================================

def shp_to_geopackage(
    shp_path: str,
    gpkg_path: str,
    layer_name: Optional[str] = None
) -> str:
    """
    Convert a Shapefile to GeoPackage format.

    Args:
        shp_path: Input shapefile path.
        gpkg_path: Output GeoPackage file path.
        layer_name: Layer name inside the GeoPackage. Defaults to the
                    shapefile stem.

    Returns:
        Output file path.
    """
    try:
        gdf = gpd.read_file(shp_path)

        if layer_name is None:
            layer_name = Path(shp_path).stem

        out_dir = os.path.dirname(gpkg_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(gpkg_path, driver='GPKG', layer=layer_name)

        logger.info(f"Converted {shp_path} -> {gpkg_path}:{layer_name}")
        return gpkg_path

    except Exception as e:
        logger.error(f"SHP to GeoPackage failed: {e}")
        raise


# ==============================================================================
# GeoPackage -> Shapefile
# ==============================================================================

def geopackage_to_shp(
    gpkg_path: str,
    layer_name: str,
    output_shp: str
) -> str:
    """
    Extract a layer from a GeoPackage and save as Shapefile.

    Args:
        gpkg_path: Input GeoPackage path.
        layer_name: Layer name to extract.
        output_shp: Output shapefile path.

    Returns:
        Output file path.
    """
    try:
        gdf = gpd.read_file(gpkg_path, layer=layer_name)

        out_dir = os.path.dirname(output_shp)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_shp, driver='ESRI Shapefile', encoding='utf-8')

        logger.info(f"Converted {gpkg_path}:{layer_name} -> {output_shp}")
        return output_shp

    except Exception as e:
        logger.error(f"GeoPackage to SHP failed: {e}")
        raise


# ==============================================================================
# CSV -> spatial data
# ==============================================================================

def csv_to_spatial(
    csv_path: str,
    x_field: str,
    y_field: str,
    crs: Union[str, int],
    output_shp: str
) -> str:
    """
    Convert a CSV file with X/Y coordinates to a spatial Shapefile.

    Args:
        csv_path: Input CSV file path.
        x_field: Column name for X (longitude) coordinates.
        y_field: Column name for Y (latitude) coordinates.
        crs: Coordinate reference system (e.g. 'EPSG:4326' or 4326).
        output_shp: Output shapefile path.

    Returns:
        Output file path.
    """
    try:
        from shapely.geometry import Point

        df = pd.read_csv(csv_path)

        if x_field not in df.columns:
            raise ValueError(f"Field '{x_field}' not found in CSV")
        if y_field not in df.columns:
            raise ValueError(f"Field '{y_field}' not found in CSV")

        geometry = [
            Point(x, y)
            for x, y in zip(df[x_field].astype(float), df[y_field].astype(float))
        ]

        gdf = gpd.GeoDataFrame(df, geometry=geometry, crs=crs)

        out_dir = os.path.dirname(output_shp)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_shp, driver='ESRI Shapefile', encoding='utf-8')

        logger.info(f"CSV to spatial: {len(gdf)} points -> {output_shp}")
        return output_shp

    except Exception as e:
        logger.error(f"CSV to spatial failed: {e}")
        raise


# ==============================================================================
# Spatial data -> CSV
# ==============================================================================

def spatial_to_csv(
    gdf: gpd.GeoDataFrame,
    output_csv: str,
    include_wkt: bool = True
) -> str:
    """
    Export a GeoDataFrame to CSV, optionally including geometry as WKT.

    Args:
        gdf: Input GeoDataFrame.
        output_csv: Output CSV file path.
        include_wkt: If True, include a 'WKT' column with geometry as WKT text.

    Returns:
        Output file path.
    """
    try:
        df = gdf.copy()

        if include_wkt:
            df['WKT'] = df.geometry.apply(
                lambda g: g.wkt if g is not None and not g.is_empty else ''
            )

        # Drop geometry column for CSV output
        df = df.drop(columns=['geometry'], errors='ignore')

        out_dir = os.path.dirname(output_csv)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        df.to_csv(output_csv, index=False, encoding='utf-8-sig')

        logger.info(f"Spatial to CSV: {len(df)} records -> {output_csv}")
        return output_csv

    except Exception as e:
        logger.error(f"Spatial to CSV failed: {e}")
        raise


# ==============================================================================
# Shapefile -> KML
# ==============================================================================

def shp_to_kml(
    shp_path: str,
    output_kml: str
) -> str:
    """
    Convert a Shapefile to KML format.

    Args:
        shp_path: Input shapefile path.
        output_kml: Output KML file path.

    Returns:
        Output file path.
    """
    try:
        import fiona
        fiona.drvsupport.supported_drivers['KML'] = 'rw'
        fiona.drvsupport.supported_drivers['LIBKML'] = 'rw'

        gdf = gpd.read_file(shp_path)

        # KML requires EPSG:4326
        if gdf.crs and str(gdf.crs) != 'EPSG:4326':
            gdf = gdf.to_crs(epsg=4326)

        out_dir = os.path.dirname(output_kml)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_kml, driver='KML')

        logger.info(f"Converted {shp_path} -> {output_kml}")
        return output_kml

    except Exception as e:
        logger.error(f"SHP to KML failed: {e}")
        raise


# ==============================================================================
# Batch conversion
# ==============================================================================

def batch_convert(
    input_dir: str,
    output_dir: str,
    target_format: str = 'geojson'
) -> List[str]:
    """
    Batch-convert all Shapefiles in a directory to a target format.

    Args:
        input_dir: Directory containing input shapefiles.
        output_dir: Output directory.
        target_format: Target format — 'geojson', 'gpkg', 'kml'.

    Returns:
        List of output file paths.
    """
    try:
        os.makedirs(output_dir, exist_ok=True)
        output_files = []

        shp_files = list(Path(input_dir).glob('*.shp'))
        if not shp_files:
            logger.warning(f"No shapefiles found in {input_dir}")
            return []

        format_ext = {
            'geojson': '.geojson',
            'gpkg': '.gpkg',
            'kml': '.kml',
        }
        ext = format_ext.get(target_format, '.geojson')

        for shp in shp_files:
            stem = shp.stem
            out_path = os.path.join(output_dir, stem + ext)

            try:
                if target_format == 'geojson':
                    shp_to_geojson(str(shp), out_path)
                elif target_format == 'gpkg':
                    shp_to_geopackage(str(shp), out_path, layer_name=stem)
                elif target_format == 'kml':
                    shp_to_kml(str(shp), out_path)
                else:
                    logger.warning(f"Unsupported target format: {target_format}")
                    continue
                output_files.append(out_path)
            except Exception as e:
                logger.warning(f"Failed to convert {shp}: {e}")
                continue

        logger.info(
            f"Batch conversion: {len(output_files)}/{len(shp_files)} files "
            f"converted to {target_format}"
        )
        return output_files

    except Exception as e:
        logger.error(f"Batch conversion failed: {e}")
        return []


# ==============================================================================
# Read GeoDatabase
# ==============================================================================

def read_gdb(
    gdb_path: str,
    layer_name: str
) -> gpd.GeoDataFrame:
    """
    Read a feature class from an Esri File GeoDatabase (.gdb).

    Args:
        gdb_path: Path to the .gdb directory.
        layer_name: Feature class name to read.

    Returns:
        GeoDataFrame with the requested layer data.
    """
    try:
        gdf = gpd.read_file(gdb_path, layer=layer_name, driver='OpenFileGDB')

        logger.info(
            f"Read GDB layer '{layer_name}': {len(gdf)} features from {gdb_path}"
        )
        return gdf

    except Exception as e:
        logger.error(f"Read GDB failed: {e}")
        raise

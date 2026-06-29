#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shapefile I/O utilities with multi-encoding support and chunked reading.

Provides:
- Multi-encoding Shapefile reader (utf-8 -> gb18030 -> gbk -> cp936)
- Safe Shapefile writer with field truncation and attribute sanitization
- Fiona-based chunked reader for large datasets (500K+ records)
- CRS .prj file copy utility
"""

import os
import logging
import shutil
from pathlib import Path
from typing import Iterator, Optional

import geopandas as gpd
import fiona
from shapely.geometry import shape

from .field_utils import safe_string_value, safe_rename_columns, sanitize_attributes

logger = logging.getLogger(__name__)

# Encodings to try in order of preference
_ENCODING_FALLBACK = ['utf-8', 'gb18030', 'gbk', 'cp936']


# ==============================================================================
# Multi-encoding Shapefile reader
# ==============================================================================

def read_shapefile_multi_encoding(
    shp_path: str,
    logger_inst: Optional[logging.Logger] = None
) -> Optional[gpd.GeoDataFrame]:
    """
    Read a Shapefile with automatic encoding fallback.
    Tries utf-8 -> gb18030 -> gbk -> cp936 to handle Chinese attribute fields.

    Uses PyShp (shapefile) for encoding-resilient reading, then constructs a
    GeoDataFrame with sanitized attribute values and CRS from the .prj file.

    Args:
        shp_path: Path to the .shp file.
        logger_inst: Optional logger for debug output.

    Returns:
        GeoDataFrame on success, or None on failure.
    """
    log = logger_inst or logger

    # Try geopandas first (fast path)
    for enc in _ENCODING_FALLBACK:
        try:
            gdf = gpd.read_file(shp_path, encoding=enc)
            if not gdf.empty:
                log.debug(f"Read {shp_path} with encoding={enc}, {len(gdf)} features")
                return gdf
        except Exception:
            continue

    # Fallback: use pyshp for more tolerant reading
    try:
        import shapefile as pyshp_shapefile
    except ImportError:
        log.error("pyshp (shapefile) package not installed; cannot use fallback reader")
        return None

    sf = None
    for enc in _ENCODING_FALLBACK:
        try:
            sf = pyshp_shapefile.Reader(shp_path, encoding=enc)
            if len(sf.records()) > 0:
                sf.record(0)  # test first record
            break
        except Exception:
            continue

    if sf is None:
        log.error(f"Cannot read file with any encoding: {shp_path}")
        return None

    fields = [x[0] for x in sf.fields][1:]  # skip DeletionFlag
    geometries = []
    attributes = []

    for i in range(len(sf.shapes())):
        try:
            shape_record = sf.shape(i)
            if shape_record.shapeType == 0:  # Null geometry
                continue
            geom = shape(shape_record.__geo_interface__)

            try:
                record = sf.record(i)
                attr_dict = {}
                for j, field in enumerate(fields):
                    if j < len(record):
                        attr_dict[field] = safe_string_value(record[j])
            except Exception:
                attr_dict = {field: "" for field in fields}

            geometries.append(geom)
            attributes.append(attr_dict)
        except Exception:
            continue

    if not geometries:
        log.warning(f"No valid geometries found in: {shp_path}")
        return None

    gdf = gpd.GeoDataFrame(attributes)
    gdf['geometry'] = geometries
    gdf = gdf.set_geometry('geometry')

    # Restore CRS from .prj file
    prj_path = os.path.splitext(shp_path)[0] + '.prj'
    if os.path.exists(prj_path):
        try:
            with open(prj_path, 'r', encoding='utf-8', errors='ignore') as f:
                prj_txt = f.read()
            gdf.set_crs(prj_txt, allow_override=True, inplace=True)
        except Exception:
            pass

    log.debug(f"PyShp fallback read {shp_path}: {len(gdf)} features")
    return gdf


# ==============================================================================
# Safe Shapefile writer
# ==============================================================================

def write_shapefile_safe(
    gdf: gpd.GeoDataFrame,
    output_path: str,
    encoding: str = 'utf-8',
    logger_inst: Optional[logging.Logger] = None
) -> bool:
    """
    Sanitize attributes, truncate field names, and write a Shapefile safely.

    Steps:
    1. Deep-clean all attribute values (null bytes, replacement chars).
    2. Truncate field names to 10-byte DBF limit, resolving duplicates.
    3. Create output directory if needed.
    4. Write with ESRI Shapefile driver.

    Args:
        gdf: GeoDataFrame to write.
        output_path: Destination .shp path.
        encoding: Output encoding (default utf-8).
        logger_inst: Optional logger.

    Returns:
        True on success, False on failure.
    """
    log = logger_inst or logger

    try:
        gdf = gdf.copy()

        # Sanitize attribute values
        sanitize_attributes(gdf)

        # Safe field name truncation + dedup
        safe_rename_columns(gdf)

        # Ensure output directory exists
        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        gdf.to_file(output_path, driver='ESRI Shapefile', encoding=encoding)

        log.info(f"Written {len(gdf)} features to: {output_path}")
        return True

    except Exception as e:
        log.error(f"Failed to write Shapefile: {e}")
        return False


# ==============================================================================
# Chunked Shapefile reader (Fiona-based, for 500K+ records)
# ==============================================================================

def read_shapefile_chunked(
    shp_path: str,
    chunk_size: int = 50000,
    encoding: str = 'utf-8'
) -> Iterator[gpd.GeoDataFrame]:
    """
    Yield GeoDataFrame chunks from a large Shapefile using Fiona streaming.
    Avoids loading the entire file into memory.

    Args:
        shp_path: Path to the .shp file.
        chunk_size: Number of features per chunk.
        encoding: File encoding.

    Yields:
        GeoDataFrame chunks of up to chunk_size features.
    """
    features_buf = []

    with fiona.open(shp_path, encoding=encoding) as src:
        crs = src.crs
        for feature in src:
            features_buf.append(feature)
            if len(features_buf) >= chunk_size:
                yield _features_to_gdf(features_buf, crs)
                features_buf = []

    # Yield remaining
    if features_buf:
        yield _features_to_gdf(features_buf, crs)


def _features_to_gdf(features, crs) -> gpd.GeoDataFrame:
    """Convert a list of Fiona feature dicts to a GeoDataFrame."""
    rows = []
    for f in features:
        row = dict(f['properties'])
        row['geometry'] = shape(f['geometry']) if f['geometry'] else None
        rows.append(row)
    gdf = gpd.GeoDataFrame(rows, geometry='geometry')
    if crs:
        try:
            gdf.set_crs(crs, allow_override=True, inplace=True)
        except Exception:
            pass
    return gdf


# ==============================================================================
# CRS .prj file copy
# ==============================================================================

def copy_prj(source_path: str, target_path: str) -> bool:
    """
    Copy the .prj file from source to target Shapefile path.
    Preserves CRS information when creating derived datasets.

    Args:
        source_path: Path to source .shp (or .prj) file.
        target_path: Path to target .shp (or .prj) file.

    Returns:
        True if copied successfully, False otherwise.
    """
    src_prj = os.path.splitext(source_path)[0] + '.prj'
    dst_prj = os.path.splitext(target_path)[0] + '.prj'

    if os.path.exists(src_prj):
        try:
            shutil.copy2(src_prj, dst_prj)
            return True
        except Exception as e:
            logger.warning(f"Failed to copy .prj: {e}")
            return False
    else:
        logger.debug(f"No .prj file found at: {src_prj}")
        return False

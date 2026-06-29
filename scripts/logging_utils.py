#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Logging and utility functions for the arcgis_expert package.

Provides:
- Dual file+console logger creation
- Timing context manager
- Unique file path generation
- Data quality statistics
"""

import os
import sys
import time
import logging
from pathlib import Path
from typing import Optional, Dict
from datetime import datetime

import geopandas as gpd


# ==============================================================================
# Unbuffered output stream wrapper
# ==============================================================================

class Unbuffered:
    """
    Force-flush wrapper for stdout/stderr.
    Ensures log output is visible in real-time during long GIS operations.
    """

    def __init__(self, stream):
        self.stream = stream

    def write(self, data):
        self.stream.write(data)
        self.stream.flush()

    def writelines(self, datas):
        self.stream.writelines(datas)
        self.stream.flush()

    def flush(self):
        self.stream.flush()

    def __getattr__(self, attr):
        return getattr(self.stream, attr)


def enable_force_flush():
    """Enable forced flushing on stdout and stderr."""
    sys.stdout = Unbuffered(sys.stdout)
    sys.stderr = Unbuffered(sys.stderr)


# ==============================================================================
# Logger creation
# ==============================================================================

def create_dual_logger(
    log_file: str,
    name: str = 'arcgis_expert',
    level: int = logging.INFO,
    file_mode: str = 'w'
) -> logging.Logger:
    """
    Create a logger with dual output to file and console.

    Args:
        log_file: Path to the log file.
        name: Logger name.
        level: Logging level (default INFO).
        file_mode: File open mode, 'w' to overwrite, 'a' to append.

    Returns:
        Configured Logger instance.
    """
    log_format = '%(asctime)s - %(levelname)s - %(message)s'

    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Clear existing handlers to avoid duplicates
    logger.handlers.clear()

    formatter = logging.Formatter(log_format)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler
    if log_file:
        log_dir = os.path.dirname(log_file)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding='utf-8', mode=file_mode)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


# ==============================================================================
# Timing context manager
# ==============================================================================

class timer_context:
    """
    Context manager for timing code blocks.

    Usage:
        with timer_context("overlay operation", logger) as t:
            do_overlay(...)
        # Logs: "[TIMER] overlay operation took 12.34s (0.2min)"
    """

    def __init__(self, description: str = "", logger: Optional[logging.Logger] = None):
        self.description = description
        self.logger = logger
        self.start_time = 0.0
        self.elapsed = 0.0

    def __enter__(self):
        self.start_time = time.time()
        if self.logger:
            self.logger.info(f"[TIMER START] {self.description}")
        return self

    def __exit__(self, *args):
        self.elapsed = time.time() - self.start_time
        if self.logger:
            self.logger.info(
                f"[TIMER END] {self.description} took {self.elapsed:.2f}s "
                f"({self.elapsed / 60:.1f}min)"
            )


# ==============================================================================
# Unique file path
# ==============================================================================

def unique_file_path(base_path: str) -> Path:
    """
    Generate a unique output path if the file already exists.
    Appends a numeric suffix before the extension when necessary.

    Args:
        base_path: Desired output file path.

    Returns:
        A Path object that is guaranteed not to collide with existing files.

    Example:
        unique_file_path("output/result.shp")
        -> Path("output/result.shp")   if not exists
        -> Path("output/result1.shp")  if result.shp exists
    """
    p = Path(base_path)
    if not p.exists():
        return p

    stem = p.stem
    suffix = p.suffix
    parent = p.parent
    counter = 1
    while True:
        new_path = parent / f"{stem}{counter}{suffix}"
        if not new_path.exists():
            return new_path
        counter += 1


# ==============================================================================
# Data quality statistics
# ==============================================================================

def data_quality_stats(
    gdf: gpd.GeoDataFrame,
    description: str = "",
    logger: Optional[logging.Logger] = None
) -> Dict:
    """
    Compute summary data-quality statistics for a GeoDataFrame.

    Metrics computed:
    - total_records: total row count
    - null_geometry_count: rows with null/missing geometries
    - invalid_geometry_count: rows with invalid geometries
    - geometry_type_distribution: value counts of geometry types
    - area_stats: min, max, mean, sum of geometry areas

    Args:
        gdf: Input GeoDataFrame.
        description: Human-readable dataset description for logging.
        logger: Optional logger for output.

    Returns:
        Dictionary with quality metrics.
    """
    stats: Dict = {
        'description': description,
        'total_records': len(gdf),
        'null_geometry_count': int(gdf.geometry.isna().sum()) if not gdf.empty else 0,
        'invalid_geometry_count': int((~gdf.geometry.is_valid).sum()) if not gdf.empty else 0,
    }

    if not gdf.empty:
        geom_types = gdf.geometry.geom_type.value_counts()
        stats['geometry_type_distribution'] = geom_types.to_dict()

        areas = gdf.geometry.area
        stats['area_stats'] = {
            'min': float(areas.min()),
            'max': float(areas.max()),
            'mean': float(areas.mean()),
            'sum': float(areas.sum()),
        }

    if logger:
        logger.info(f"--- Data Quality Stats: {description} ---")
        logger.info(f"  Total records    : {stats['total_records']}")
        logger.info(f"  Null geometries  : {stats['null_geometry_count']}")
        logger.info(f"  Invalid geometries: {stats['invalid_geometry_count']}")
        if 'geometry_type_distribution' in stats:
            logger.info(f"  Geometry types   : {stats['geometry_type_distribution']}")
        if 'area_stats' in stats:
            a = stats['area_stats']
            logger.info(f"  Area range       : {a['min']:.6f} ~ {a['max']:.6f} (mean={a['mean']:.6f})")

    return stats

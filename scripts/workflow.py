#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Workflow orchestration for common GIS processing pipelines.

Provides:
- village_clip_workflow: Full village clipping pipeline
- patch_fusion_workflow: Patch fusion and identification
- village_name_workflow: Village name population from filenames
- quality_check_workflow: Data quality validation
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import geopandas as gpd

from .gis_io import read_shapefile_multi_encoding, write_shapefile_safe, copy_prj
from .geometry_ops import purify_geometry, repair_geometries, merge_boundaries
from .spatial_analysis import clip_by_boundary, spatial_join_safe, build_spatial_index, find_best_match
from .field_utils import sanitize_attributes
from .validators import (
    check_geometry_count, check_crs, check_field_schema, check_village_names
)
from .logging_utils import timer_context, data_quality_stats

logger = logging.getLogger(__name__)


# ==============================================================================
# Village clipping workflow
# ==============================================================================

def village_clip_workflow(
    data_shp: str,
    boundary_dir: str,
    output_dir: str,
    config: Optional[Dict] = None
) -> Dict:
    """
    Full village clipping pipeline.

    Steps:
    1. Read the main data shapefile.
    2. Iterate over village boundary files in boundary_dir.
    3. For each village: clip data by boundary, validate, and write output.

    Args:
        data_shp: Path to the main data shapefile to clip.
        boundary_dir: Directory containing per-village .shp boundary files.
        output_dir: Output directory for clipped results.
        config: Optional config dict with keys:
            - encoding (str): output encoding (default 'utf-8')
            - buffer_distances (list): multi-buffer fallback distances
            - min_area (float): minimum area filter
            - output_prefix (str): filename prefix (default '')

    Returns:
        Summary dictionary with counts and per-village results.
    """
    cfg = config or {}
    encoding = cfg.get('encoding', 'utf-8')
    buffer_distances = cfg.get('buffer_distances', [0.0001, 0.001])
    min_area = cfg.get('min_area', 0.000001)
    output_prefix = cfg.get('output_prefix', '')

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    result = {
        'total_villages': 0,
        'success_count': 0,
        'empty_count': 0,
        'failed_count': 0,
        'village_results': [],
    }

    # Read main data
    logger.info(f"Reading main data: {data_shp}")
    data_gdf = read_shapefile_multi_encoding(data_shp)
    if data_gdf is None or data_gdf.empty:
        logger.error("Failed to read main data or data is empty")
        result['error'] = 'Failed to read main data'
        return result

    original_count = len(data_gdf)
    logger.info(f"Main data loaded: {original_count} features")

    # Repair geometries
    data_gdf = repair_geometries(data_gdf)

    # Find village boundary files
    boundary_path = Path(boundary_dir)
    village_files = sorted(boundary_path.glob("*.shp"))
    result['total_villages'] = len(village_files)

    logger.info(f"Found {len(village_files)} village boundary files")

    for vf in village_files:
        village_name = vf.stem
        with timer_context(f"Clip {village_name}", logger):
            try:
                # Read village boundary
                boundary_gdf = read_shapefile_multi_encoding(str(vf))
                if boundary_gdf is None or boundary_gdf.empty:
                    logger.warning(f"Empty boundary: {village_name}")
                    result['empty_count'] += 1
                    continue

                # Clip
                clipped = clip_by_boundary(
                    data_gdf, boundary_gdf,
                    buffer_distances=buffer_distances,
                    logger_inst=logger
                )

                if clipped is None or clipped.empty:
                    logger.info(f"No features after clipping: {village_name}")
                    result['empty_count'] += 1
                    continue

                # Filter to polygon types
                valid_types = ['Polygon', 'MultiPolygon']
                clipped = clipped[clipped.geometry.geom_type.isin(valid_types)]

                if clipped.empty:
                    result['empty_count'] += 1
                    continue

                # Write output
                out_file = out_path / f"{output_prefix}{village_name}.shp"
                success = write_shapefile_safe(clipped, str(out_file), encoding=encoding)

                if success:
                    # Copy CRS
                    copy_prj(data_shp, str(out_file))
                    result['success_count'] += 1
                    result['village_results'].append({
                        'village': village_name,
                        'features': len(clipped),
                        'status': 'success',
                    })
                else:
                    result['failed_count'] += 1

            except Exception as e:
                logger.error(f"Failed to process {village_name}: {e}")
                result['failed_count'] += 1
                result['village_results'].append({
                    'village': village_name,
                    'status': 'failed',
                    'error': str(e),
                })

    logger.info(f"Village clip workflow complete: "
                f"success={result['success_count']}, "
                f"empty={result['empty_count']}, "
                f"failed={result['failed_count']}")

    return result


# ==============================================================================
# Patch fusion workflow
# ==============================================================================

def patch_fusion_workflow(
    gb_shp: str,
    yn_shp: str,
    output_path: str,
    config: Optional[Dict] = None
) -> Dict:
    """
    Patch fusion and identification workflow.
    Merges high-standard farmland (GB) and permanent basic farmland (YN) patches,
    then identifies overlap types.

    Args:
        gb_shp: Path to high-standard farmland shapefile.
        yn_shp: Path to permanent basic farmland shapefile.
        output_path: Output shapefile path.
        config: Optional config dict with keys:
            - encoding (str): output encoding
            - buffer_dist (float): geometry purification buffer
            - overlay_method (str): 'intersection' or 'union'

    Returns:
        Summary dictionary.
    """
    cfg = config or {}
    encoding = cfg.get('encoding', 'utf-8')
    buffer_dist = cfg.get('buffer_dist', 0.0001)

    result = {'success': False}

    # Read inputs
    logger.info("Reading GB data...")
    gb_gdf = read_shapefile_multi_encoding(gb_shp)
    logger.info("Reading YN data...")
    yn_gdf = read_shapefile_multi_encoding(yn_shp)

    if gb_gdf is None or yn_gdf is None:
        result['error'] = 'Failed to read input data'
        return result

    logger.info(f"GB: {len(gb_gdf)} features, YN: {len(yn_gdf)} features")

    # Ensure CRS match
    if gb_gdf.crs != yn_gdf.crs and yn_gdf.crs is not None:
        yn_gdf = yn_gdf.to_crs(gb_gdf.crs)

    # Purify geometries
    gb_gdf = purify_geometry(gb_gdf, buffer_dist=buffer_dist)
    yn_gdf = purify_geometry(yn_gdf, buffer_dist=buffer_dist)

    # Add identification fields
    gb_gdf = gb_gdf.copy()
    yn_gdf = yn_gdf.copy()
    gb_gdf['GB_FLAG'] = 1
    yn_gdf['YN_FLAG'] = 1

    # Overlay
    with timer_context("Patch fusion overlay", logger):
        try:
            fused = gpd.overlay(gb_gdf, yn_gdf, how='union')
        except Exception as e:
            logger.error(f"Overlay failed: {e}")
            result['error'] = f'Overlay failed: {e}'
            return result

    # Identify overlap types
    fused['IS_GB'] = fused['GB_FLAG'].fillna(0).astype(int)
    fused['IS_YN'] = fused['YN_FLAG'].fillna(0).astype(int)

    def classify_overlap(row):
        gb = row.get('IS_GB', 0)
        yn = row.get('IS_YN', 0)
        if gb and yn:
            return 'GB_YN'  # Both
        elif gb:
            return 'GB_ONLY'
        elif yn:
            return 'YN_ONLY'
        return 'OTHER'

    fused['YN_GB_TYPE'] = fused.apply(classify_overlap, axis=1)

    # Clean up temp fields
    for col in ['GB_FLAG', 'YN_FLAG', 'IS_GB', 'IS_YN']:
        if col in fused.columns:
            fused = fused.drop(columns=[col])

    # Write output
    success = write_shapefile_safe(fused, output_path, encoding=encoding)
    if success:
        copy_prj(gb_shp, output_path)

    result['success'] = success
    result['total_features'] = len(fused)
    if 'YN_GB_TYPE' in fused.columns:
        result['type_distribution'] = fused['YN_GB_TYPE'].value_counts().to_dict()

    logger.info(f"Patch fusion complete: {len(fused)} features")
    return result


# ==============================================================================
# Village name workflow
# ==============================================================================

def village_name_workflow(
    data_shp: str,
    boundary_dir: str,
    name_field: str = 'XZQC'
) -> Dict:
    """
    Populate village name field using STRtree spatial matching
    against boundary files.

    Args:
        data_shp: Path to the data shapefile needing village names.
        boundary_dir: Directory containing per-village .shp boundary files.
        name_field: Target field name for village names (must already exist).

    Returns:
        Summary dictionary.
    """
    result = {'success': False, 'updated': 0, 'total': 0}

    # Read data
    data_gdf = read_shapefile_multi_encoding(data_shp)
    if data_gdf is None or data_gdf.empty:
        result['error'] = 'Failed to read data'
        return result

    result['total'] = len(data_gdf)

    if name_field not in data_gdf.columns:
        result['error'] = f"Field '{name_field}' does not exist in data"
        return result

    # Build spatial index from all village boundaries
    boundary_path = Path(boundary_dir)
    village_files = sorted(boundary_path.glob("*.shp"))

    if not village_files:
        result['error'] = 'No village boundary files found'
        return result

    # Merge all boundaries into one GeoDataFrame with name
    all_boundaries = []
    for vf in village_files:
        village_name = vf.stem
        bnd = read_shapefile_multi_encoding(str(vf))
        if bnd is not None and not bnd.empty:
            bnd = bnd.copy()
            bnd['VILLAGE_NM'] = village_name
            all_boundaries.append(bnd[['geometry', 'VILLAGE_NM']])

    if not all_boundaries:
        result['error'] = 'No valid boundaries loaded'
        return result

    merged_boundaries = gpd.GeoDataFrame(
        gpd.pd.concat(all_boundaries, ignore_index=True),
        crs=all_boundaries[0].crs
    )

    # Ensure CRS match
    if data_gdf.crs != merged_boundaries.crs and merged_boundaries.crs is not None:
        merged_boundaries = merged_boundaries.to_crs(data_gdf.crs)

    # Build spatial index
    index_gdf, tree = build_spatial_index(merged_boundaries, 'VILLAGE_NM')

    # Match each feature
    data_gdf = data_gdf.copy()
    updated = 0
    for idx, row in data_gdf.iterrows():
        name = find_best_match(row.geometry, index_gdf, tree, 'VILLAGE_NM')
        if name:
            data_gdf.at[idx, name_field] = name
            updated += 1

    # Write back
    success = write_shapefile_safe(data_gdf, data_shp, encoding='utf-8')

    result['success'] = success
    result['updated'] = updated
    logger.info(f"Village name workflow: updated {updated}/{len(data_gdf)} features")
    return result


# ==============================================================================
# Quality check workflow
# ==============================================================================

def quality_check_workflow(
    data_shp: str,
    expected_fields: Optional[List[str]] = None,
    standard_villages: Optional[List[str]] = None,
    expected_epsg: Optional[int] = None,
    village_name_field: str = 'XZQC'
) -> Dict:
    """
    Run comprehensive data quality validation on a shapefile.

    Checks performed:
    1. CRS validation
    2. Field schema check
    3. Geometry quality statistics
    4. Village name matching (if standard_villages provided)

    Args:
        data_shp: Path to the shapefile to validate.
        expected_fields: List of expected field names.
        standard_villages: List of standard village names for matching.
        expected_epsg: Expected EPSG code.
        village_name_field: Field containing village names.

    Returns:
        Dictionary with all validation results.
    """
    result = {'success': False, 'checks': {}}

    # Read data
    gdf = read_shapefile_multi_encoding(data_shp)
    if gdf is None or gdf.empty:
        result['error'] = 'Failed to read data or data is empty'
        return result

    logger.info(f"Quality check: loaded {len(gdf)} features from {data_shp}")

    # CRS check
    result['checks']['crs'] = check_crs(gdf, expected_epsg)

    # Field schema check
    if expected_fields:
        result['checks']['field_schema'] = check_field_schema(gdf, expected_fields)

    # Data quality stats
    result['checks']['quality_stats'] = data_quality_stats(
        gdf, description=Path(data_shp).stem
    )

    # Village name check
    if standard_villages and village_name_field in gdf.columns:
        result['checks']['village_names'] = check_village_names(
            gdf, village_name_field, standard_villages
        )

    result['success'] = True
    result['total_features'] = len(gdf)

    # Overall pass/fail
    all_passed = True
    for check_name, check_result in result['checks'].items():
        if isinstance(check_result, dict):
            if 'passed' in check_result and not check_result['passed']:
                all_passed = False
            if 'issues' in check_result and check_result['issues']:
                all_passed = False

    result['all_checks_passed'] = all_passed
    logger.info(f"Quality check complete: all_passed={all_passed}")
    return result

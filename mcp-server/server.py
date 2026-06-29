#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ArcGIS Expert MCP Server - Exposes geospatial operations as callable tools
via the Model Context Protocol (MCP).

Wraps functions from the arcgis_expert.scripts package:
- P0: read_shapefile, clip_by_boundary, check_and_unify_crs, validate_geometry
- P1: spatial_join, fill_administrative_names, overlay_with_fallback, validate_field_schema
- P2: extract_raster_features, classify_land_use, batch_process
- Expanded P0: create_buffer, near_analysis, dissolve_features, raster_calculator,
  zonal_statistics, reclassify_raster, euclidean_distance, terrain_analysis,
  hot_spot_analysis, spatial_autocorrelation, interpolate_surface, create_map,
  convert_format, validate_topology, select_features
- Expanded P1: watershed_analysis, network_shortest_path, closest_facility,
  mosaic_rasters, raster_vector_convert, batch_convert, split_features
"""

import sys
import os
import json
import logging
import traceback
from pathlib import Path
from typing import Optional

# Add parent directory to sys.path so we can import the scripts package
_SERVER_DIR = Path(__file__).resolve().parent
_SCRIPTS_DIR = _SERVER_DIR.parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

# Now import from scripts package
from scripts import (
    read_shapefile_multi_encoding,
    write_shapefile_safe,
    repair_geometries,
    safe_overlay,
    clip_by_boundary as _clip_by_boundary,
    spatial_join_safe as _spatial_join_safe,
    build_spatial_index,
    find_best_match,
    validate_field_schema as _validate_field_schema,
    check_crs,
    purify_geometry,
    extract_features_basic,
    extract_features_enhanced,
    classify_kmeans,
    classify_random_forest,
    evaluate_accuracy,
    village_clip_workflow,
    patch_fusion_workflow,
    village_name_workflow,
    quality_check_workflow,
    # New module imports
    create_buffer as _create_buffer,
    create_multi_ring_buffer,
    create_variable_buffer,
    negative_buffer,
    calculate_near_table as _calculate_near_table,
    point_distance as _point_distance,
    generate_near_table as _generate_near_table,
    dissolve_with_stats as _dissolve_with_stats,
    eliminate_small_polygons,
    merge_layers,
    raster_calculator as _raster_calculator,
    zonal_statistics as _zonal_statistics,
    reclassify_raster as _reclassify_raster,
    euclidean_distance_raster as _euclidean_distance_raster,
    mosaic_rasters as _mosaic_rasters,
    raster_to_polygon as _raster_to_polygon,
    polygon_to_raster as _polygon_to_raster,
    focal_statistics,
    conditional_raster,
    calculate_slope as _calculate_slope,
    calculate_aspect as _calculate_aspect,
    calculate_hillshade as _calculate_hillshade,
    generate_contours as _generate_contours,
    flow_direction as _flow_direction,
    flow_accumulation as _flow_accumulation,
    delineate_watershed as _delineate_watershed,
    hot_spot_analysis as _hot_spot_analysis,
    spatial_autocorrelation as _spatial_autocorrelation,
    local_moran,
    standard_deviational_ellipse,
    mean_center,
    idw_interpolation as _idw_interpolation,
    ordinary_kriging as _ordinary_kriging,
    universal_kriging,
    spline_interpolation,
    compute_variogram,
    plot_choropleth as _plot_choropleth,
    plot_graduated_symbols,
    create_web_map as _create_web_map,
    classify_values,
    create_heatmap,
    shp_to_geojson,
    geojson_to_shp,
    shp_to_geopackage,
    geopackage_to_shp,
    csv_to_spatial,
    spatial_to_csv,
    shp_to_kml,
    batch_convert as _batch_convert,
    read_gdb,
    validate_topology as _validate_topology,
    detect_gaps,
    detect_overlaps,
    detect_slivers,
    generate_topology_report,
    build_network_from_lines,
    shortest_path as _shortest_path,
    closest_facility as _closest_facility,
    service_area as _service_area,
    select_by_attribute as _select_by_attribute,
    select_by_location as _select_by_location,
    split_by_attribute as _split_by_attribute,
)
from scripts.logging_utils import data_quality_stats

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('arcgis-mcp-server')

# Import MCP SDK
from mcp.server.fastmcp import FastMCP

# Create MCP server instance
mcp = FastMCP("arcgis-expert-mcp")


# ==============================================================================
# Helper utilities
# ==============================================================================

def _success_response(data: dict) -> dict:
    """Wrap a successful result in a standard response envelope."""
    return {"success": True, **data}


def _error_response(message: str, detail: str = "") -> dict:
    """Wrap an error in a standard response envelope."""
    resp = {"success": False, "error": message}
    if detail:
        resp["detail"] = detail
    return resp


def _safe_execute(func, *args, **kwargs) -> dict:
    """Execute a function with exception handling, returning a standard response."""
    try:
        return func(*args, **kwargs)
    except Exception as e:
        logger.error(f"Tool execution failed: {e}\n{traceback.format_exc()}")
        return _error_response(str(e), traceback.format_exc())


# ==============================================================================
# P0 Tools (Critical)
# ==============================================================================

@mcp.tool()
def read_shapefile(shp_path: str) -> dict:
    """
    读取Shapefile文件，自动处理编码（支持UTF-8/GB18030/GBK/CP936），
    返回要素数量、坐标系、字段列表和几何类型统计信息。

    Args:
        shp_path: Shapefile文件的完整路径（.shp文件）

    Returns:
        包含feature_count, crs, fields, geometry_types等信息的字典
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")

        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")

        # Gather summary info
        geom_types = gdf.geometry.geom_type.value_counts().to_dict()
        crs_info = None
        if gdf.crs is not None:
            crs_info = {
                "epsg": gdf.crs.to_epsg(),
                "is_projected": gdf.crs.is_projected,
                "proj4": gdf.crs.to_proj4() if hasattr(gdf.crs, 'to_proj4') else None,
            }

        field_names = [c for c in gdf.columns if c != 'geometry']

        return _success_response({
            "feature_count": len(gdf),
            "crs": crs_info,
            "fields": field_names,
            "geometry_types": geom_types,
            "bounds": {
                "minx": float(gdf.total_bounds[0]),
                "miny": float(gdf.total_bounds[1]),
                "maxx": float(gdf.total_bounds[2]),
                "maxy": float(gdf.total_bounds[3]),
            },
        })

    return _safe_execute(_impl)


@mcp.tool()
def clip_by_boundary(
    data_shp_path: str,
    boundary_shp_path: str,
    output_path: str,
    buffer_distances: Optional[list] = None
) -> dict:
    """
    使用边界文件裁剪数据Shapefile，支持多缓冲区回退策略。
    当精确裁剪失败时，自动使用渐进式缓冲区确保结果不为空。

    Args:
        data_shp_path: 待裁剪的数据Shapefile路径
        boundary_shp_path: 边界Shapefile路径（如村界）
        output_path: 输出Shapefile路径
        buffer_distances: 缓冲区距离列表（默认[0.0001, 0.001]）

    Returns:
        包含result_path, before_count, after_count等裁剪统计信息
    """
    def _impl():
        for p in [data_shp_path, boundary_shp_path]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")

        data_gdf = read_shapefile_multi_encoding(data_shp_path, logger_inst=logger)
        if data_gdf is None or data_gdf.empty:
            return _error_response(f"Failed to read data: {data_shp_path}")

        boundary_gdf = read_shapefile_multi_encoding(boundary_shp_path, logger_inst=logger)
        if boundary_gdf is None or boundary_gdf.empty:
            return _error_response(f"Failed to read boundary: {boundary_shp_path}")

        before_count = len(data_gdf)

        clipped = _clip_by_boundary(
            data_gdf, boundary_gdf,
            buffer_distances=buffer_distances,
            logger_inst=logger
        )

        if clipped is None or clipped.empty:
            return _success_response({
                "result_path": None,
                "before_count": before_count,
                "after_count": 0,
                "message": "No features after clipping",
            })

        # Write output
        success = write_shapefile_safe(clipped, output_path, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")

        return _success_response({
            "result_path": output_path,
            "before_count": before_count,
            "after_count": len(clipped),
            "removed_count": before_count - len(clipped),
        })

    return _safe_execute(_impl)


@mcp.tool()
def check_and_unify_crs(
    shp_paths: list,
    target_epsg: Optional[int] = None
) -> dict:
    """
    检查多个Shapefile的坐标参考系统(CRS)，识别不一致问题，
    并可选择将所有文件统一到目标EPSG坐标系。

    Args:
        shp_paths: Shapefile路径列表
        target_epsg: 目标EPSG代码（如4527表示CGCS2000投影坐标系），
                     不指定则仅检查不转换

    Returns:
        CRS检查报告，包含每个文件的CRS信息和转换结果
    """
    def _impl():
        results = []
        issues = []

        for shp_path in shp_paths:
            if not os.path.exists(shp_path):
                issues.append(f"File not found: {shp_path}")
                continue

            gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
            if gdf is None or gdf.empty:
                issues.append(f"Failed to read: {shp_path}")
                continue

            crs_result = check_crs(gdf, expected_epsg=target_epsg)
            file_result = {
                "path": shp_path,
                "feature_count": len(gdf),
                "crs": crs_result,
                "transformed": False,
            }

            # Transform if target_epsg specified and CRS differs
            if target_epsg and gdf.crs is not None:
                current_epsg = gdf.crs.to_epsg()
                if current_epsg != target_epsg:
                    try:
                        gdf_transformed = gdf.to_crs(epsg=target_epsg)
                        # Write back to the same path
                        write_shapefile_safe(gdf_transformed, shp_path, encoding='utf-8',
                                             logger_inst=logger)
                        file_result["transformed"] = True
                        file_result["from_epsg"] = current_epsg
                        file_result["to_epsg"] = target_epsg
                        logger.info(f"Transformed {shp_path}: EPSG:{current_epsg} -> EPSG:{target_epsg}")
                    except Exception as e:
                        file_result["transform_error"] = str(e)
                        issues.append(f"Transform failed for {shp_path}: {e}")

            results.append(file_result)

        return _success_response({
            "files_checked": len(results),
            "results": results,
            "issues": issues,
            "all_consistent": len(issues) == 0,
        })

    return _safe_execute(_impl)


@mcp.tool()
def validate_geometry(shp_path: str, output_path: str) -> dict:
    """
    验证并修复Shapefile中的无效几何要素。
    修复步骤包括：移除空几何、make_valid修复、混合类型处理、最终过滤。

    Args:
        shp_path: 输入Shapefile路径
        output_path: 修复后的输出Shapefile路径

    Returns:
        修复统计信息，包含original_count, repaired_count, removed_count
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")

        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")

        original_count = len(gdf)

        # Count issues before repair
        null_count = int(gdf.geometry.isna().sum())
        invalid_count = int((~gdf.geometry.is_valid).sum())

        # Repair
        repaired_gdf = repair_geometries(gdf, logger_inst=logger)
        repaired_count = len(repaired_gdf)

        # Write output
        success = write_shapefile_safe(repaired_gdf, output_path, encoding='utf-8',
                                        logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")

        return _success_response({
            "result_path": output_path,
            "original_count": original_count,
            "repaired_count": repaired_count,
            "removed_count": original_count - repaired_count,
            "issues_before": {
                "null_geometries": null_count,
                "invalid_geometries": invalid_count,
            },
        })

    return _safe_execute(_impl)


# ==============================================================================
# P1 Tools (Important)
# ==============================================================================

@mcp.tool()
def spatial_join(
    left_shp: str,
    right_shp: str,
    predicate: str = "intersects",
    how: str = "left",
    output_path: str = ""
) -> dict:
    """
    执行空间连接操作，将两个Shapefile按空间关系合并属性。
    支持多种空间谓词和连接方式，自动处理字段名冲突。

    Args:
        left_shp: 左侧Shapefile路径
        right_shp: 右侧Shapefile路径
        predicate: 空间谓词，可选 'intersects', 'within', 'contains'
        how: 连接方式，可选 'left', 'inner', 'right'
        output_path: 输出Shapefile路径

    Returns:
        连接结果路径和统计信息
    """
    def _impl():
        for p in [left_shp, right_shp]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")

        left_gdf = read_shapefile_multi_encoding(left_shp, logger_inst=logger)
        if left_gdf is None or left_gdf.empty:
            return _error_response(f"Failed to read left: {left_shp}")

        right_gdf = read_shapefile_multi_encoding(right_shp, logger_inst=logger)
        if right_gdf is None or right_gdf.empty:
            return _error_response(f"Failed to read right: {right_shp}")

        left_count = len(left_gdf)
        right_count = len(right_gdf)

        result_gdf = _spatial_join_safe(
            left_gdf, right_gdf,
            predicate=predicate, how=how,
            logger_inst=logger
        )

        result_count = len(result_gdf)

        # Write output if path provided
        written_path = None
        if output_path:
            success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8',
                                            logger_inst=logger)
            if success:
                written_path = output_path
            else:
                return _error_response(f"Failed to write output: {output_path}")

        return _success_response({
            "result_path": written_path,
            "left_count": left_count,
            "right_count": right_count,
            "result_count": result_count,
            "predicate": predicate,
            "how": how,
            "result_fields": [c for c in result_gdf.columns if c != 'geometry'],
        })

    return _safe_execute(_impl)


@mcp.tool()
def fill_administrative_names(
    data_shp: str,
    boundary_dir: str,
    name_field: str = "XZQC",
    output_path: str = ""
) -> dict:
    """
    使用STRtree空间索引，根据村界边界文件自动填充行政区划名称字段。
    通过空间匹配找到每个要素所属的行政村，并填入村名字段。

    Args:
        data_shp: 需要填充村名的数据Shapefile路径
        boundary_dir: 包含各村边界.shp文件的目录路径
        name_field: 目标字段名（需已存在于数据中），默认为'XZQC'
        output_path: 输出路径（不指定则覆盖原文件）

    Returns:
        填充统计信息，包含total, updated, fill_rate
    """
    def _impl():
        if not os.path.exists(data_shp):
            return _error_response(f"File not found: {data_shp}")
        if not os.path.isdir(boundary_dir):
            return _error_response(f"Directory not found: {boundary_dir}")

        data_gdf = read_shapefile_multi_encoding(data_shp, logger_inst=logger)
        if data_gdf is None or data_gdf.empty:
            return _error_response(f"Failed to read data: {data_shp}")

        total = len(data_gdf)

        if name_field not in data_gdf.columns:
            return {"error": f"Field '{name_field}' does not exist in the data. P0 rule: cannot add new fields to existing data structures. Please specify an existing field name."}

        # Load all village boundaries from the directory
        boundary_path = Path(boundary_dir)
        village_files = sorted(boundary_path.glob("*.shp"))
        if not village_files:
            return _error_response(f"No .shp files found in: {boundary_dir}")

        all_boundaries = []
        for vf in village_files:
            village_name = vf.stem
            bnd = read_shapefile_multi_encoding(str(vf))
            if bnd is not None and not bnd.empty:
                bnd = bnd.copy()
                bnd['VILLAGE_NM'] = village_name
                all_boundaries.append(bnd[['geometry', 'VILLAGE_NM']])

        if not all_boundaries:
            return _error_response("No valid boundaries loaded")

        import geopandas as gpd
        merged_boundaries = gpd.GeoDataFrame(
            gpd.pd.concat(all_boundaries, ignore_index=True),
            crs=all_boundaries[0].crs
        )

        # Ensure CRS match
        if data_gdf.crs != merged_boundaries.crs and merged_boundaries.crs is not None:
            merged_boundaries = merged_boundaries.to_crs(data_gdf.crs)

        # Build spatial index
        index_gdf, tree = build_spatial_index(merged_boundaries, 'VILLAGE_NM', logger_inst=logger)

        # Match each feature
        data_gdf = data_gdf.copy()
        updated = 0
        for idx, row in data_gdf.iterrows():
            name = find_best_match(row.geometry, index_gdf, tree, 'VILLAGE_NM')
            if name:
                data_gdf.at[idx, name_field] = name
                updated += 1

        # Write output
        out = output_path if output_path else data_shp
        success = write_shapefile_safe(data_gdf, out, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {out}")

        return _success_response({
            "result_path": out,
            "total": total,
            "updated": updated,
            "unfilled": total - updated,
            "fill_rate": round(updated / total * 100, 2) if total > 0 else 0,
            "villages_loaded": len(village_files),
        })

    return _safe_execute(_impl)


@mcp.tool()
def overlay_with_fallback(
    shp1_path: str,
    shp2_path: str,
    how: str = "intersection",
    output_path: str = ""
) -> dict:
    """
    执行空间叠置分析，支持3级回退策略：
    标准叠置 → 缓冲区叠置 → 逐要素保守叠置。
    适用于拓扑错误导致标准叠置失败的场景。

    Args:
        shp1_path: 第一个Shapefile路径（主数据层）
        shp2_path: 第二个Shapefile路径（叠置层/边界层）
        how: 叠置方法，可选 'intersection', 'union', 'difference'
        output_path: 输出Shapefile路径

    Returns:
        叠置结果路径和统计信息
    """
    def _impl():
        for p in [shp1_path, shp2_path]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")

        gdf1 = read_shapefile_multi_encoding(shp1_path, logger_inst=logger)
        if gdf1 is None or gdf1.empty:
            return _error_response(f"Failed to read: {shp1_path}")

        gdf2 = read_shapefile_multi_encoding(shp2_path, logger_inst=logger)
        if gdf2 is None or gdf2.empty:
            return _error_response(f"Failed to read: {shp2_path}")

        gdf1_count = len(gdf1)
        gdf2_count = len(gdf2)

        result_gdf = safe_overlay(gdf1, gdf2, how=how, logger_inst=logger)

        result_count = len(result_gdf)

        # Write output
        written_path = None
        if output_path and result_count > 0:
            success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8',
                                            logger_inst=logger)
            if success:
                written_path = output_path
            else:
                return _error_response(f"Failed to write output: {output_path}")

        return _success_response({
            "result_path": written_path,
            "input1_count": gdf1_count,
            "input2_count": gdf2_count,
            "result_count": result_count,
            "overlay_method": how,
        })

    return _safe_execute(_impl)


@mcp.tool()
def validate_field_schema(
    shp_path: str,
    expected_fields: list
) -> dict:
    """
    验证Shapefile的字段结构是否符合预期schema。
    检查缺失字段、多余字段和类型不匹配问题。

    Args:
        shp_path: Shapefile路径
        expected_fields: 期望字段列表，每项格式为 {"name": "FIELD_NAME", "type": "str"}
                         type字段可选，不提供则仅检查字段名

    Returns:
        验证报告，包含missing_fields, extra_fields, type_mismatches, is_valid
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")

        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")

        # Normalize expected_fields format
        normalized_fields = []
        for f in expected_fields:
            if isinstance(f, str):
                normalized_fields.append({"name": f})
            elif isinstance(f, dict):
                normalized_fields.append(f)
            else:
                return _error_response(f"Invalid field descriptor: {f}")

        result = _validate_field_schema(gdf, normalized_fields)

        return _success_response({
            "file": shp_path,
            "actual_fields": [c for c in gdf.columns if c != 'geometry'],
            "missing_fields": result['missing_fields'],
            "extra_fields": result['extra_fields'],
            "type_mismatches": result['type_mismatches'],
            "is_valid": result['is_valid'],
        })

    return _safe_execute(_impl)


# ==============================================================================
# P2 Tools (Nice-to-have)
# ==============================================================================

@mcp.tool()
def extract_raster_features(
    raster_path: str,
    shp_path: str,
    mode: str = "basic",
    bands: int = 4
) -> dict:
    """
    从遥感影像栅格中提取光谱特征。
    基础模式提取NDVI/NDWI/NDBI等7维特征；
    增强模式提取23维RGB统计特征（均值、标准差、比值、纹理等）。

    Args:
        raster_path: 栅格影像路径（.tif文件）
        shp_path: 矢量图斑Shapefile路径（每个图斑提取特征）
        mode: 提取模式，'basic'(7维光谱指数) 或 'enhanced'(23维RGB特征)
        bands: 基础模式下的波段数（默认4）

    Returns:
        特征提取统计信息，包含成功/失败图斑数
    """
    def _impl():
        for p in [raster_path, shp_path]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")

        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")

        total = len(gdf)
        success_count = 0
        fail_count = 0
        sample_features = None

        for idx, row in gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                fail_count += 1
                continue

            if mode == "enhanced":
                features = extract_features_enhanced(raster_path, geom)
            else:
                features = extract_features_basic(raster_path, geom, bands=bands)

            if features is not None:
                success_count += 1
                if sample_features is None:
                    sample_features = features
            else:
                fail_count += 1

        return _success_response({
            "raster": raster_path,
            "shapefile": shp_path,
            "mode": mode,
            "total_features": total,
            "extracted_successfully": success_count,
            "extraction_failed": fail_count,
            "sample_features": _make_serializable(sample_features),
        })

    return _safe_execute(_impl)


@mcp.tool()
def classify_land_use(
    features_path: str,
    method: str = "kmeans",
    n_clusters: int = 4,
    n_estimators: int = 100,
    max_depth: int = 10,
    label_field: Optional[str] = None
) -> dict:
    """
    对提取的特征进行分类（监督/非监督）。
    KMeans非监督分类：自动聚类，返回轮廓系数和CH指数。
    Random Forest监督分类：需提供标签字段，返回精度评估。

    Args:
        features_path: 包含特征数据的Shapefile路径
        method: 分类方法，'kmeans'(非监督) 或 'random_forest'(监督)
        n_clusters: KMeans聚类数（默认4）
        n_estimators: Random Forest树数量（默认100）
        max_depth: Random Forest最大深度（默认10）
        label_field: Random Forest所需的标签字段名

    Returns:
        分类结果和精度指标
    """
    def _impl():
        import numpy as np

        if not os.path.exists(features_path):
            return _error_response(f"File not found: {features_path}")

        gdf = read_shapefile_multi_encoding(features_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {features_path}")

        # Get numeric columns as features (exclude geometry)
        numeric_cols = gdf.select_dtypes(include=['number']).columns.tolist()
        if not numeric_cols:
            return _error_response("No numeric feature columns found")

        # Build feature matrix
        feature_matrix = gdf[numeric_cols].fillna(0).values.astype(float)

        if method == "kmeans":
            result = classify_kmeans(
                feature_matrix,
                n_clusters=n_clusters,
                use_pca=(feature_matrix.shape[1] > 10),
            )
            if not result.get('success', False):
                return _error_response(result.get('error', 'KMeans failed'))

            # Add labels back to GeoDataFrame
            gdf = gdf.copy()
            gdf['CLUSTER'] = result['labels']

            return _success_response({
                "method": "kmeans",
                "n_clusters": result['n_clusters'],
                "silhouette_score": round(result['silhouette_score'], 4),
                "calinski_harabasz_score": round(result['calinski_harabasz_score'], 4),
                "features_used": numeric_cols,
                "total_samples": len(gdf),
            })

        elif method == "random_forest":
            if not label_field or label_field not in gdf.columns:
                return _error_response(
                    f"Label field '{label_field}' not found in data. "
                    f"Available: {[c for c in gdf.columns if c != 'geometry']}"
                )

            labels = gdf[label_field].values
            model = classify_random_forest(
                feature_matrix, labels,
                n_estimators=n_estimators,
                max_depth=max_depth
            )
            if model is None:
                return _error_response("Random Forest training failed")

            predictions = model.predict(feature_matrix)
            accuracy = evaluate_accuracy(labels, predictions)

            return _success_response({
                "method": "random_forest",
                "n_estimators": n_estimators,
                "max_depth": max_depth,
                "features_used": numeric_cols,
                "total_samples": len(gdf),
                "accuracy": accuracy,
            })
        else:
            return _error_response(f"Unknown method: {method}. Use 'kmeans' or 'random_forest'")

    return _safe_execute(_impl)


@mcp.tool()
def batch_process(
    workflow_type: str,
    config: dict
) -> dict:
    """
    批量执行预定义的GIS处理工作流。
    支持四种工作流类型：
    - village_clip: 村级裁剪流水线
    - patch_fusion: 高标/永农田图斑融合与标识
    - village_name: 行政村名称空间匹配填充
    - quality_check: 数据质量综合检查

    Args:
        workflow_type: 工作流类型，可选:
            'village_clip', 'patch_fusion', 'village_name', 'quality_check'
        config: 工作流配置参数(JSON对象)，不同工作流需要不同字段:
            - village_clip: data_shp, boundary_dir, output_dir
            - patch_fusion: gb_shp, yn_shp, output_path
            - village_name: data_shp, boundary_dir, name_field(可选)
            - quality_check: data_shp, expected_fields(可选), expected_epsg(可选)

    Returns:
        工作流执行结果摘要
    """
    def _impl():
        if workflow_type == "village_clip":
            data_shp = config.get("data_shp")
            boundary_dir = config.get("boundary_dir")
            output_dir = config.get("output_dir")
            if not all([data_shp, boundary_dir, output_dir]):
                return _error_response(
                    "village_clip requires: data_shp, boundary_dir, output_dir"
                )
            extra_config = {
                k: v for k, v in config.items()
                if k not in ("data_shp", "boundary_dir", "output_dir")
            }
            result = village_clip_workflow(
                data_shp, boundary_dir, output_dir, config=extra_config
            )
            return _success_response(result)

        elif workflow_type == "patch_fusion":
            gb_shp = config.get("gb_shp")
            yn_shp = config.get("yn_shp")
            output_path = config.get("output_path")
            if not all([gb_shp, yn_shp, output_path]):
                return _error_response(
                    "patch_fusion requires: gb_shp, yn_shp, output_path"
                )
            extra_config = {
                k: v for k, v in config.items()
                if k not in ("gb_shp", "yn_shp", "output_path")
            }
            result = patch_fusion_workflow(
                gb_shp, yn_shp, output_path, config=extra_config
            )
            return _success_response(_make_serializable(result))

        elif workflow_type == "village_name":
            data_shp = config.get("data_shp")
            boundary_dir = config.get("boundary_dir")
            if not all([data_shp, boundary_dir]):
                return _error_response(
                    "village_name requires: data_shp, boundary_dir"
                )
            name_field = config.get("name_field", "XZQC")
            result = village_name_workflow(data_shp, boundary_dir, name_field)
            return _success_response(result)

        elif workflow_type == "quality_check":
            data_shp = config.get("data_shp")
            if not data_shp:
                return _error_response("quality_check requires: data_shp")
            result = quality_check_workflow(
                data_shp,
                expected_fields=config.get("expected_fields"),
                standard_villages=config.get("standard_villages"),
                expected_epsg=config.get("expected_epsg"),
                village_name_field=config.get("village_name_field", "XZQC"),
            )
            return _success_response(_make_serializable(result))

        else:
            return _error_response(
                f"Unknown workflow_type: {workflow_type}. "
                f"Available: village_clip, patch_fusion, village_name, quality_check"
            )

    return _safe_execute(_impl)


# ==============================================================================
# New P0 Tools (Expanded)
# ==============================================================================

@mcp.tool()
def create_buffer(
    shp_path: str,
    distance: float,
    output_path: str,
    cap_style: str = "round"
) -> dict:
    """
    创建缓冲区分析，支持圆角、平角和方角三种端点样式。

    Args:
        shp_path: 输入Shapefile路径
        distance: 缓冲距离（坐标系单位）
        output_path: 输出Shapefile路径
        cap_style: 端点样式，可选 'round'(圆角), 'flat'(平角), 'square'(方角)

    Returns:
        缓冲区创建结果，包含输出路径和要素统计
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        result_gdf = _create_buffer(gdf, distance, cap_style=cap_style)
        if result_gdf.empty:
            return _error_response("Buffer creation returned empty result")
        success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")
        return _success_response({
            "result_path": output_path,
            "input_count": len(gdf),
            "output_count": len(result_gdf),
            "distance": distance,
            "cap_style": cap_style,
        })
    return _safe_execute(_impl)


@mcp.tool()
def near_analysis(
    source_shp: str,
    target_shp: str,
    output_path: str,
    max_distance: Optional[float] = None
) -> dict:
    """
    邻近分析，计算源要素到最近目标要素的距离。

    Args:
        source_shp: 源要素Shapefile路径
        target_shp: 目标要素Shapefile路径
        output_path: 输出Shapefile路径（含NEAR_ID和NEAR_DIST字段）
        max_distance: 最大搜索距离（可选）

    Returns:
        邻近分析结果，包含匹配要素数和输出路径
    """
    def _impl():
        for p in [source_shp, target_shp]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")
        source_gdf = read_shapefile_multi_encoding(source_shp, logger_inst=logger)
        target_gdf = read_shapefile_multi_encoding(target_shp, logger_inst=logger)
        if source_gdf is None or source_gdf.empty:
            return _error_response(f"Failed to read source: {source_shp}")
        if target_gdf is None or target_gdf.empty:
            return _error_response(f"Failed to read target: {target_shp}")
        result_gdf = _calculate_near_table(source_gdf, target_gdf, max_distance=max_distance)
        if result_gdf.empty:
            return _error_response("Near analysis returned empty result")
        success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")
        return _success_response({
            "result_path": output_path,
            "source_count": len(source_gdf),
            "matched_count": len(result_gdf),
            "max_distance": max_distance,
        })
    return _safe_execute(_impl)


@mcp.tool()
def dissolve_features(
    shp_path: str,
    by_field: str,
    output_path: str,
    agg_fields: Optional[dict] = None
) -> dict:
    """
    按字段融合要素，支持聚合统计（如求和、均值等）。

    Args:
        shp_path: 输入Shapefile路径
        by_field: 分组字段名
        output_path: 输出Shapefile路径
        agg_fields: 聚合字段字典，如 {"area": "sum", "pop": "mean"}（可选）

    Returns:
        融合结果，包含输出路径和融合前后要素数
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        if by_field not in gdf.columns:
            return _error_response(f"Field '{by_field}' not found. Available: {[c for c in gdf.columns if c != 'geometry']}")
        result_gdf = _dissolve_with_stats(gdf, by_field, agg_dict=agg_fields)
        if result_gdf.empty:
            return _error_response("Dissolve returned empty result")
        success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")
        return _success_response({
            "result_path": output_path,
            "input_count": len(gdf),
            "output_count": len(result_gdf),
            "by_field": by_field,
        })
    return _safe_execute(_impl)


@mcp.tool()
def raster_calculator(
    raster_paths: list,
    expression: str,
    output_path: str
) -> dict:
    """
    栅格计算器（地图代数），对多个栅格执行数学表达式运算。
    表达式中使用 r1, r2 等变量名引用栅格。

    Args:
        raster_paths: 输入栅格文件路径列表
        expression: 代数表达式，如 '(r1 + r2) / 2'
        output_path: 输出栅格文件路径

    Returns:
        计算结果，包含输出路径
    """
    def _impl():
        for p in raster_paths:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")
        out = _raster_calculator(raster_paths, expression, output_path)
        return _success_response({
            "result_path": out,
            "raster_count": len(raster_paths),
            "expression": expression,
        })
    return _safe_execute(_impl)


@mcp.tool()
def zonal_statistics(
    zonal_shp: str,
    raster_path: str,
    stats: Optional[list] = None
) -> dict:
    """
    分区统计，计算每个多边形区域内栅格的统计值（均值、总和、标准差等）。

    Args:
        zonal_shp: 分区多边形Shapefile路径
        raster_path: 输入栅格文件路径
        stats: 统计类型列表，如 ['mean', 'sum', 'std']（默认: min/max/mean/std/count）

    Returns:
        分区统计结果，包含每个区域的统计值
    """
    def _impl():
        for p in [zonal_shp, raster_path]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")
        df = _zonal_statistics(zonal_shp, raster_path, stats=stats)
        if df.empty:
            return _error_response("Zonal statistics returned empty result")
        return _success_response({
            "zone_count": len(df),
            "statistics": _make_serializable(df.to_dict(orient='records')),
        })
    return _safe_execute(_impl)


@mcp.tool()
def reclassify_raster(
    raster_path: str,
    class_table: dict,
    output_path: str
) -> dict:
    """
    栅格重分类，按照分类表将栅格值重新映射。

    Args:
        raster_path: 输入栅格文件路径
        class_table: 分类映射表，如 {1: 10, 2: 20} 或范围 {[0, 100]: 1}
        output_path: 输出栅格文件路径

    Returns:
        重分类结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(raster_path):
            return _error_response(f"File not found: {raster_path}")
        out = _reclassify_raster(raster_path, class_table, output_path)
        return _success_response({
            "result_path": out,
            "class_count": len(class_table),
        })
    return _safe_execute(_impl)


@mcp.tool()
def euclidean_distance(
    source_shp: str,
    template_raster: str,
    output_path: str
) -> dict:
    """
    欧氏距离栅格，计算每个像元到最近源要素的直线距离。

    Args:
        source_shp: 源要素Shapefile路径
        template_raster: 模板栅格路径（定义输出网格）
        output_path: 输出距离栅格文件路径

    Returns:
        欧氏距离结果，包含输出路径
    """
    def _impl():
        for p in [source_shp, template_raster]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")
        out = _euclidean_distance_raster(source_shp, template_raster, output_path)
        return _success_response({"result_path": out})
    return _safe_execute(_impl)


@mcp.tool()
def terrain_analysis(
    dem_path: str,
    output_path: str,
    analysis_type: str = "slope",
    params: Optional[dict] = None
) -> dict:
    """
    地形分析，支持坡度、坡向、山体阴影和等高线提取。

    Args:
        dem_path: DEM栅格文件路径
        output_path: 输出文件路径（栅格或Shapefile）
        analysis_type: 分析类型，可选 'slope'(坡度), 'aspect'(坡向),
                       'hillshade'(山体阴影), 'contour'(等高线)
        params: 额外参数（可选）:
            - slope: {"unit": "degree"|"percent"}
            - hillshade: {"azimuth": 315, "altitude": 45}
            - contour: {"interval": 10}

    Returns:
        地形分析结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(dem_path):
            return _error_response(f"File not found: {dem_path}")
        p = params or {}
        if analysis_type == 'slope':
            unit = p.get('unit', 'degree')
            out = _calculate_slope(dem_path, output_path, unit=unit)
        elif analysis_type == 'aspect':
            out = _calculate_aspect(dem_path, output_path)
        elif analysis_type == 'hillshade':
            azimuth = p.get('azimuth', 315)
            altitude = p.get('altitude', 45)
            out = _calculate_hillshade(dem_path, output_path, azimuth=azimuth, altitude=altitude)
        elif analysis_type == 'contour':
            interval = p.get('interval', 10)
            out = _generate_contours(dem_path, output_path, interval=interval)
        else:
            return _error_response(f"Unknown analysis_type: {analysis_type}. Use: slope, aspect, hillshade, contour")
        return _success_response({
            "result_path": out,
            "analysis_type": analysis_type,
        })
    return _safe_execute(_impl)


# ==============================================================================
# New P0 Tools (Expanded, continued)
# ==============================================================================

@mcp.tool()
def hot_spot_analysis(
    shp_path: str,
    field: str,
    output_path: str,
    weight_type: str = "queen"
) -> dict:
    """
    热点分析（Getis-Ord Gi*），识别空间聚类的高值和低值区域。

    Args:
        shp_path: 输入Shapefile路径
        field: 分析字段名（数值型）
        output_path: 输出Shapefile路径（含Gi, Gi_pvalue, Gi_zscore字段）
        weight_type: 空间权重类型，可选 'queen'(皇后邻接) 或 'rook'(车邻接)

    Returns:
        热点分析结果，包含输出路径和统计摘要
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        if field not in gdf.columns:
            return _error_response(f"Field '{field}' not found. Available: {[c for c in gdf.columns if c != 'geometry']}")
        result_gdf = _hot_spot_analysis(gdf, field, weight_type=weight_type)
        if result_gdf.empty:
            return _error_response("Hot spot analysis returned empty result")
        success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")
        hot_count = int((result_gdf['Gi_zscore'] > 1.96).sum()) if 'Gi_zscore' in result_gdf.columns else 0
        cold_count = int((result_gdf['Gi_zscore'] < -1.96).sum()) if 'Gi_zscore' in result_gdf.columns else 0
        return _success_response({
            "result_path": output_path,
            "feature_count": len(result_gdf),
            "hot_spots": hot_count,
            "cold_spots": cold_count,
        })
    return _safe_execute(_impl)


@mcp.tool()
def spatial_autocorrelation(
    shp_path: str,
    field: str,
    method: str = "moran"
) -> dict:
    """
    全局空间自相关分析，计算Moran's I或Geary's C统计量。

    Args:
        shp_path: 输入Shapefile路径
        field: 分析字段名（数值型）
        method: 分析方法，可选 'moran'(Moran's I) 或 'geary'(Geary's C)

    Returns:
        空间自相关结果，包含statistic, p_value, z_score, expected
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        if field not in gdf.columns:
            return _error_response(f"Field '{field}' not found. Available: {[c for c in gdf.columns if c != 'geometry']}")
        result = _spatial_autocorrelation(gdf, field, method=method)
        return _success_response(_make_serializable(result))
    return _safe_execute(_impl)


@mcp.tool()
def interpolate_surface(
    points_shp: str,
    value_field: str,
    output_raster: str,
    method: str = "idw",
    params: Optional[dict] = None
) -> dict:
    """
    空间插值，根据点数据生成连续表面栅格。
    支持IDW（反距离权重）、普通克里金和样条插值。

    Args:
        points_shp: 输入点Shapefile路径
        value_field: 数值字段名
        output_raster: 输出栅格文件路径
        method: 插值方法，可选 'idw', 'kriging', 'spline'
        params: 额外参数（可选）:
            - idw: {"power": 2, "cell_size": null}
            - kriging: {"variogram_model": "spherical"}

    Returns:
        插值结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(points_shp):
            return _error_response(f"File not found: {points_shp}")
        p = params or {}
        if method == 'idw':
            power = p.get('power', 2)
            cell_size = p.get('cell_size')
            out = _idw_interpolation(points_shp, value_field, output_raster,
                                     power=power, cell_size=cell_size)
        elif method == 'kriging':
            variogram_model = p.get('variogram_model', 'spherical')
            out = _ordinary_kriging(points_shp, value_field, output_raster,
                                   variogram_model=variogram_model)
        elif method == 'spline':
            out = spline_interpolation(points_shp, value_field, output_raster)
        else:
            return _error_response(f"Unknown method: {method}. Use: idw, kriging, spline")
        return _success_response({
            "result_path": out,
            "method": method,
        })
    return _safe_execute(_impl)


@mcp.tool()
def create_map(
    shp_path: str,
    field: str,
    output_path: str,
    map_type: str = "static",
    classification: str = "quantiles",
    k: int = 5,
    cmap: str = "YlOrRd"
) -> dict:
    """
    创建地图可视化，支持静态专题图和交互式Web地图。

    Args:
        shp_path: 输入Shapefile路径
        field: 制图字段名
        output_path: 输出文件路径（.png/.jpg 或 .html）
        map_type: 地图类型，'static'(静态图片) 或 'web'(交互式HTML)
        classification: 分类方法（static模式），可选 'quantiles', 'equal_interval',
                        'natural_breaks', 'std_mean'
        k: 分类数（默认5）
        cmap: 配色方案名称（默认'YlOrRd'）

    Returns:
        地图创建结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        if field not in gdf.columns:
            return _error_response(f"Field '{field}' not found. Available: {[c for c in gdf.columns if c != 'geometry']}")
        if map_type == 'web':
            out = _create_web_map(gdf, fields=[field])
        else:
            title = f"{field} - Choropleth Map"
            out = _plot_choropleth(gdf, field, title, output_path,
                                   classification=classification, k=k, cmap=cmap)
        return _success_response({
            "result_path": out,
            "map_type": map_type,
            "field": field,
        })
    return _safe_execute(_impl)


@mcp.tool()
def convert_format(
    input_path: str,
    output_path: str,
    target_format: str,
    extra_params: Optional[dict] = None
) -> dict:
    """
    地理数据格式转换，支持Shapefile/GeoJSON/GeoPackage/KML/CSV互转。

    Args:
        input_path: 输入文件路径
        output_path: 输出文件路径
        target_format: 目标格式，可选 'geojson', 'shapefile', 'gpkg', 'kml', 'csv'
        extra_params: 额外参数（可选）:
            - csv: {"x_field": "lon", "y_field": "lat", "crs": "EPSG:4326"}
            - gpkg: {"layer_name": "my_layer"}

    Returns:
        转换结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(input_path):
            return _error_response(f"File not found: {input_path}")
        ep = extra_params or {}
        fmt = target_format.lower()
        if fmt == 'geojson':
            out = shp_to_geojson(input_path, output_path)
        elif fmt == 'shapefile':
            out = geojson_to_shp(input_path, output_path)
        elif fmt == 'gpkg':
            layer_name = ep.get('layer_name')
            out = shp_to_geopackage(input_path, output_path, layer_name=layer_name)
        elif fmt == 'kml':
            out = shp_to_kml(input_path, output_path)
        elif fmt == 'csv':
            gdf = read_shapefile_multi_encoding(input_path, logger_inst=logger)
            if gdf is None or gdf.empty:
                return _error_response(f"Failed to read: {input_path}")
            out = spatial_to_csv(gdf, output_path)
        else:
            return _error_response(f"Unsupported format: {target_format}. Use: geojson, shapefile, gpkg, kml, csv")
        return _success_response({
            "result_path": out,
            "target_format": fmt,
        })
    return _safe_execute(_impl)


@mcp.tool()
def validate_topology(
    shp_path: str,
    rules: Optional[list] = None
) -> dict:
    """
    拓扑验证，检查多边形要素的拓扑规则（无效几何、重叠、缝隙、碎屑等）。

    Args:
        shp_path: 输入Shapefile路径
        rules: 拓扑规则列表（可选），可选:
               'must_be_valid', 'no_overlaps', 'no_gaps', 'no_slivers', 'no_self_intersect'
               默认: ['must_be_valid', 'no_overlaps']

    Returns:
        拓扑验证结果，包含valid, total_errors, summary
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        result = _validate_topology(gdf, rules=rules)
        return _success_response(_make_serializable(result))
    return _safe_execute(_impl)


@mcp.tool()
def select_features(
    shp_path: str,
    output_path: str,
    method: str = "attribute",
    expression: str = "",
    select_shp: str = "",
    predicate: str = "intersects"
) -> dict:
    """
    要素选择，支持按属性查询和按空间位置选择。

    Args:
        shp_path: 输入Shapefile路径
        output_path: 输出Shapefile路径
        method: 选择方法，'attribute'(按属性) 或 'location'(按位置)
        expression: 属性查询表达式（attribute模式），如 'AREA > 100'
        select_shp: 空间选择要素Shapefile路径（location模式）
        predicate: 空间谓词（location模式），可选 'intersects', 'within', 'contains'

    Returns:
        选择结果，包含输出路径和选中要素数
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        if method == 'attribute':
            if not expression:
                return _error_response("expression is required for attribute selection")
            result_gdf = _select_by_attribute(gdf, expression)
        elif method == 'location':
            if not select_shp or not os.path.exists(select_shp):
                return _error_response(f"select_shp not found: {select_shp}")
            sel_gdf = read_shapefile_multi_encoding(select_shp, logger_inst=logger)
            if sel_gdf is None or sel_gdf.empty:
                return _error_response(f"Failed to read select_shp: {select_shp}")
            result_gdf = _select_by_location(gdf, sel_gdf, predicate=predicate)
        else:
            return _error_response(f"Unknown method: {method}. Use: attribute, location")
        if result_gdf.empty:
            return _success_response({
                "result_path": None,
                "selected_count": 0,
                "total_count": len(gdf),
                "message": "No features matched the selection criteria",
            })
        success = write_shapefile_safe(result_gdf, output_path, encoding='utf-8', logger_inst=logger)
        if not success:
            return _error_response(f"Failed to write output: {output_path}")
        return _success_response({
            "result_path": output_path,
            "selected_count": len(result_gdf),
            "total_count": len(gdf),
            "method": method,
        })
    return _safe_execute(_impl)


# ==============================================================================
# P1 Tools (Expanded)
# ==============================================================================

@mcp.tool()
def watershed_analysis(
    dem_path: str,
    pour_point: list,
    output_path: str
) -> dict:
    """
    流域分析，根据DEM和注水点提取流域边界。

    Args:
        dem_path: DEM栅格文件路径
        pour_point: 注水点坐标 [x, y]
        output_path: 输出流域多边形Shapefile路径

    Returns:
        流域分析结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(dem_path):
            return _error_response(f"File not found: {dem_path}")
        if not isinstance(pour_point, (list, tuple)) or len(pour_point) != 2:
            return _error_response("pour_point must be [x, y] coordinates")
        # Compute flow direction first
        import tempfile
        fdir_path = os.path.join(tempfile.gettempdir(), 'fdir_temp.tif')
        fdir_out = _flow_direction(dem_path, fdir_path)
        # Delineate watershed
        out = _delineate_watershed(fdir_out, tuple(pour_point), output_path)
        # Clean up temp file
        try:
            os.remove(fdir_path)
        except OSError:
            pass
        return _success_response({
            "result_path": out,
            "pour_point": list(pour_point),
        })
    return _safe_execute(_impl)


@mcp.tool()
def network_shortest_path(
    lines_shp: str,
    origin: list,
    destination: list,
    output_path: str = ""
) -> dict:
    """
    网络最短路径分析，在线要素构建的网络上查找起终点间最短路径。

    Args:
        lines_shp: 线要素Shapefile路径（构建网络图）
        origin: 起点坐标 [x, y]
        destination: 终点坐标 [x, y]
        output_path: 输出路径Shapefile路径（可选）

    Returns:
        最短路径结果，包含path节点列表, cost总代价
    """
    def _impl():
        if not os.path.exists(lines_shp):
            return _error_response(f"File not found: {lines_shp}")
        lines_gdf = read_shapefile_multi_encoding(lines_shp, logger_inst=logger)
        if lines_gdf is None or lines_gdf.empty:
            return _error_response(f"Failed to read or empty: {lines_shp}")
        network = build_network_from_lines(lines_gdf)
        result = _shortest_path(network, tuple(origin), tuple(destination))
        # Convert to serializable format
        path_coords = [[p[0], p[1]] for p in result['path']]
        if output_path and result.get('geometry'):
            import geopandas as gpd
            from shapely.geometry import LineString
            path_gdf = gpd.GeoDataFrame(
                [{'PATH_ID': 1, 'COST': result['cost'], 'geometry': result['geometry']}],
                crs=lines_gdf.crs
            )
            write_shapefile_safe(path_gdf, output_path, encoding='utf-8', logger_inst=logger)
        return _success_response({
            "result_path": output_path if output_path else None,
            "path_nodes": path_coords,
            "node_count": len(result['path']),
            "cost": result['cost'],
        })
    return _safe_execute(_impl)


@mcp.tool()
def closest_facility(
    lines_shp: str,
    incidents_shp: str,
    facilities_shp: str,
    k: int = 1
) -> dict:
    """
    最近设施分析，查找每个事件点最近的设施点。

    Args:
        lines_shp: 线要素Shapefile路径（构建网络图）
        incidents_shp: 事件点Shapefile路径
        facilities_shp: 设施点Shapefile路径
        k: 查找最近设施数量（默认1）

    Returns:
        最近设施结果，包含每个事件点的最近设施及代价
    """
    def _impl():
        for p in [lines_shp, incidents_shp, facilities_shp]:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")
        lines_gdf = read_shapefile_multi_encoding(lines_shp, logger_inst=logger)
        inc_gdf = read_shapefile_multi_encoding(incidents_shp, logger_inst=logger)
        fac_gdf = read_shapefile_multi_encoding(facilities_shp, logger_inst=logger)
        network = build_network_from_lines(lines_gdf)
        incidents = [(p.x, p.y) for p in inc_gdf.geometry.centroid]
        facilities = [(p.x, p.y) for p in fac_gdf.geometry.centroid]
        results = _closest_facility(network, incidents, facilities, k=k)
        return _success_response({
            "incident_count": len(incidents),
            "facility_count": len(facilities),
            "k": k,
            "results": _make_serializable(results),
        })
    return _safe_execute(_impl)


@mcp.tool()
def mosaic_rasters(
    raster_paths: list,
    output_path: str,
    method: str = "first"
) -> dict:
    """
    栅格镶嵌，将多个栅格合并为单一输出栅格。

    Args:
        raster_paths: 输入栅格文件路径列表
        output_path: 输出栅格文件路径
        method: 镶嵌方法，可选 'first'(优先第一个), 'last', 'mean', 'min', 'max'

    Returns:
        镶嵌结果，包含输出路径
    """
    def _impl():
        for p in raster_paths:
            if not os.path.exists(p):
                return _error_response(f"File not found: {p}")
        out = _mosaic_rasters(raster_paths, output_path, method=method)
        return _success_response({
            "result_path": out,
            "raster_count": len(raster_paths),
            "method": method,
        })
    return _safe_execute(_impl)


@mcp.tool()
def raster_vector_convert(
    input_path: str,
    output_path: str,
    direction: str = "raster_to_vector",
    params: Optional[dict] = None
) -> dict:
    """
    栅格与矢量互转，支持栅格转多边形和多边形转栅格。

    Args:
        input_path: 输入文件路径
        output_path: 输出文件路径
        direction: 转换方向，'raster_to_vector' 或 'vector_to_raster'
        params: 额外参数（可选）:
            - raster_to_vector: {"field_name": "VALUE"}
            - vector_to_raster: {"value_field": "FIELD", "template_raster": "path.tif"}

    Returns:
        转换结果，包含输出路径
    """
    def _impl():
        if not os.path.exists(input_path):
            return _error_response(f"File not found: {input_path}")
        p = params or {}
        if direction == 'raster_to_vector':
            field_name = p.get('field_name', 'VALUE')
            out = _raster_to_polygon(input_path, output_path, field_name=field_name)
        elif direction == 'vector_to_raster':
            value_field = p.get('value_field', '')
            template_raster = p.get('template_raster', '')
            if not value_field or not template_raster:
                return _error_response("vector_to_raster requires value_field and template_raster in params")
            if not os.path.exists(template_raster):
                return _error_response(f"Template raster not found: {template_raster}")
            out = _polygon_to_raster(input_path, value_field, template_raster, output_path)
        else:
            return _error_response(f"Unknown direction: {direction}. Use: raster_to_vector, vector_to_raster")
        return _success_response({
            "result_path": out,
            "direction": direction,
        })
    return _safe_execute(_impl)


@mcp.tool()
def batch_convert(
    input_dir: str,
    output_dir: str,
    target_format: str = "geojson"
) -> dict:
    """
    批量格式转换，将目录下所有Shapefile转换为指定格式。

    Args:
        input_dir: 输入目录路径
        output_dir: 输出目录路径
        target_format: 目标格式，可选 'geojson', 'gpkg', 'kml'

    Returns:
        批量转换结果，包含转换成功文件列表
    """
    def _impl():
        if not os.path.isdir(input_dir):
            return _error_response(f"Directory not found: {input_dir}")
        output_files = _batch_convert(input_dir, output_dir, target_format=target_format)
        return _success_response({
            "output_dir": output_dir,
            "target_format": target_format,
            "converted_count": len(output_files),
            "output_files": output_files,
        })
    return _safe_execute(_impl)


@mcp.tool()
def split_features(
    shp_path: str,
    split_field: str,
    output_dir: str
) -> dict:
    """
    按属性字段拆分要素，将不同类别的要素分别输出为独立Shapefile。

    Args:
        shp_path: 输入Shapefile路径
        split_field: 拆分字段名（分类型）
        output_dir: 输出目录路径

    Returns:
        拆分结果，包含输出文件列表和各类要素数
    """
    def _impl():
        if not os.path.exists(shp_path):
            return _error_response(f"File not found: {shp_path}")
        gdf = read_shapefile_multi_encoding(shp_path, logger_inst=logger)
        if gdf is None or gdf.empty:
            return _error_response(f"Failed to read or empty: {shp_path}")
        if split_field not in gdf.columns:
            return _error_response(f"Field '{split_field}' not found. Available: {[c for c in gdf.columns if c != 'geometry']}")
        output_files = _split_by_attribute(gdf, split_field, output_dir)
        return _success_response({
            "output_dir": output_dir,
            "split_field": split_field,
            "output_count": len(output_files),
            "output_files": output_files,
        })
    return _safe_execute(_impl)


# ==============================================================================
# Serialization helper
# ==============================================================================

def _make_serializable(obj):
    """Recursively convert numpy types and other non-serializable objects."""
    import numpy as np

    if obj is None:
        return None
    if isinstance(obj, dict):
        return {k: _make_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_serializable(item) for item in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, set):
        return list(obj)
    return obj


# ==============================================================================
# Entry point
# ==============================================================================

if __name__ == "__main__":
    logger.info("Starting ArcGIS Expert MCP Server...")
    mcp.run()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
arcgis_expert.scripts — Reusable Python tool library for GIS processing.

Submodules:
    gis_io          - Shapefile I/O with multi-encoding support
    geometry_ops    - Geometry purification, overlay, repair
    spatial_analysis- STRtree indexing, clipping, spatial join
    field_utils     - DBF field name truncation, attribute sanitization
    classification  - Remote sensing feature extraction and classification
    workflow        - High-level pipeline orchestration
    validators      - Data quality validation checks
    logging_utils   - Logging, timing, and utility functions
    buffer_analysis - Buffer creation (single, multi-ring, variable, negative)
    proximity       - Near-table, point distance, bearing analysis
    dissolve_ops    - Dissolve, eliminate small polygons, merge layers
    raster_analysis - Map algebra, zonal stats, reclassify, mosaic, rasterize
    terrain_analysis- DEM processing: slope, aspect, hillshade, watershed
    spatial_statistics- Hot spot, Moran's I, standard deviational ellipse
    interpolation   - IDW, kriging, spline, variogram
    cartography     - Choropleth, graduated symbols, web maps, heatmap
    format_converter- Shapefile/GeoJSON/GeoPackage/KML/CSV conversion
    topology        - Topology validation, gap/overlap/sliver detection
    network_analysis- Network graph, shortest path, service area
    selection       - Select by attribute/location, split by attribute
"""

# --- gis_io ---
from .gis_io import (
    read_shapefile_multi_encoding,
    write_shapefile_safe,
    read_shapefile_chunked,
    copy_prj,
)

# --- geometry_ops ---
from .geometry_ops import (
    purify_geometry,
    safe_overlay,
    merge_boundaries,
    repair_geometries,
)

# --- spatial_analysis ---
from .spatial_analysis import (
    build_spatial_index,
    find_best_match,
    clip_by_boundary,
    spatial_join_safe,
)

# --- field_utils ---
from .field_utils import (
    safe_dbf_name,
    safe_string_value,
    sanitize_attributes,
    validate_field_schema,
    safe_rename_columns,
)

# --- classification ---
from .classification import (
    extract_features_basic,
    extract_features_enhanced,
    classify_random_forest,
    classify_kmeans,
    evaluate_accuracy,
)

# --- workflow ---
from .workflow import (
    village_clip_workflow,
    patch_fusion_workflow,
    village_name_workflow,
    quality_check_workflow,
)

# --- validators ---
from .validators import (
    check_geometry_count,
    check_crs,
    check_field_schema,
    check_village_names,
)

# --- logging_utils ---
from .logging_utils import (
    create_dual_logger,
    timer_context,
    unique_file_path,
    data_quality_stats,
    enable_force_flush,
)

# --- buffer_analysis ---
from .buffer_analysis import (
    create_buffer,
    create_multi_ring_buffer,
    create_variable_buffer,
    negative_buffer,
)

# --- proximity ---
from .proximity import (
    calculate_near_table,
    point_distance,
    generate_near_table,
)

# --- dissolve_ops ---
from .dissolve_ops import (
    dissolve_with_stats,
    eliminate_small_polygons,
    merge_layers,
)

# --- raster_analysis ---
from .raster_analysis import (
    raster_calculator,
    zonal_statistics,
    reclassify_raster,
    euclidean_distance_raster,
    mosaic_rasters,
    raster_to_polygon,
    polygon_to_raster,
    focal_statistics,
    conditional_raster,
)

# --- terrain_analysis ---
from .terrain_analysis import (
    calculate_slope,
    calculate_aspect,
    calculate_hillshade,
    generate_contours,
    flow_direction,
    flow_accumulation,
    delineate_watershed,
)

# --- spatial_statistics ---
from .spatial_statistics import (
    hot_spot_analysis,
    spatial_autocorrelation,
    local_moran,
    standard_deviational_ellipse,
    mean_center,
)

# --- interpolation ---
from .interpolation import (
    idw_interpolation,
    ordinary_kriging,
    universal_kriging,
    spline_interpolation,
    compute_variogram,
)

# --- cartography ---
from .cartography import (
    plot_choropleth,
    plot_graduated_symbols,
    create_web_map,
    classify_values,
    create_heatmap,
)

# --- format_converter ---
from .format_converter import (
    shp_to_geojson,
    geojson_to_shp,
    shp_to_geopackage,
    geopackage_to_shp,
    csv_to_spatial,
    spatial_to_csv,
    shp_to_kml,
    batch_convert,
    read_gdb,
)

# --- topology ---
from .topology import (
    validate_topology,
    detect_gaps,
    detect_overlaps,
    detect_slivers,
    generate_topology_report,
)

# --- network_analysis ---
from .network_analysis import (
    build_network_from_lines,
    shortest_path,
    closest_facility,
    service_area,
)

# --- selection ---
from .selection import (
    select_by_attribute,
    select_by_location,
    split_by_attribute,
)

__all__ = [
    # gis_io
    'read_shapefile_multi_encoding',
    'write_shapefile_safe',
    'read_shapefile_chunked',
    'copy_prj',
    # geometry_ops
    'purify_geometry',
    'safe_overlay',
    'merge_boundaries',
    'repair_geometries',
    # spatial_analysis
    'build_spatial_index',
    'find_best_match',
    'clip_by_boundary',
    'spatial_join_safe',
    # field_utils
    'safe_dbf_name',
    'safe_string_value',
    'sanitize_attributes',
    'validate_field_schema',
    'safe_rename_columns',
    # classification
    'extract_features_basic',
    'extract_features_enhanced',
    'classify_random_forest',
    'classify_kmeans',
    'evaluate_accuracy',
    # workflow
    'village_clip_workflow',
    'patch_fusion_workflow',
    'village_name_workflow',
    'quality_check_workflow',
    # validators
    'check_geometry_count',
    'check_crs',
    'check_field_schema',
    'check_village_names',
    # logging_utils
    'create_dual_logger',
    'timer_context',
    'unique_file_path',
    'data_quality_stats',
    'enable_force_flush',
    # buffer_analysis
    'create_buffer',
    'create_multi_ring_buffer',
    'create_variable_buffer',
    'negative_buffer',
    # proximity
    'calculate_near_table',
    'point_distance',
    'generate_near_table',
    # dissolve_ops
    'dissolve_with_stats',
    'eliminate_small_polygons',
    'merge_layers',
    # raster_analysis
    'raster_calculator',
    'zonal_statistics',
    'reclassify_raster',
    'euclidean_distance_raster',
    'mosaic_rasters',
    'raster_to_polygon',
    'polygon_to_raster',
    'focal_statistics',
    'conditional_raster',
    # terrain_analysis
    'calculate_slope',
    'calculate_aspect',
    'calculate_hillshade',
    'generate_contours',
    'flow_direction',
    'flow_accumulation',
    'delineate_watershed',
    # spatial_statistics
    'hot_spot_analysis',
    'spatial_autocorrelation',
    'local_moran',
    'standard_deviational_ellipse',
    'mean_center',
    # interpolation
    'idw_interpolation',
    'ordinary_kriging',
    'universal_kriging',
    'spline_interpolation',
    'compute_variogram',
    # cartography
    'plot_choropleth',
    'plot_graduated_symbols',
    'create_web_map',
    'classify_values',
    'create_heatmap',
    # format_converter
    'shp_to_geojson',
    'geojson_to_shp',
    'shp_to_geopackage',
    'geopackage_to_shp',
    'csv_to_spatial',
    'spatial_to_csv',
    'shp_to_kml',
    'batch_convert',
    'read_gdb',
    # topology
    'validate_topology',
    'detect_gaps',
    'detect_overlaps',
    'detect_slivers',
    'generate_topology_report',
    # network_analysis
    'build_network_from_lines',
    'shortest_path',
    'closest_facility',
    'service_area',
    # selection
    'select_by_attribute',
    'select_by_location',
    'split_by_attribute',
]

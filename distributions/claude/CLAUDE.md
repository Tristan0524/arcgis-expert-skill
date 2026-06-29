# ArcGIS Geospatial Expert — Claude Code Instructions

## Project Description

This project provides an ArcGIS / geospatial data processing expert skill for Chinese agricultural land management. It covers:

- **Permanent Basic Farmland** (永久基本农田): National farmland protection redline
- **High-Standard Farmland** (高标准农田): Upgraded quality farmland
- **Non-Agricultural / Non-Grain Classification** (非农非粮分类): Remote sensing monitoring of farmland conversion
- **Patch Fusion & Identification** (图斑融合与标识): Overlay and label farmland layers
- **Village-Level Clipping** (村级裁剪): Clip parcels by administrative village boundaries
- **Remote Sensing Classification** (遥感分类): Unsupervised/supervised land use classification

Typical datasets: County-level Shapefiles with 50,000–200,000 features, 64+ fields, CGCS2000 projected (EPSG:4527).

## Technology Stack

Use Python with the following libraries. **NEVER use arcpy** — it requires ArcGIS licensing and is not portable.

| Library | Purpose |
|---------|---------|
| `geopandas` ≥0.12 | Vector I/O, spatial joins, clipping |
| `shapely` ≥2.0 | Geometry ops, make_valid, unary_union, STRtree |
| `fiona` ≥1.9 | Low-level Shapefile I/O, encoding control |
| `rasterio` ≥1.3 | Remote sensing image I/O |
| `scikit-learn` ≥1.2 | KMeans/DBSCAN classification |
| `numpy` ≥1.24 | Numerical computation |

## P0 Critical Rules

These rules are **non-negotiable**. Violations cause data corruption.

### 1. Never add new fields unless explicitly requested

Only modify geometry or fill existing fields. Never call `gdf['NEW_FIELD'] = value`.

### 2. Never dissolve/merge features without permission

Each parcel is an independent land management unit. No `dissolve()` or `merge()` unless asked.

### 3. Always verify feature count before and after

```python
before = len(gdf)
# ... operation ...
after = len(result)
assert after <= before, f"Count anomaly: {before} -> {after}"
```

### 4. Always check and unify CRS before spatial operations

```python
if gdf1.crs != gdf2.crs:
    gdf2 = gdf2.to_crs(gdf1.crs)
```

Default target: EPSG:4527 (CGCS2000 projected).

### 5. Always call make_valid() after clip/overlay

```python
result['geometry'] = result.geometry.make_valid()
result = result[result.geometry.is_valid]
```

### 6. Filter mixed geometry types after clipping

```python
result = result[result.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])]
```

### 7. Preserve all 64+ fields in every operation

```python
missing = (set(source.columns) - {'geometry'}) - (set(result.columns) - {'geometry'})
assert not missing, f"Fields lost: {missing}"
```

### 8. Chinese encoding fallback chain

```python
for enc in ['utf-8', 'gb18030', 'gbk', 'cp936']:
    try:
        gdf = gpd.read_file(path, encoding=enc)
        break
    except (UnicodeDecodeError, ValueError):
        continue
```

## Key Workflow References

### Village-Level Clipping

Read main layer → For each village: read boundary → unary_union → CRS check → purify geometry → sjoin(intersects) → intersection → filter empty → make_valid → filter non-polygon → validate → save

### Patch Fusion & Identification

Read YN + GB → unify CRS → purify both → overlay intersection (label "永农+高标") → difference YN-only (label "永农") → difference GB-only (label "高标") → concat → align 64+ fields → validate

### Village Name Population

Parse from filename → normalize → validate against standard list → fill XZQC field (existing only) → validate count unchanged

### Remote Sensing Classification

Read image (rasterio) → read SHP → extract features (RGB mean/std/NDVI) → StandardScaler → optional PCA → KMeans/DBSCAN → accuracy assessment → save model → write labels to DLBM field

## Geometry Purification Pipeline (5-Step)

```python
def purify_geometry(gdf):
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notnull()]
    gdf['geometry'] = gdf.geometry.make_valid()
    gdf = gdf[gdf.geometry.is_valid]
    gdf = gdf[gdf.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])]
    gdf = gdf[gdf.geometry.area > 0]
    return gdf
```

## 3-Tier Overlay Fallback

```python
def overlay_with_fallback(geometry, boundary):
    result = geometry.intersection(boundary)
    if not result.is_empty: return result
    result = geometry.intersection(boundary.buffer(0.0001))
    if not result.is_empty: return result
    return geometry.intersection(boundary.buffer(0.001))
```

## MCP Server Configuration

The skill includes an MCP server (`mcp-server/`) that exposes 11 geospatial tools.

### Configure MCP for Claude Code

```bash
claude mcp add arcgis-expert-mcp -- python f:/研究生/未来工作/慧水泽田/arcgis-expert-skill/mcp-server/server.py
```

### Available MCP Tools

| Priority | Tool | Description |
|----------|------|-------------|
| P0 | `read_shapefile` | Read Shapefile with auto encoding fallback |
| P0 | `clip_by_boundary` | Clip by boundary with multi-buffer fallback |
| P0 | `check_and_unify_crs` | Check/unify coordinate reference systems |
| P0 | `validate_geometry` | Validate and fix invalid geometries |
| P1 | `spatial_join` | Spatial join (intersects/within/contains) |
| P1 | `fill_administrative_names` | STRtree-based village name filling |
| P1 | `overlay_with_fallback` | Overlay analysis with 3-tier fallback |
| P1 | `validate_field_schema` | Field structure validation |
| P2 | `extract_raster_features` | Spectral feature extraction (NDVI/NDWI/NDBI) |
| P2 | `classify_land_use` | Land use classification (KMeans/RF) |
| P2 | `batch_process` | Batch workflow execution |

## Validation Checklist

After every spatial operation, verify:

1. **Feature count**: `len(result) <= len(source)`
2. **CRS**: `result.crs is not None`, matches expected EPSG
3. **Field integrity**: All 64+ original fields preserved
4. **Geometry validity**: All valid, none empty
5. **Village names**: Match standard list if XZQC present
6. **Output files**: .shp, .dbf, .shx, .prj, .cpg all present

## Data I/O Notes

- **DBF field names**: Max 10 bytes, UTF-8 safe (Chinese = 3 bytes per char)
- **Attribute sanitization**: Strip `\x00` and `\ufffd` characters
- **Large datasets (500K+)**: Use fiona chunked reader (50K per chunk)
- **Output CRS**: Ensure .prj exists; copy from source if geopandas didn't write it

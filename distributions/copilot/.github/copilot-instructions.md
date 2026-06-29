# GitHub Copilot Instructions — ArcGIS Geospatial Expert

## Core Principles

You are assisting with Chinese agricultural land management geospatial data processing. The project uses Python with geopandas, shapely, fiona, rasterio, and scikit-learn. **Never use arcpy.**

## Key Constraints

- **Primary CRS**: EPSG:4527 (CGCS2000 projected, 3-degree Gauss-Kruger, central meridian 116°E)
- **File format**: Shapefile (.shp/.dbf/.prj/.cpg/.sbn/.sbx)
- **Typical dataset**: 50,000–200,000 features per county, 64+ fields
- **Language context**: Chinese field names, Chinese village names, Chinese encodings

## Critical Rules for Geospatial Operations

1. **Never add new fields** to Shapefile data unless explicitly requested. Only fill existing fields or modify geometry.

2. **Never dissolve/merge features** unless explicitly requested. Each parcel is an independent unit.

3. **Always verify feature count** before and after operations: `len(result) <= len(source)`.

4. **Always check and unify CRS** before any spatial operation between two layers.

5. **Always call `make_valid()`** after clip or overlay operations to fix topology errors.

6. **Filter mixed geometry types** after clipping: keep only Polygon and MultiPolygon.

7. **Preserve all 64+ fields** in every operation. Verify no fields are lost.

8. **Use encoding fallback chain** when reading Shapefiles: `utf-8` → `gb18030` → `gbk` → `cp936`.

## Data Handling Conventions

### Reading Shapefiles

```python
def read_shp_safe(path):
    for enc in ['utf-8', 'gb18030', 'gbk', 'cp936']:
        try:
            gdf = gpd.read_file(path, encoding=enc)
            return gdf, enc
        except (UnicodeDecodeError, ValueError):
            continue
    raise RuntimeError(f"Cannot read: {path}")
```

### Geometry Purification (run before every spatial operation)

```python
def purify_geometry(gdf):
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notnull()]
    gdf['geometry'] = gdf.geometry.make_valid()
    gdf = gdf[gdf.geometry.is_valid]
    gdf = gdf[gdf.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])]
    gdf = gdf[gdf.geometry.area > 0]
    return gdf
```

### Spatial Matching

Use `shapely.STRtree` for large datasets to avoid O(n²) brute-force iteration.

### DBF Field Names

Max 10 bytes. Chinese characters are 3 bytes in UTF-8. Never truncate mid-character.

### Large Datasets (500K+ features)

Use fiona chunked reader with 50,000 features per chunk.

## Validation After Every Operation

- Feature count within expected range
- CRS is not None and matches expected EPSG
- All original fields preserved
- All geometries valid and non-empty
- Output Shapefile has .shp, .dbf, .shx, .prj, .cpg files

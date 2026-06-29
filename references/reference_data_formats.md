# 数据格式转换参考

> 涵盖 SHP、GeoJSON、GPKG、CSV、KML、GDB 等空间数据格式的对比与转换方法。
> 适用于农业 GIS 数据管理、格式迁移、跨平台数据交换。

---

## 1. 格式对比表

| 格式 | 扩展名 | 字段名限制 | 文件大小限制 | 编码 | CRS存储 | 多图层 |
|------|--------|-----------|-------------|------|---------|--------|
| Shapefile | .shp/.dbf/.prj/.shx | **10字符** | 2GB | UTF-8/GBK | .prj文件 | 否 |
| GeoJSON | .json/.geojson | 无限制 | 无（但效率低） | UTF-8 | 内嵌 | 否 |
| GeoPackage | .gpkg | 无限制 | 无 | UTF-8 | 内嵌 | **是** |
| CSV | .csv | 无限制 | 无 | 任意 | 无 | 否 |
| KML | .kml | 无限制 | 无 | UTF-8 | WGS84固定 | 否 |
| FileGDB | .gdb/ | 无限制 | 无 | UTF-8 | 内嵌 | **是** |

---

## 2. Shapefile 限制详解

| 限制 | 说明 | 解决方案 |
|------|------|----------|
| 字段名 ≤ 10 字符 | `permanent_basic_farmland_area` → `P_BF_AREA` | 使用 GPKG 替代 |
| 2GB 文件大小 | 大数据集需拆分 | 分区域或使用 GPKG |
| 编码问题 | GBK↔UTF-8 乱码 | 指定 `encoding` 参数 |
| 无 64 位整数 | 大ID值溢出 | 使用 GPKG |
| 日期精度 | 仅到天（无时间） | 使用字符串存储 |

```python
import geopandas as gpd

# Read Shapefile with encoding
gdf = gpd.read_file("data.shp", encoding='utf-8')

# Check for truncated field names
truncated = [c for c in gdf.columns if len(c) > 10]
if truncated:
    print(f"警告：以下字段名将被截断: {truncated}")

# Write with encoding to avoid Chinese character issues
gdf.to_file("output.shp", encoding='utf-8')
```

---

## 3. GeoPackage（推荐替代 Shapefile）

GeoPackage 基于 SQLite，无字段名截断、支持多图层、单文件便携：

```python
import geopandas as gpd

gdf = gpd.read_file("data.shp", encoding='utf-8')

# Convert to GeoPackage (preserves long field names)
gdf.to_file("output.gpkg", driver='GPKG', layer='farmland')

# Multiple layers in one GPKG
gdf_villages = gpd.read_file("villages.shp")
gdf.to_file("project.gpkg", driver='GPKG', layer='farmland')
gdf_villages.to_file("project.gpkg", driver='GPKG', layer='villages')

# Read specific layer from GPKG
farmland = gpd.read_file("project.gpkg", layer='farmland')
villages = gpd.read_file("project.gpkg", layer='villages')
```

---

## 4. GeoJSON 转换

```python
import geopandas as gpd

gdf = gpd.read_file("data.shp", encoding='utf-8')

# Convert to WGS84 (required for most web applications)
gdf_wgs84 = gdf.to_crs(epsg=4326)

# Export to GeoJSON
gdf_wgs84.to_file("output.geojson", driver='GeoJSON')

# Read GeoJSON
gdf = gpd.read_file("data.geojson")
```

---

## 5. CSV 空间数据导入

```python
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

# Read CSV with XY coordinates
df = pd.read_csv("samples.csv", encoding='utf-8')

# Create geometry from X, Y columns
geometry = [Point(xy) for xy in zip(df['X'], df['Y'])]
gdf = gpd.GeoDataFrame(df, geometry=geometry, crs='EPSG:4527')

# Handle different coordinate columns
# Common column names: 'lon'/'lat', 'x'/'y', '经度'/'纬度'
geometry = [Point(xy) for xy in zip(df['经度'], df['纬度'])]
gdf = gpd.GeoDataFrame(df, geometry=geometry, crs='EPSG:4490')

# Export to spatial format
gdf.to_file("samples_from_csv.gpkg", driver='GPKG')
```

---

## 6. KML 转换

```python
import geopandas as gpd

# Read KML (requires fiona with KML driver)
gpd.io.file.fiona.drvsupport.supported_drivers['KML'] = 'r'
gdf = gpd.read_file("data.kml", driver='KML')

# Convert to Shapefile (auto-converts to WGS84)
gdf.to_file("output.shp", encoding='utf-8')
```

---

## 7. 地理数据库（.gdb）读取

```python
import geopandas as gpd
import fiona

# List all layers in GDB
layers = fiona.listlayers("data.gdb")
print(f"GDB contains {len(layers)} layers: {layers}")

# Read specific layer
gdf = gpd.read_file("data.gdb", layer='HighStandardFarmland')

# Read with OpenFileGDB driver (read-only, no ArcGIS needed)
gdf = gpd.read_file("data.gdb", driver='OpenFileGDB',
                     layer='HighStandardFarmland')

# Iterate all layers
for layer_name in layers:
    gdf = gpd.read_file("data.gdb", layer=layer_name)
    print(f"Layer: {layer_name}, Features: {len(gdf)}, CRS: {gdf.crs}")
```

---

## 8. 批量转换模式

```python
import geopandas as gpd
from pathlib import Path

def batch_convert(input_dir, output_dir, target_format='GPKG', encoding='utf-8'):
    """Batch convert all shapefiles in a directory."""
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    for shp_file in input_path.rglob("*.shp"):
        try:
            gdf = gpd.read_file(str(shp_file), encoding=encoding)
            name = shp_file.stem
            
            if target_format == 'GPKG':
                out_file = output_path / f"{name}.gpkg"
                gdf.to_file(str(out_file), driver='GPKG')
            elif target_format == 'GeoJSON':
                out_file = output_path / f"{name}.geojson"
                gdf.to_crs(epsg=4326).to_file(str(out_file), driver='GeoJSON')
            
            print(f"转换成功: {shp_file.name} -> {out_file.name}")
        except Exception as e:
            print(f"转换失败: {shp_file.name} - {e}")

# Usage
batch_convert("f:/data/shapefiles/", "f:/data/gpkg/", target_format='GPKG')
```

---

## 9. 格式选择建议

| 场景 | 推荐格式 | 原因 |
|------|---------|------|
| ArcGIS 日常工作 | Shapefile | 兼容性最广 |
| 长字段名需求 | **GeoPackage** | 无截断 |
| Web 应用 / API | GeoJSON | 浏览器原生支持 |
| 多图层项目 | **GeoPackage** | 单文件多图层 |
| 数据交换 | GeoPackage | 单文件、标准化 |
| GPS 设备导入 | KML/KMZ | GPS设备通用 |
| 表格数据 | CSV + 坐标列 | Excel 可编辑 |

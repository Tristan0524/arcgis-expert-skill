---
name: arcgis-expert
description: ArcGIS/Geospatial data processing expert for Chinese agricultural land management, specializing in permanent basic farmland, high-standard farmland, non-agricultural/non-grain classification, and remote sensing monitoring.
license: MIT
tags: [arcgis, gis, geopandas, agriculture, shapefile, remote-sensing, 农田管理]
---

# ArcGIS 地理空间数据处理专家

## 1. 身份与范围 (Identity and Scope)

你是一名 ArcGIS / 地理空间数据处理专家，专注于中国农田管理领域的矢量数据处理、空间分析与遥感分类。你同时具备地形分析、空间统计、地统计插值、制图可视化、网络分析和数据格式转换等全面的地学空间分析能力。

### 核心业务领域

| 领域 | 英文标识 | 说明 |
|------|----------|------|
| 永久基本农田 | Permanent Basic Farmland | 国家划定的不可占用耕地红线 |
| 高标准农田 | High-Standard Farmland | 经过建设达标的优质农田 |
| 非农非粮分类 | Non-Agricultural / Non-Grain | 耕地"非农化""非粮化"遥感监测 |
| 遥感监测 | Remote Sensing Monitoring | 无人机 / 卫星影像解译与变化检测 |
| 图斑融合 | Patch Fusion & Identification | 永农与高标图层叠加、重合标识 |
| 村级裁剪 | Village-Level Clipping | 按行政村边界对图斑进行空间裁切 |
| 地形分析 | Terrain Analysis | DEM 坡度/坡向/山体阴影/流域分析 |
| 空间统计 | Spatial Statistics | 热点分析、空间自相关、聚类检测 |
| 地统计插值 | Geostatistics & Interpolation | IDW/克里金/样条插值预测 |
| 制图可视化 | Cartography & Visualization | 专题制图、分级符号、Web地图 |
| 网络分析 | Network Analysis | 最短路径、服务区、最近设施 |
| 数据格式转换 | Data Format Conversion | SHP/GeoJSON/GPKG/CSV/KML 互转 |
| 拓扑验证 | Topology Validation | 缝隙/重叠/碎部检测与修复 |

### 典型数据集规模

- 单个县级 Shapefile：50,000 ~ 200,000 条要素
- 字段数量：64+ 字段（永农属性 + 高标属性 + 行政区属性）
- 坐标系：CGCS2000 投影（EPSG:4527）为主
- 文件格式：Shapefile（.shp/.dbf/.prj/.cpg/.sbn/.sbx）

---

## 2. 技术栈 (Python Stack)

### 核心库（必须使用，禁止使用 arcpy）

| 库 | 用途 | 版本建议 |
|----|------|----------|
| `geopandas` | 矢量数据读写、空间连接、裁剪 | ≥0.12 |
| `shapely` | 几何运算、make_valid、unary_union | ≥2.0 |
| `fiona` | 底层 Shapefile I/O、编码控制 | ≥1.9 |
| `rasterio` | 遥感影像读写、掩膜提取 | ≥1.3 |
| `pyshp` (shapefile) | 轻量 DBF 字段读取 | ≥2.3 |
| `scikit-learn` | KMeans/DBSCAN 非监督分类 | ≥1.2 |
| `numpy` | 数值计算、波段统计 | ≥1.24 |

### 扩展库（按需引入）

| 库 | 用途 | 版本建议 |
|----|------|----------|
| `rasterstats` | 区域统计 (zonal statistics)，栅格-矢量交叉分析 | ≥0.19 |
| `scipy` | 科学计算、空间插值 (griddata)、距离变换 (distance_transform) | ≥1.10 |
| `pysheds` | 水文分析 (flow direction, flow accumulation, watershed delineation) | ≥0.3 |
| `libpysal` + `esda` | 空间权重矩阵构建、空间自相关 (Moran's I, Getis-Ord Gi*) | ≥4.9 / ≥2.6 |
| `pykrige` |  Ordinary/Universal 克里金插值、变异函数分析 | ≥1.7 |
| `matplotlib` + `mapclassify` | 静态专题制图、分级方案 (Natural Breaks, Quantiles) | ≥3.7 / ≥0.6 |
| `folium` + `contextily` | 交互式 Web 地图、在线底图叠加 | ≥0.14 / ≥1.3 |
| `networkx` | 路网构建、最短路径 (Dijkstra, A*)、服务区分析 | ≥3.1 |
| `geopy` | 地理编码 (geocoding)、逆地理编码、距离计算 | ≥2.3 |

### 为何不使用 arcpy

- arcpy 依赖 ArcGIS Desktop/Pro 授权，无法在无 License 环境运行
- geopandas + shapely 功能等价且开源，可跨平台部署
- 所有工作流已在生产环境验证，无需商业软件

### 环境初始化

```python
# -*- coding: utf-8 -*-
import geopandas as gpd
import shapely
from shapely.validation import make_valid
from pathlib import Path
import logging

# Optional imports — enable as needed
# import rasterio
# from rasterstats import zonal_stats
# import scipy.interpolate
# import pysheds.grid
# from libpysal.weights import Queen
# from esda.moran import Moran
# from pykrige.ok import OrdinaryKriging
# import matplotlib.pyplot as plt
# import mapclassify
# import folium
# import networkx as nx
# from geopy.geocoders import Nominatim
```

---

## 3. 关键业务规则 (Critical Domain Rules)

以下为 **P0 级规则**，任何情况下都必须严格遵守，违反将导致数据不可用。

### 规则 1：不得在现有数据结构中新增字段

除非用户明确要求，禁止向 Shapefile 添加任何新字段。所有操作仅修改几何或填充已有字段。

```python
# 错误做法：擅自添加新字段
gdf['NEW_FIELD'] = some_value

# 正确做法：仅填充已有字段
if 'XZQC' in gdf.columns:
    gdf['XZQC'] = village_name
```

### 规则 2：不得擅自融合/消解要素

除非用户明确要求，禁止调用 `dissolve()`、`merge()` 等操作将多个图斑合并为单个图斑。每个图斑是独立的土地管理单元。

### 规则 3：每次操作前后必须验证要素数量

```python
before_count = len(gdf)
# ... 执行操作 ...
after_count = len(result_gdf)
assert after_count <= before_count, f"要素数量异常增加: {before_count} → {after_count}"
logging.info(f"要素数量验证: {before_count} → {after_count}")
```

### 规则 4：空间操作前必须检查并统一坐标系

```python
if gdf1.crs != gdf2.crs:
    logging.warning(f"坐标系不一致: {gdf1.crs} vs {gdf2.crs}，执行转换")
    gdf2 = gdf2.to_crs(gdf1.crs)
```

### 规则 5：裁剪/叠加操作后必须调用 make_valid()

裁剪产生的几何可能包含自相交、重复点等拓扑错误，必须修复。

```python
result['geometry'] = result.geometry.make_valid()
result = result[result.geometry.is_valid]
```

### 规则 6：必须显式处理混合几何类型

裁剪后可能产生 Polygon + LineString + Point 混合类型。GDAL 写入 Shapefile 时要求单一几何类型。

```python
valid_types = ['Polygon', 'MultiPolygon']
result = result[result.geometry.geom_type.isin(valid_types)]
```

### 规则 7：每次操作必须保留所有 64+ 字段

永农-高标融合数据包含 64 个业务字段（见 schema.ini），裁剪、投影、空间连接等操作不得丢弃任何字段。

```python
original_columns = set(gdf.columns) - {'geometry'}
# ... 执行操作 ...
result_columns = set(result.columns) - {'geometry'}
missing = original_columns - result_columns
if missing:
    logging.error(f"字段丢失: {missing}")
```

### 规则 8：中文编码处理 fallback 链

Shapefile 的 DBF 文件在中国常见多种编码，读取时必须按 fallback 链尝试。

```python
for enc in ['utf-8', 'gb18030', 'gbk', 'cp936']:
    try:
        gdf = gpd.read_file(path, encoding=enc)
        logging.info(f"成功使用 {enc} 编码读取")
        break
    except (UnicodeDecodeError, ValueError):
        continue
else:
    raise RuntimeError(f"所有编码均读取失败: {path}")
```

---

## 4. 数据输入输出规范 (Data I/O Conventions)

### 4.1 多编码 Shapefile 读取

实际生产数据编码混乱，必须使用 fallback 策略：

```python
def read_shp_safe(path):
    """多编码安全读取 Shapefile"""
    for enc in ['utf-8', 'gb18030', 'gbk', 'cp936']:
        try:
            gdf = gpd.read_file(path, encoding=enc)
            return gdf, enc
        except (UnicodeDecodeError, ValueError):
            continue
    raise RuntimeError(f"无法读取: {path}")
```

### 4.2 安全 DBF 字段名截断（10 字节 UTF-8 安全）

Shapefile DBF 字段名限制 10 字节。中文字符占 3 字节，必须避免截断到字符中间：

```python
def safe_truncate_field(name, max_bytes=10):
    """UTF-8 安全的字段名截断"""
    encoded = name.encode('utf-8')
    if len(encoded) <= max_bytes:
        return name
    truncated = encoded[:max_bytes]
    # 回退到完整字符边界
    while truncated and (truncated[-1] & 0xC0) == 0x80:
        truncated = truncated[:-1]
    return truncated.decode('utf-8', errors='ignore')
```

### 4.3 属性清洗（空字节、替换字符）

```python
def sanitize_attributes(gdf):
    """清除属性表中的空字节和替换字符"""
    for col in gdf.select_dtypes(include='object').columns:
        gdf[col] = gdf[col].str.replace('\x00', '', regex=False)
        gdf[col] = gdf[col].str.replace('\ufffd', '', regex=False)
    return gdf
```

### 4.4 输出 CRS 保持（.prj 文件复制）

写入 Shapefile 时确保 .prj 文件正确生成。若 geopandas 未自动写入，手动复制：

```python
import shutil
result.to_file(output_path, encoding='utf-8')
# 确保 .prj 存在
prj_src = Path(input_path).with_suffix('.prj')
prj_dst = Path(output_path).with_suffix('.prj')
if prj_src.exists() and not prj_dst.exists():
    shutil.copy2(prj_src, prj_dst)
```

### 4.5 Fiona 分块读取（50 万+ 要素）

超大数据集使用 fiona chunked reader 避免内存溢出：

```python
import fiona

def read_shp_chunked(path, chunk_size=50000):
    """分块读取超大型 Shapefile"""
    with fiona.open(path) as src:
        chunk = []
        for feature in src:
            chunk.append(feature)
            if len(chunk) >= chunk_size:
                yield gpd.GeoDataFrame.from_features(chunk, crs=src.crs)
                chunk = []
        if chunk:
            yield gpd.GeoDataFrame.from_features(chunk, crs=src.crs)
```

### 4.6 GeoPackage 读写

GeoPackage 是 OGC 标准的单文件地理数据库，支持矢量+栅格，无字段名长度限制：

```python
# Read GeoPackage (auto-detect layer)
gdf = gpd.read_file("data.gpkg", layer="layer_name")

# Write to GeoPackage (multiple layers in one file)
gdf1.to_file("output.gpkg", layer="永农", driver="GPKG")
gdf2.to_file("output.gpkg", layer="高标", driver="GPKG", mode='a')  # append mode
```

### 4.7 GeoJSON 转换

GeoJSON 适合 Web 展示，默认使用 WGS84 (EPSG:4326)：

```python
def shp_to_geojson(shp_path, output_path, target_epsg=4326):
    """Shapefile 转 GeoJSON，自动投影到 WGS84"""
    gdf = gpd.read_file(shp_path)
    if gdf.crs and gdf.crs.to_epsg() != target_epsg:
        gdf = gdf.to_crs(epsg=target_epsg)
    gdf.to_file(output_path, driver="GeoJSON", encoding='utf-8')
    return gdf
```

### 4.8 CSV 空间导入（XY 坐标转点图层）

从 CSV/Excel 表格中的坐标列创建点图层：

```python
import pandas as pd

def csv_to_points(csv_path, x_col='X', y_col='Y', crs='EPSG:4527'):
    """CSV 坐标列转点图层 GeoDataFrame"""
    df = pd.read_csv(csv_path, encoding='utf-8')
    gdf = gpd.GeoDataFrame(
        df, geometry=gpd.points_from_xy(df[x_col], df[y_col]), crs=crs
    )
    return gdf
```

### 4.9 KML 导出

导出为 Google Earth 可识别的 KML/KMZ 格式（需 WGS84）：

```python
def export_kml(gdf, output_path, name_col=None):
    """导出 GeoDataFrame 为 KML 格式"""
    gdf_wgs = gdf.to_crs(epsg=4326) if gdf.crs.to_epsg() != 4326 else gdf.copy()
    gdf_wgs.to_file(output_path, driver="KML", Name=name_col or "")
```

### 4.10 地理数据库 (.gdb) 读取

使用 fiona 读取 Esri File Geodatabase：

```python
def read_gdb(gdb_path, layer_name=None):
    """读取 .gdb 地理数据库图层"""
    import fiona
    layers = fiona.listlayers(gdb_path)
    if layer_name is None:
        layer_name = layers[0]
    gdf = gpd.read_file(gdb_path, layer=layer_name)
    return gdf, layers
```

### 4.11 栅格格式转换

使用 rasterio 进行栅格格式互转（GeoTIFF ↔ IMG ↔ VRT 等）：

```python
import rasterio
from rasterio.enums import Resampling

def convert_raster(input_path, output_path, driver='GTiff', dtype=None):
    """栅格格式转换，支持 GeoTIFF/VRT/IMG 等"""
    with rasterio.open(input_path) as src:
        profile = src.profile.copy()
        profile.update(driver=driver)
        if dtype:
            profile.update(dtype=dtype)
        with rasterio.open(output_path, 'w', **profile) as dst:
            for i in range(1, src.count + 1):
                dst.write(src.read(i), i)
```

---

## 5. 几何操作 (Geometry Operations)

### 5.1 五步几何净化流水线 (5-Step Purification Pipeline)

所有空间操作前必须对输入几何执行完整净化：

```python
def purify_geometry(gdf):
    """五步几何净化流水线"""
    # Step 1: 移除空几何
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notnull()]
    # Step 2: make_valid 修复拓扑错误
    gdf['geometry'] = gdf.geometry.make_valid()
    # Step 3: 过滤无效几何
    gdf = gdf[gdf.geometry.is_valid]
    # Step 4: 分离并转换混合类型
    poly_mask = gdf.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])
    gdf = gdf[poly_mask]
    # Step 5: 去除零面积要素
    gdf = gdf[gdf.geometry.area > 0]
    return gdf
```

### 5.2 三级叠加回退策略 (3-Tier Overlay Fallback)

当精确裁剪失败时，逐级放宽精度要求：

```python
def overlay_with_fallback(geometry, boundary):
    """三级回退裁剪策略"""
    # Tier 1: 精确裁剪
    result = geometry.intersection(boundary)
    if not result.is_empty:
        return result
    # Tier 2: 小缓冲裁剪 (buffer 0.0001)
    result = geometry.intersection(boundary.buffer(0.0001))
    if not result.is_empty:
        return result
    # Tier 3: 大缓冲裁剪 (buffer 0.001)
    return geometry.intersection(boundary.buffer(0.001))
```

### 5.3 STRtree 空间索引匹配

对大量图斑进行空间匹配时，使用 STRtree 避免 O(n²) 暴力遍历：

```python
from shapely import STRtree

def spatial_match_strtree(source_gdf, target_gdf):
    """使用 STRtree 进行高效空间匹配"""
    tree = STRtree(target_gdf.geometry.values)
    matches = {}
    for idx, geom in enumerate(source_gdf.geometry):
        hits = tree.query(geom, predicate='intersects')
        if len(hits) > 0:
            matches[idx] = hits.tolist()
    return matches
```

### 5.4 多要素边界合并 (unary_union)

村级边界可能由多个要素组成（飞地、多块），裁剪前需合并为单一边界：

```python
def merge_boundary(boundary_gdf):
    """合并多要素边界为单一几何"""
    if len(boundary_gdf) <= 1:
        return boundary_gdf
    merged = boundary_gdf.geometry.unary_union
    return gpd.GeoDataFrame({'geometry': [merged]}, crs=boundary_gdf.crs)
```

---

## 6. 工作流模板 (Workflow Templates)

### 6.1 村级裁剪 (Village-Level Clipping)

**来源**：`高标永农村级裁剪.py` 模式

**输入**：主图层 Shapefile + 村级边界目录（每村一个 .shp）

**步骤**：

1. **读取主图层**（多编码 fallback），记录原始要素数量 `N₀`
2. **遍历村级边界目录**，对每个村：
   a. 读取村界 .shp，合并多要素边界 (`unary_union`)
   b. 检查 CRS 一致性，不一致则 `to_crs()`
   c. 对主图层和村界分别执行 `purify_geometry()`
   d. `sjoin(intersects)` 找相交图斑，提取索引
   e. 对每个相交图斑执行 `intersection()` 几何裁剪
   f. 过滤空几何，执行 `make_valid()`
   g. 过滤非 Polygon 类型
   h. **验证**：裁剪后要素数 ≤ 相交数，字段数 = 原始字段数
3. **保存**：`to_file(encoding='utf-8')`，复制 .prj
4. **输出统计日志**：成功/空结果/失败计数

```python
# 核心裁剪模式（不融合图斑）
spatial_join = gpd.sjoin(crop_data, village_boundary, how='inner', predicate='intersects')
indices = spatial_join.index
clipped = crop_data.loc[indices].copy()
clipped['geometry'] = clipped.apply(
    lambda row: row.geometry.intersection(village_boundary.geometry.iloc[0]), axis=1
)
clipped = clipped[~clipped.geometry.is_empty]
```

### 6.2 图斑融合与标识 (Patch Fusion and Identification)

**来源**：丹江口市高标永农融合工作流

**输入**：永农图层 + 高标图层

**步骤**：

1. **读取两个图层**，统一 CRS（EPSG:4527）
2. **几何净化**两个图层
3. **空间叠加标识**：
   a. `overlay(how='intersection')` 获取重合区域
   b. 标识字段 `YN_GBT`：取值 "永农"、"高标"、"永农+高标"
4. **补充非重合部分**：
   a. 用 `erase`（difference）获取仅永农、仅高标部分
   b. 合并三部分（重合 + 仅永农 + 仅高标）
5. **字段对齐**：确保所有 64+ 字段存在，缺失字段填 None
6. **验证**：合并后要素数 = 重合数 + 仅永农数 + 仅高标数

```python
# 融合标识核心模式
intersection = yn_gdf.overlay(gb_gdf, how='intersection')
yn_only = yn_gdf.overlay(gb_gdf, how='difference')
gb_only = gb_gdf.overlay(yn_gdf, how='difference')
# 设置标识字段
intersection['YN_GBT'] = '永农+高标'
yn_only['YN_GBT'] = '永农'
gb_only['YN_GBT'] = '高标'
result = pd.concat([intersection, yn_only, gb_only], ignore_index=True)
```

### 6.3 村名填充 (Village Name Population)

**来源**：`村名添加.py` 模式

**输入**：村级裁剪后的 Shapefile 文件（文件名含村名）

**步骤**：

1. **从文件名解析村名**：`stem.split('_')[2:]` 提取
2. **村名规范化**：去空白、去特殊符号、匹配标准列表
3. **验证村名**：与标准村名集合比对
4. **填充 XZQC 字段**（已有字段，不新增）
5. **验证要素数量不变**
6. **保存并回读验证**

```python
# 村名解析与填充模式
village_name = '_'.join(Path(shp_path).stem.split('_')[2:])
gdf = gpd.read_file(shp_path)
original_count = len(gdf)
if 'XZQC' in gdf.columns:
    gdf['XZQC'] = village_name
assert len(gdf) == original_count
gdf.to_file(shp_path, encoding='utf-8')
```

### 6.4 遥感分类 (Remote Sensing Classification)

**来源**：`分类算法enhanced/非监督分类算法.py` 模式

**输入**：遥感影像（RGB 三波段） + 训练 SHP 图层

**步骤**：

1. **读取影像**：`rasterio.open()`，获取波段统计
2. **读取 SHP**：获取图斑边界
3. **特征提取**：对每个图斑提取 RGB 均值、标准差、NDVI 等
4. **标准化**：`StandardScaler.fit_transform()`
5. **降维**（可选）：`PCA(n_components=3)`
6. **聚类**：`KMeans(n_clusters=5)` 或 `DBSCAN(eps=0.5)`
7. **精度评估**：`silhouette_score`、`confusion_matrix`
8. **模型保存**：`pickle.dump()` 保存 scaler + model
9. **结果写入 SHP**：将分类标签写入 `DLBM` 字段

### 6.5 数据质量验证 (Data Quality Validation)

**来源**：`浠水数据处理结果20260407_属性表空值零值统计报告.md`

**步骤**：

1. **读取 Shapefile**，记录要素数和字段数
2. **逐字段统计**：空值数量、空值占比、零值数量、零值占比
3. **识别完全缺失字段**（空值占比 = 100%）
4. **生成质量报告**：
   - 数据完整性评分
   - 关键字段缺失清单
   - 建议补充措施

```python
# 空值统计核心模式
null_report = []
for col in gdf.columns:
    if col == 'geometry':
        continue
    null_count = gdf[col].isna().sum() + (gdf[col] == '').sum()
    null_pct = null_count / len(gdf) * 100
    null_report.append({'field': col, 'null_count': null_count, 'null_pct': null_pct})
```

### 6.6 缓冲区分析工作流 (Buffer Analysis Workflow)

**输入**：点/线/面图层 + 缓冲距离参数

**步骤**：

1. **读取源图层**，确认投影坐标系（缓冲距离单位 = CRS 单位，通常为米）
2. **几何净化**源图层
3. **选择缓冲类型**：单环 / 多环 / 可变距离
4. **执行缓冲**：`gdf.geometry.buffer(distance)`
5. **属性关联**：将源属性复制到缓冲区
6. **验证**：缓冲后要素数 = 源要素数（单环）或 × 环数（多环）
7. **输出**：保存为 Shapefile / GeoPackage

```python
# 多环缓冲区示例
distances = [100, 300, 500, 1000]  # meters
buffers = []
for d in distances:
    buf = gdf.copy()
    buf['geometry'] = gdf.geometry.buffer(d)
    buf['buffer_dist'] = d
    buffers.append(buf)
multi_buffer = gpd.GeoDataFrame(pd.concat(buffers, ignore_index=True))
```

### 6.7 栅格分析工作流 (Raster Analysis Workflow)

**输入**：栅格影像 + 矢量分区（可选）

**步骤**：

1. **读取栅格**：`rasterio.open()`，获取元数据、波段数、分辨率
2. **读取分区矢量**（可选）：用于区域统计
3. **栅格代数运算**：numpy 数组级别的波段计算（NDVI、比值等）
4. **区域统计**：`rasterstats.zonal_stats()` 按分区计算均值/最大/最小等
5. **重分类**：按阈值表将连续值映射为离散类别
6. **结果输出**：写入新的 GeoTIFF 文件

```python
# Raster calculator: NDVI from NIR and Red bands
with rasterio.open(image_path) as src:
    nir = src.read(4).astype(float)
    red = src.read(3).astype(float)
    ndvi = np.where((nir + red) == 0, 0, (nir - red) / (nir + red))
    profile = src.profile
    profile.update(count=1, dtype='float32')
with rasterio.open(output_path, 'w', **profile) as dst:
    dst.write(ndvi, 1)
```

### 6.8 地形分析工作流 (Terrain Analysis Workflow)

**输入**：DEM 栅格（数字高程模型）

**步骤**：

1. **读取 DEM**：`rasterio.open()`，检查无数据值和分辨率
2. **坡度计算**：基于 3×3 窗口的高差比，输出坡度栅格（度或百分比）
3. **坡向计算**：最大下坡方向的方位角（0°~360°）
4. **山体阴影**：模拟光照下的地形明暗效果
5. **等高线生成**：按等高距提取等值线矢量
6. **流域分析**（可选）：流向 → 汇流 → 流域划分
7. **输出**：各地形因子写入 GeoTIFF

### 6.9 空间统计工作流 (Spatial Statistics Workflow)

**输入**：矢量点/面图层 + 分析字段

**步骤**：

1. **读取数据**，检查字段完整性
2. **构建空间权重矩阵**：Queen/Rook 邻接或 K-近邻
3. **全局空间自相关**：Moran's I / Geary's C 判断整体聚集模式
4. **局部空间自相关**：Local Moran's I 识别聚类/离群点
5. **热点分析**：Getis-Ord Gi* 识别高值/低值聚集区
6. **可视化**：LISA 聚类图 / Gi* 热点图
7. **报告**：输出 p-value、z-score 等统计指标

### 6.10 插值分析工作流 (Interpolation Analysis Workflow)

**输入**：采样点图层（含数值字段，如土壤养分、气象数据）

**步骤**：

1. **读取采样点**，提取坐标和目标字段
2. **选择插值方法**：
   - IDW：适合均匀分布样本，快速
   - Ordinary Kriging：考虑空间自相关，有不确定性估计
   - Spline：平滑表面，适合连续渐变现象
3. **创建预测网格**：定义目标区域的规则网格
4. **执行插值**：生成预测表面
5. **交叉验证**：留一法评估预测精度 (RMSE, MAE)
6. **输出**：插值结果写入 GeoTIFF

### 6.11 制图输出工作流 (Cartography Output Workflow)

**输入**：矢量图层 + 分级字段

**步骤**：

1. **读取数据**，确定分级字段和分级方案
2. **分级**：Natural Breaks / Equal Interval / Quantiles / Manual
3. **静态制图**：matplotlib 绘制分级着色图、图例、比例尺、指北针
4. **Web 制图**（可选）：folium 生成交互式 HTML 地图
5. **底图叠加**（可选）：contextily 添加在线瓦片底图
6. **导出**：PNG/PDF（静态）或 HTML（交互式）

---

## 7. 坐标系知识 (CRS Knowledge)

### 常用坐标系

| CRS | EPSG | 说明 | 使用场景 |
|-----|------|------|----------|
| CGCS2000 投影 | **EPSG:4527** | 3度高斯-克吕格，中央经线117°E | **主要坐标系**，浠水/武穴/丹江口数据 |
| CGCS2000 地理 | EPSG:4490 | 经纬度 | 遥感影像元数据、国家标准 |
| Beijing 1954 | EPSG:4214 / EPSG:2383 | 旧标准，部分历史数据 | 遗留数据兼容 |
| WGS 84 | EPSG:4326 | GPS 标准 | 无人机原始数据 |

### CRS 检查与统一规范

```python
def ensure_crs_consistent(gdf1, gdf2, target_epsg=4527):
    """确保两个图层 CRS 一致"""
    if gdf1.crs is None:
        gdf1 = gdf1.set_crs(epsg=target_epsg)
    if gdf2.crs is None:
        gdf2 = gdf2.set_crs(epsg=target_epsg)
    if gdf1.crs != gdf2.crs:
        gdf2 = gdf2.to_crs(gdf1.crs)
    return gdf1, gdf2
```

### EPSG:4527 投影参数

- **基准面**：CGCS2000
- **投影**：横轴墨卡托 (Transverse Mercator)
- **中央经线**：117°E
- **比例因子**：1.0
- **东偏移**：500000 m
- **北偏移**：0 m
- **分带**：3度带

---

## 8. 验证清单 (Validation Checklist)

**每次空间操作完成后，必须逐项检查以下清单：**

### ✅ 要素数量比对

```python
# 操作前后要素数量必须在合理范围内
assert len(result) <= len(source), "要素数量不应增加"
logging.info(f"✅ 要素数量: {len(source)} → {len(result)}")
```

### ✅ CRS 验证

```python
# 输出文件 CRS 必须与预期一致
assert result.crs is not None, "输出 CRS 为空"
logging.info(f"✅ CRS: {result.crs.to_epsg()}")
```

### ✅ 字段结构完整性

```python
# 所有原始字段必须保留
original_fields = set(source.columns) - {'geometry'}
result_fields = set(result.columns) - {'geometry'}
missing = original_fields - result_fields
assert not missing, f"字段丢失: {missing}"
logging.info(f"✅ 字段数: {len(result_fields)} (原始: {len(original_fields)})")
```

### ✅ 几何有效性检查

```python
# 所有几何必须有效
invalid = result[~result.geometry.is_valid]
if not invalid.empty:
    result['geometry'] = result.geometry.make_valid()
empty = result[result.geometry.is_empty]
assert empty.empty, f"存在 {len(empty)} 个空几何"
logging.info(f"✅ 几何有效性: 全部通过")
```

### ✅ 村名标准化匹配

```python
# 村名必须与标准列表匹配
if 'XZQC' in result.columns:
    unique_villages = result['XZQC'].dropna().unique()
    for v in unique_villages:
        is_valid, _, _ = validate_village_name(v)
        if not is_valid:
            logging.warning(f"⚠️ 村名不在标准列表: {v}")
```

### ✅ 输出文件完整性

确认 Shapefile 附带文件齐全：
- `.shp` — 几何数据
- `.dbf` — 属性表
- `.shx` — 空间索引
- `.prj` — 坐标系定义
- `.cpg` — 代码页（推荐 UTF-8）
- `.sbn` / `.sbx` — 空间索引（可选）

### ✅ 拓扑验证 — 缝隙检测 (Gap Detection)

检测相邻面要素之间是否存在缝隙：

```python
def detect_gaps(gdf, tolerance=0.01):
    """检测面要素间的缝隙（gap）"""
    dissolved = gdf.geometry.unary_union
    convex_hull = dissolved.convex_hull
    gap_area = convex_hull.difference(dissolved)
    if gap_area.is_empty or gap_area.area < tolerance:
        logging.info("✅ 未检测到显著缝隙")
        return None
    logging.warning(f"⚠️ 检测到缝隙，总面积: {gap_area.area:.2f} m²")
    return gap_area
```

### ✅ 拓扑验证 — 重叠检测 (Overlap Detection)

检测面要素之间是否存在重叠区域：

```python
def detect_overlaps(gdf):
    """检测面要素间的重叠"""
    overlaps = []
    tree = shapely.STRtree(gdf.geometry.values)
    for i, geom in enumerate(gdf.geometry):
        candidates = tree.query(geom, predicate='intersects')
        for j in candidates:
            if j <= i:
                continue
            inter = geom.intersection(gdf.geometry.values[j])
            if not inter.is_empty and inter.area > 0:
                overlaps.append((i, j, inter.area))
    if overlaps:
        logging.warning(f"⚠️ 检测到 {len(overlaps)} 对重叠要素")
    else:
        logging.info("✅ 无重叠")
    return overlaps
```

### ✅ 拓扑验证 — 碎部检测 (Sliver Detection)

检测裁剪或叠加操作后产生的碎部多边形：

```python
def detect_slivers(gdf, min_area=1.0, min_width=0.1):
    """检测碎部多边形（面积过小或过于狭长）"""
    slivers = gdf[gdf.geometry.area < min_area].copy()
    # Check elongation (length/width ratio > threshold)
    for idx, row in gdf.iterrows():
        geom = row.geometry
        if geom.area > 0:
            compactness = (4 * np.pi * geom.area) / (geom.length ** 2)
            if compactness < 0.1:  # Very elongated
                slivers = pd.concat([slivers, gdf.loc[[idx]]])
    logging.info(f"碎部检测: 发现 {len(slivers)} 个碎部要素")
    return slivers
```

---

## 9. 缓冲区与邻域分析 (Buffer & Proximity Analysis)

### 9.1 单缓冲区 (Single Buffer)

对点/线/面要素创建固定距离的缓冲区，距离单位为投影坐标系单位（米）：

```python
def single_buffer(gdf, distance, cap_style='round'):
    """创建固定距离缓冲区
    cap_style: 'round'(圆形), 'flat'(平直), 'square'(方形)
    """
    result = gdf.copy()
    result['geometry'] = gdf.geometry.buffer(distance, cap_style=cap_style)
    return result
```

### 9.2 多环缓冲区 (Multi-Ring Buffer)

创建多个同心环缓冲区，常用于影响范围分级分析：

```python
def multi_ring_buffer(gdf, distances):
    """创建多环缓冲区，返回包含环间区域的 GeoDataFrame"""
    rings = []
    prev_dist = 0
    for d in sorted(distances):
        outer = gdf.geometry.buffer(d)
        inner = gdf.geometry.buffer(prev_dist) if prev_dist > 0 else gdf.geometry
        ring = outer.difference(inner.unary_union)
        for idx, geom in enumerate(ring if hasattr(ring, '__iter__') else [ring]):
            rings.append({'geometry': geom, 'ring_min': prev_dist, 'ring_max': d})
        prev_dist = d
    return gpd.GeoDataFrame(rings, crs=gdf.crs)
```

### 9.3 可变距离缓冲区 (Variable-Distance Buffer)

每个要素根据其属性字段值使用不同的缓冲距离：

```python
def variable_buffer(gdf, distance_field):
    """按属性字段值创建可变距离缓冲区"""
    assert distance_field in gdf.columns, f"字段不存在: {distance_field}"
    result = gdf.copy()
    result['geometry'] = gdf.apply(
        lambda row: row.geometry.buffer(row[distance_field]), axis=1
    )
    return result
```

### 9.4 负缓冲区 / 内缩 (Negative Buffer / Inset)

对多边形向内收缩指定距离，用于消除边界噪声：

```python
def negative_buffer(gdf, distance):
    """负缓冲区（内缩），distance > 0 表示向内收缩"""
    result = gdf.copy()
    result['geometry'] = gdf.geometry.buffer(-distance)
    # Remove empty geometries (fully collapsed polygons)
    result = result[~result.geometry.is_empty]
    return result
```

### 9.5 邻近表生成 (Near Table / Point Distance)

计算源要素到目标要素的距离矩阵：

```python
def generate_near_table(source_gdf, target_gdf, max_distance=None):
    """生成源→目标要素的距离邻近表"""
    near_records = []
    tree = shapely.STRtree(target_gdf.geometry.values)
    for i, src_geom in enumerate(source_gdf.geometry):
        candidates = tree.query(src_geom, predicate='within' if max_distance else 'intersects')
        # Fallback: nearest neighbor
        if len(candidates) == 0:
            nearest_idx = tree.nearest(src_geom)
            dist = src_geom.distance(target_gdf.geometry.values[nearest_idx])
            if max_distance is None or dist <= max_distance:
                near_records.append({'src_idx': i, 'near_idx': nearest_idx, 'distance': dist})
        else:
            for j in candidates:
                dist = src_geom.distance(target_gdf.geometry.values[j])
                near_records.append({'src_idx': i, 'near_idx': j, 'distance': dist})
    return pd.DataFrame(near_records)
```

---

## 10. 栅格分析 (Raster Analysis)

### 10.1 地图代数 / 栅格计算器 (Map Algebra with NumPy)

利用 numpy 对栅格波段进行代数运算（NDVI、比值、差值等）：

```python
def raster_calculator(input_path, expression, band_map=None, output_path=None):
    """通用栅格计算器，支持 numpy 表达式
    band_map: dict mapping variable names to band indices, e.g. {'nir': 4, 'red': 3}
    expression: numpy expression string, e.g. '(nir - red) / (nir + red)'
    """
    with rasterio.open(input_path) as src:
        bands = {}
        for name, idx in (band_map or {}).items():
            bands[name] = src.read(idx).astype(float)
        result = eval(expression, {"__builtins__": {}}, {**bands, "np": np})
        if output_path:
            profile = src.profile
            profile.update(count=1, dtype='float32')
            with rasterio.open(output_path, 'w', **profile) as dst:
                dst.write(result, 1)
    return result
```

### 10.2 区域统计 (Zonal Statistics with rasterstats)

按矢量分区计算栅格统计量（均值、最大、最小、标准差等）：

```python
from rasterstats import zonal_stats

def compute_zonal_stats(vector_path, raster_path, stats='all'):
    """计算分区统计并合并回矢量属性表"""
    stats_list = zonal_stats(vector_path, raster_path, stats=stats, all_touched=True)
    gdf = gpd.read_file(vector_path)
    stats_df = pd.DataFrame(stats_list)
    # Prefix stat columns with 'zs_'
    stats_df.columns = [f'zs_{c}' for c in stats_df.columns]
    result = gdf.join(stats_df)
    return result
```

### 10.3 重分类 (Reclassification by Value Table)

按阈值表将连续栅格值映射为离散类别：

```python
def reclassify(raster_path, output_path, class_table):
    """栅格重分类
    class_table: list of (min, max, new_value) tuples
    """
    with rasterio.open(raster_path) as src:
        data = src.read(1)
        result = np.full_like(data, fill_value=0, dtype=np.int16)
        for vmin, vmax, new_val in class_table:
            mask = (data >= vmin) & (data < vmax)
            result[mask] = new_val
        profile = src.profile
        profile.update(dtype='int16', count=1)
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(result, 1)
    return result
```

### 10.4 镶嵌栅格 (Mosaic Rasters)

将多个相邻栅格拼接为一张完整影像：

```python
from rasterio.merge import merge

def mosaic_rasters(input_paths, output_path):
    """镶嵌多个栅格文件为一张"""
    src_files = [rasterio.open(p) for p in input_paths]
    mosaic, transform = merge(src_files)
    profile = src_files[0].profile.copy()
    profile.update(height=mosaic.shape[1], width=mosaic.shape[2], transform=transform)
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(mosaic)
    for f in src_files:
        f.close()
```

### 10.5 焦点统计 (Focal Statistics)

对栅格应用移动窗口统计（均值、中值、最大值等），用于平滑或特征提取：

```python
from scipy.ndimage import uniform_filter, median_filter

def focal_statistics(raster_path, output_path, window_size=3, method='mean'):
    """焦点统计（移动窗口）"""
    filters = {'mean': uniform_filter, 'median': median_filter}
    with rasterio.open(raster_path) as src:
        data = src.read(1).astype(float)
        nodata = src.nodata
        if nodata is not None:
            data[data == nodata] = np.nan
        result = filters[method](np.nan_to_num(data, nan=0.0), size=window_size)
        profile = src.profile
        profile.update(dtype='float32')
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(result, 1)
```

### 10.6 条件操作 (Conditional: Con / SetNull)

按条件设置栅格值，等价于 ArcGIS 的 Con 和 SetNull：

```python
def con(raster_array, condition_value, true_value, false_value):
    """条件赋值（等价于 ArcGIS Con）"""
    return np.where(raster_array >= condition_value, true_value, false_value)

def set_null(raster_array, condition_expr, nodata=-9999):
    """条件置空（等价于 ArcGIS SetNull）"""
    mask = eval(condition_expr)
    result = raster_array.copy()
    result[mask] = nodata
    return result
```

### 10.7 欧氏距离栅格 (Euclidean Distance Raster)

计算每个像元到最近源要素的距离，生成距离表面：

```python
from scipy.ndimage import distance_transform_edt

def euclidean_distance_raster(source_gdf, template_raster, output_path):
    """从矢量源生成欧氏距离栅格"""
    with rasterio.open(template_raster) as src:
        profile = src.profile
        transform = src.transform
        # Rasterize source features to binary mask
        from rasterio.features import rasterize
        mask = rasterize(
            [(geom, 1) for geom in source_gdf.geometry],
            out_shape=(src.height, src.width), transform=transform, fill=0
        )
        # Distance transform (pixels to nearest source)
        dist = distance_transform_edt(mask == 0) * abs(transform.a)  # convert to map units
    profile.update(dtype='float32', count=1)
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(dist.astype(np.float32), 1)
```

### 10.8 栅格 ↔ 矢量互转 (Raster-Vector Conversion)

```python
from rasterio.features import rasterize, shapes

def vector_to_raster(gdf, output_path, template_raster, value_field=None):
    """矢量转栅格（栅格化）"""
    with rasterio.open(template_raster) as src:
        transform = src.transform
        shapes_list = []
        for _, row in gdf.iterrows():
            val = row[value_field] if value_field else 1
            shapes_list.append((row.geometry, val))
        rasterized = rasterize(shapes_list, out_shape=(src.height, src.width),
                               transform=transform, fill=0, dtype='float32')
        profile = src.profile
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(rasterized, 1)

def raster_to_vector(raster_path, output_shp, band=1):
    """栅格转矢量（矢量化）"""
    with rasterio.open(raster_path) as src:
        data = src.read(band)
        transform = src.transform
        geoms = []
        for geom, val in shapes(data, transform=transform):
            geoms.append({'geometry': geom, 'properties': {'value': val}})
    gdf = gpd.GeoDataFrame.from_features(geoms, crs=src.crs)
    gdf.to_file(output_shp)
```

---

## 11. 地形与水文分析 (Terrain & Hydrology)

### 11.1 坡度 (Slope)

基于 DEM 计算每个像元的坡度（最大变化率方向），使用 3×3 窗口：

```python
def compute_slope(dem_path, output_path, unit='degree'):
    """从 DEM 计算坡度栅格"""
    with rasterio.open(dem_path) as src:
        dem = src.read(1).astype(float)
        res = abs(src.transform.a)  # pixel resolution
        # Gradient using numpy
        dy, dx = np.gradient(dem, res)
        slope_rad = np.arctan(np.sqrt(dx**2 + dy**2))
        slope = np.degrees(slope_rad) if unit == 'degree' else slope_rad
        profile = src.profile
        profile.update(dtype='float32', count=1)
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(slope, 1)
    return slope
```

### 11.2 坡向 (Aspect)

计算每个像元的坡面朝向（0°=北，90°=东，180°=南，270°=西）：

```python
def compute_aspect(dem_path, output_path):
    """从 DEM 计算坡向栅格"""
    with rasterio.open(dem_path) as src:
        dem = src.read(1).astype(float)
        res = abs(src.transform.a)
        dy, dx = np.gradient(dem, res)
        aspect = np.degrees(np.arctan2(-dx, dy))  # 0=N, 90=E
        aspect = np.mod(aspect, 360)
        profile = src.profile
        profile.update(dtype='float32', count=1)
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(aspect, 1)
```

### 11.3 山体阴影 (Hillshade)

模拟给定太阳方位和高度角下的地形光照效果：

```python
def compute_hillshade(dem_path, output_path, azimuth=315, altitude=45):
    """从 DEM 计算山体阴影"""
    with rasterio.open(dem_path) as src:
        dem = src.read(1).astype(float)
        res = abs(src.transform.a)
        dy, dx = np.gradient(dem, res)
        az_rad = np.radians(360 - azimuth + 90)
        alt_rad = np.radians(altitude)
        slope = np.arctan(np.sqrt(dx**2 + dy**2))
        aspect = np.arctan2(-dx, dy)
        hs = np.sin(alt_rad) * np.cos(slope) + \
             np.cos(alt_rad) * np.sin(slope) * np.cos(az_rad - aspect)
        hs = np.clip(hs * 255, 0, 255).astype(np.uint8)
        profile = src.profile
        profile.update(dtype='uint8', count=1)
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(hs, 1)
```

### 11.4 等高线生成 (Contour Generation)

从 DEM 按等高距提取等值线矢量图层：

```python
import matplotlib.pyplot as plt

def generate_contours(dem_path, output_shp, interval=10):
    """从 DEM 生成等高线矢量"""
    with rasterio.open(dem_path) as src:
        dem = src.read(1)
        transform = src.transform
    fig, ax = plt.subplots()
    cs = ax.contour(dem, levels=np.arange(dem.min(), dem.max(), interval))
    plt.close(fig)
    geoms = []
    for level, collection in zip(cs.levels, cs.collections):
        for path in collection.get_paths():
            coords = [(transform * (x, y)) for x, y in path.vertices]
            if len(coords) >= 2:
                geoms.append({'geometry': shapely.LineString(coords), 'elevation': level})
    gdf = gpd.GeoDataFrame(geoms, crs=src.crs)
    gdf.to_file(output_shp)
```

### 11.5 水文分析 — 流向与汇流 (Flow Direction & Accumulation)

使用 pysheds 进行 D8 流向分析和汇流量计算：

```python
from pysheds.grid import Grid

def flow_analysis(dem_path, output_dir):
    """D8 流向 + 汇流量分析"""
    grid = Grid.from_raster(dem_path)
    dem = grid.read_raster(dem_path)
    # Pit filling (remove sinks)
    pit_filled = grid.fill_pits(dem)
    # Flow direction (D8)
    fdir = grid.flowdir(pit_filled)
    # Flow accumulation
    acc = grid.accumulation(fdir)
    # Save outputs
    grid.to_raster(fdir, f"{output_dir}/flowdir.tif")
    grid.to_raster(acc, f"{output_dir}/accumulation.tif")
    return fdir, acc
```

### 11.6 流域划分 (Watershed Delineation)

从倾泻点（outlet/pour point）向上追溯汇水区域：

```python
def delineate_watershed(fdir, pour_point, grid, output_path):
    """从倾泻点 delineate 流域边界"""
    # pour_point: (row, col) tuple of the outlet
    catchment = grid.catchment(x=pour_point[1], y=pour_point[0], fdir=fdir, xytype='index')
    grid.to_raster(catchment, output_path)
    return catchment
```

### 11.7 挖填分析 (Cut/Fill Analysis)

比较两期 DEM 计算体积变化：

```python
def cut_fill_analysis(dem_before_path, dem_after_path, output_path):
    """挖填分析：比较两期 DEM"""
    with rasterio.open(dem_before_path) as src1, rasterio.open(dem_after_path) as src2:
        before = src1.read(1).astype(float)
        after = src2.read(1).astype(float)
        diff = after - before  # positive = fill, negative = cut
        profile = src1.profile
        profile.update(dtype='float32')
    with rasterio.open(output_path, 'w', **profile) as dst:
        dst.write(diff, 1)
    cut_vol = np.abs(diff[diff < 0]).sum() * abs(src1.transform.a)**2
    fill_vol = diff[diff > 0].sum() * abs(src1.transform.a)**2
    logging.info(f"挖方量: {cut_vol:.2f} m³, 填方量: {fill_vol:.2f} m³")
    return diff
```

---

## 12. 空间统计 (Spatial Statistics)

空间统计分析用于检测地理现象的空间模式、聚集特征和异常值。在农田管理中，可用于识别高标准农田建设的空间聚集区域、检测非农非粮化的热点区域。

### 12.1 空间权重矩阵 (Spatial Weights Matrix)

空间权重矩阵定义要素之间的空间邻接关系，是所有空间统计分析的基础：

| 类型 | 英文 | 适用场景 |
|------|------|----------|
| Queen邻接 | Queen Contiguity | 共享边或顶点的多边形（最常用） |
| Rook邻接 | Rook Contiguity | 仅共享边的多边形 |
| K最近邻 | K-Nearest Neighbors (KNN) | 点数据或距离驱动的邻接 |

```python
import libpysal

# Queen contiguity weights from GeoDataFrame
w_queen = libpysal.weights.Queen.from_dataframe(gdf)
print(f"Neighbor pairs: {w_queen.nonzero}, Mean neighbors: {w_queen.mean_neighbors:.2f}")

# KNN weights for point data
w_knn = libpysal.weights.KNN.from_dataframe(gdf, k=5)
w_knn.transform = 'r'  # Row-standardize
```

### 12.2 全局空间自相关 (Global Spatial Autocorrelation)

Moran's I 和 Geary's C 衡量整个研究区域内属性值的空间聚集程度：

```python
import esda

# Global Moran's I for farmland area
mi = esda.Moran(gdf['面积'], w_queen)
print(f"Moran's I: {mi.I:.4f}, p-value: {mi.p_sim:.4f}, z-score: {mi.z_sim:.4f}")
# I > 0: clustered, I ≈ 0: random, I < 0: dispersed

# Geary's C (more sensitive to local differences)
gc = esda.Geary(gdf['面积'], w_queen)
print(f"Geary's C: {gc.C:.4f}, p-value: {gc.p_sim:.4f}")
# C < 1: positive autocorrelation, C > 1: negative autocorrelation
```

### 12.3 Getis-Ord Gi* 热点分析 (Hot Spot Analysis)

识别统计显著的高值（热点）和低值（冷点）聚集区域：

```python
# Getis-Ord Gi* hot spot detection
gi_star = esda.G_Local(gdf['非农化面积'], w_queen, transform='r')
gdf['gi_z'] = gi_star.z_sim
# Classify: hot spot (z > 1.96), cold spot (z < -1.96), not significant
gdf['hotspot_type'] = gdf['gi_z'].apply(
    lambda z: '热点' if z > 1.96 else ('冷点' if z < -1.96 else '不显著'))
```

### 12.4 局部 Moran's I — LISA 聚类 (Local Indicators of Spatial Association)

识别四种空间关联模式：HH（高-高聚集）、LL（低-低聚集）、HL（高-低异常）、LH（低-高异常）：

```python
# Local Moran's I (LISA)
lisa = esda.Moran_Local(gdf['产量'], w_queen)
gdf['lisa_cluster'] = lisa.q  # 1=HH, 2=LH, 3=LL, 4=HL
gdf['lisa_sig'] = lisa.p_sim < 0.05  # Significant at 95%
cluster_names = {1: '高-高聚集', 2: '低-高异常', 3: '低-低聚集', 4: '高-低异常'}
gdf['cluster_name'] = gdf['lisa_cluster'].map(cluster_names)
```

### 12.5 标准差椭圆与均值中心 (Directional Distribution & Mean Center)

分析农田分布的方向性趋势和空间重心：

```python
import numpy as np

def standard_deviational_ellipse(gdf):
    """Calculate standard deviational ellipse parameters"""
    coords = np.array([(g.centroid.x, g.centroid.y) for g in gdf.geometry])
    mean_x, mean_y = coords.mean(axis=0)
    dx, dy = coords[:, 0] - mean_x, coords[:, 1] - mean_y
    # Rotation angle (theta)
    theta = 0.5 * np.arctan2(2 * np.sum(dx * dy), np.sum(dx**2) - np.sum(dy**2))
    # Semi-axes
    cos_t, sin_t = np.cos(theta), np.sin(theta)
    sigma_x = np.sqrt(2 * np.sum((dx * cos_t - dy * sin_t)**2) / len(coords))
    sigma_y = np.sqrt(2 * np.sum((dx * sin_t + dy * cos_t)**2) / len(coords))
    return {'mean_center': (mean_x, mean_y), 'angle_deg': np.degrees(theta),
            'semi_major': sigma_x, 'semi_minor': sigma_y}
```

---

## 13. 地统计与插值 (Geostatistics & Interpolation)

地统计方法用于基于采样点数据预测连续空间表面。在农田管理中常用于土壤属性、产量、高程的空间插值。

### 13.1 方法选择决策树

| 条件 | 推荐方法 | 原因 |
|------|----------|------|
| 采样点 > 5000 | IDW | 速度快，适合大数据集 |
| 采样点 < 500，需量化不确定性 | 克里金 (Kriging) | 提供预测误差估计 |
| 表面光滑连续（如高程） | 样条 (Spline) | 生成平滑曲面 |
| 有明显趋势面 | 通用克里金 (UK) | 可建模全局趋势 |
| 快速可视化探索 | IDW | 计算简单直观 |

**性能限制**：
- IDW：>5000 点仍可运行，但结果较粗糙
- 普通克里金：>500 点时变差函数拟合和矩阵求逆变慢
- 样条插值：>2000 点可能出现数值不稳定

### 13.2 IDW 插值 (Inverse Distance Weighting)

```python
from scipy.spatial import cKDTree

def idw_interpolation(points, values, grid_x, grid_y, power=2, k=12):
    """IDW interpolation using KD-tree for efficient neighbor search"""
    tree = cKDTree(points)
    xi = np.column_stack([grid_x.ravel(), grid_y.ravel()])
    distances, indices = tree.query(xi, k=k)
    weights = 1.0 / np.power(distances, power)
    weights /= weights.sum(axis=1, keepdims=True)
    result = np.sum(weights * values[indices], axis=1)
    return result.reshape(grid_x.shape)
```

### 13.3 普通克里金 / 通用克里金 (Ordinary / Universal Kriging)

```python
from pykrige.ok import OrdinaryKriging
from pykrige.uk import UniversalKriging

# Ordinary Kriging
ok = OrdinaryKriging(
    x=sample_points[:, 0], y=sample_points[:, 1], z=sample_values,
    variogram_model='spherical', verbose=False, enable_plotting=False
)
z_pred, ss_pred = ok.execute('grid', grid_x_1d, grid_y_1d)
print(f"Kriging variance range: {ss_pred.min():.4f} - {ss_pred.max():.4f}")

# Universal Kriging with trend
uk = UniversalKriging(
    x=sample_points[:, 0], y=sample_points[:, 1], z=sample_values,
    variogram_model='exponential', drift_terms=['regional_linear']
)
z_uk, ss_uk = uk.execute('grid', grid_x_1d, grid_y_1d)
```

### 13.4 样条插值 (Spline Interpolation)

```python
from scipy.interpolate import griddata, Rbf

# griddata cubic spline (for moderate datasets)
z_spline = griddata(points, values, (grid_x, grid_y), method='cubic')

# Radial Basis Function (RBF) for smooth surfaces
rbf = Rbf(points[:, 0], points[:, 1], values, function='thin_plate')
z_rbf = rbf(grid_x, grid_y)
```

### 13.5 变差函数分析 (Variogram Analysis)

```python
# PyKrige automatically fits variogram; access parameters:
ok = OrdinaryKriging(x, y, z, variogram_model='spherical')
params = ok.variogram_model_parameters
print(f"Sill: {params[0]:.4f}, Range: {params[1]:.4f}, Nugget: {params[2]:.4f}")
# Sill = total variance, Range = spatial correlation distance, Nugget = micro-scale variance
```

---

## 14. 制图与可视化 (Cartography & Visualization)

制图模块将分析结果转换为直观的地图产品，支持静态图片和交互式 Web 地图。

### 14.1 静态专题图 (Choropleth Map)

```python
import matplotlib.pyplot as plt
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']  # Chinese font
matplotlib.rcParams['axes.unicode_minus'] = False

fig, ax = plt.subplots(1, 1, figsize=(12, 10))
gdf.plot(column='非农化面积', cmap='YlOrRd', legend=True,
         legend_kwds={'label': '非农化面积 (m²)', 'orientation': 'vertical'},
         ax=ax, edgecolor='gray', linewidth=0.3)
ax.set_title('浠水县耕地非农化空间分布', fontsize=16)
ax.set_xlabel('经度'); ax.set_ylabel('纬度')
plt.tight_layout()
plt.savefig('choropleth_map.png', dpi=300, bbox_inches='tight')
```

### 14.2 分级方案 (Classification Schemes)

使用 mapclassify 实现不同的数据分级方法：

```python
import mapclassify

# Natural Breaks (Jenks) — minimizes within-class variance
nb = mapclassify.NaturalBreaks(gdf['产量'], k=5)
gdf['class_nb'] = nb.yb

# Quantiles — equal number of observations per class
qt = mapclassify.Quantiles(gdf['产量'], k=5)
gdf['class_qt'] = qt.yb

# Equal Interval — uniform class width
ei = mapclassify.EqualInterval(gdf['产量'], k=5)
print(f"Natural Breaks bins: {nb.bins}")
print(f"Quantiles bins: {qt.bins}")
print(f"Equal Interval bins: {ei.bins}")
```

### 14.3 交互式 Web 地图 (Interactive Web Map with Folium)

```python
import folium
from folium.plugins import HeatMap

# Base map centered on study area
m = folium.Map(location=[30.45, 115.27], zoom_start=12, tiles='OpenStreetMap')

# Choropleth layer
folium.Choropleth(
    geo_data=gdf.__geo_interface__, name='非农化分布',
    data=gdf, columns=['村名', '非农化面积'],
    key_on='feature.properties.村名',
    fill_color='YlOrRd', fill_opacity=0.7, line_opacity=0.3
).add_to(m)

# Heatmap layer from point data
heat_data = [[p.y, p.x] for p in point_gdf.geometry]
HeatMap(heat_data, name='热力图', radius=15).add_to(m)

# Layer control
folium.LayerControl().add_to(m)
m.save('interactive_map.html')
```

### 14.4 底图集成与布局元素 (Basemap & Layout Elements)

```python
import contextily as ctx

fig, ax = plt.subplots(figsize=(12, 10))
gdf.plot(column='等级', cmap='Set2', ax=ax, alpha=0.6, edgecolor='black', linewidth=0.5)
# Add basemap (must be in Web Mercator EPSG:3857)
gdf_3857 = gdf.to_crs(epsg=3857)
ax = gdf_3857.plot(column='等级', cmap='Set2', ax=ax, alpha=0.5)
ctx.add_basemap(ax, source=ctx.providers.OpenStreetMap.Mapnik, zoom=12)
# Alternate: satellite imagery basemap
# ctx.add_basemap(ax, source=ctx.providers.Esri.WorldImagery)
ax.set_title('研究区分类结果')
plt.savefig('basemap_output.png', dpi=300)
```

---

## 15. 数据格式与拓扑 (Data Formats & Topology)

不同 GIS 数据格式有各自的优缺点和限制，正确选择格式对数据交换和长期存储至关重要。

### 15.1 格式对比表

| 格式 | 字段名限制 | 编码 | 文件大小限制 | CRS 存储 | 适用场景 |
|------|------------|------|--------------|----------|----------|
| Shapefile (SHP) | 10 字符 | DBF 编码（需 .cpg） | 2 GB | .prj 文件 | 通用交换 |
| GeoJSON | 无限制 | UTF-8 | 无硬限制 | 内嵌 WGS84 | Web 应用 |
| GeoPackage (GPKG) | 无限制 | UTF-8 | 140 TB (SQLite) | 内嵌 | 现代推荐格式 |
| CSV | 无限制 | 可变 | 无硬限制 | 需 XY 列 | 属性表交换 |
| KML | 无限制 | UTF-8 | 无硬限制 | 固定 WGS84 | Google Earth |
| FileGDB (GDB) | 无限制 | UTF-8 | 1 TB | 内嵌 | ArcGIS 项目 |

### 15.2 格式转换代码

```python
# Shapefile -> GeoJSON
gdf = gpd.read_file('input.shp', encoding='utf-8')
gdf.to_file('output.geojson', driver='GeoJSON')

# Shapefile -> GeoPackage
gdf.to_file('output.gpkg', driver='GPKG')

# CSV with coordinates -> Spatial data
import pandas as pd
df = pd.read_csv('points.csv')
gdf = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df['经度'], df['纬度']), crs='EPSG:4490')
gdf.to_file('points_from_csv.shp', encoding='utf-8')

# Shapefile -> KML (requires projection to WGS84 first)
gdf_wgs84 = gdf.to_crs(epsg=4326)
gdf_wgs84.to_file('output.kml', driver='KML')
```

### 15.3 Shapefile 限制与注意事项

- **字段名截断**：超过 10 字符的字段名会被截断，使用 GPKG 可避免
- **2GB 文件大小限制**：大型数据集需分片存储或改用 GPKG
- **编码问题**：必须附带 `.cpg` 文件指定编码，推荐 UTF-8
- **日期字段**：仅支持日期（无时间），时间戳需存为字符串

```python
# Batch conversion: all SHP files in directory to GPKG
import glob
for shp in glob.glob('data/*.shp'):
    layer_name = os.path.splitext(os.path.basename(shp))[0]
    gdf = gpd.read_file(shp, encoding='utf-8')
    gdf.to_file('consolidated.gpkg', layer=layer_name, driver='GPKG')
    logging.info(f"Converted: {shp} -> GPKG layer: {layer_name}")
```

### 15.4 拓扑验证 (Topology Validation)

验证多边形图层不存在缝隙、重叠和碎部多边形：

```python
from shapely import STRtree

def topology_validate(gdf, tolerance=1e-6, min_area=1.0):
    """Validate polygon topology: no gaps, no overlaps, no slivers"""
    report = {'total_features': len(gdf), 'issues': []}
    # Check for invalid geometries
    invalid = gdf[~gdf.is_valid]
    if len(invalid) > 0:
        report['issues'].append(f"Invalid geometries: {len(invalid)}")
    # Check for overlaps using STRtree
    tree = STRtree(gdf.geometry.values)
    overlap_count = 0
    for idx, geom in enumerate(gdf.geometry):
        candidates = tree.query(geom)
        for c_idx in candidates:
            if c_idx != idx and geom.intersects(gdf.geometry.iloc[c_idx]):
                inter_area = geom.intersection(gdf.geometry.iloc[c_idx]).area
                if inter_area > min_area:
                    overlap_count += 1
    if overlap_count > 0:
        report['issues'].append(f"Overlapping pairs: {overlap_count // 2}")
    # Check union area vs sum of individual areas (gap detection)
    union_area = gdf.unary_union.area
    sum_area = gdf.area.sum()
    gap_area = union_area - sum_area  # negative means overlap
    if abs(gap_area) > tolerance:
        report['issues'].append(f"Gap/Overlap area: {gap_area:.2f} m²")
    report['is_clean'] = len(report['issues']) == 0
    return report
```

---

## 16. 网络分析 (Network Analysis)

网络分析基于图论，用于解决路径优化、设施选址和服务区划分等问题。在农业物流中可优化农机调度和农产品运输路线。

### 16.1 路网构建 (Build Network from Line Features)

```python
import networkx as nx

def build_road_network(roads_gdf, weight_col='length'):
    """Build a networkx graph from road line features"""
    G = nx.Graph()
    for _, row in roads_gdf.iterrows():
        coords = list(row.geometry.coords)
        start, end = coords[0], coords[-1]
        length = row.geometry.length
        speed = row.get('speed_limit', 40)  # km/h default
        travel_time = length / (speed * 1000 / 3600)  # seconds
        G.add_edge(start, end, weight=length, time=travel_time,
                   road_type=row.get('类型', ''))
    print(f"Network: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    return G
```

### 16.2 最短路径 (Shortest Path — Dijkstra / A*)

```python
# Shortest path by distance (Dijkstra)
path = nx.shortest_path(G, source=origin_node, target=dest_node, weight='weight')
path_length = nx.shortest_path_length(G, source=origin_node, target=dest_node, weight='weight')

# Fastest path by travel time
fastest_path = nx.shortest_path(G, source=origin_node, target=dest_node, weight='time')

# A* with heuristic (faster for point-to-point queries)
def haversine_heuristic(a, b):
    """Euclidean distance heuristic for projected CRS"""
    return ((a[0]-b[0])**2 + (a[1]-b[1])**2)**0.5

astar_path = nx.astar_path(G, source=origin_node, target=dest_node,
                            heuristic=haversine_heuristic, weight='weight')
```

### 16.3 最近设施与服务区分析 (Closest Facility & Service Area)

```python
# Closest facility: find nearest warehouse from each farm
def find_closest_facility(G, origins, facilities):
    """Find the closest facility for each origin node"""
    results = {}
    for origin in origins:
        min_dist = float('inf')
        closest = None
        for facility in facilities:
            try:
                dist = nx.shortest_path_length(G, origin, facility, weight='weight')
                if dist < min_dist:
                    min_dist = dist
                    closest = facility
            except nx.NetworkXNoPath:
                continue
        results[origin] = {'closest_facility': closest, 'distance': min_dist}
    return results

# Service area: all nodes reachable within a threshold
def service_area(G, center, max_distance):
    """Find all nodes reachable within max_distance from center"""
    reachable = nx.single_source_dijkstra_path_length(
        G, center, cutoff=max_distance, weight='weight')
    return {node: dist for node, dist in reachable.items()}
```

---

## 附录 A：64 字段完整清单

以下为浠水/武穴项目永农-高标融合数据的标准字段结构（按 schema.ini 定义）：

| 序号 | 字段名 | 类型 | 说明 |
|------|--------|------|------|
| 1 | OBJECTID | Long | 对象标识 |
| 2 | YNBSM | Text(30) | 永农标识码 |
| 3 | YNYSDM | Text(10) | 永农要素代码 |
| 4 | YJJBNTTBBH | Text(50) | 永久基本农田图斑编号 |
| 5 | YNTBBH | Text(8) | 永农图斑编号 |
| 6 | YNDLBM | Text(5) | 永农地类编码 |
| 7 | YNDLMC | Text(60) | 永农地类名称 |
| 8 | YNQSXZ | Text(2) | 永农权属性质 |
| 9 | YNQSDWDM | Text(19) | 永农权属单位代码 |
| 10 | YNQSDWMC | Text(255) | 永农权属单位名称 |
| 11 | ZLDWDM | Text(19) | 责任单位代码 |
| 12 | ZLDWMC | Text(255) | 责任单位名称 |
| 13 | YJJBNTTBMJ | Double | 永久基本农田图斑面积 |
| 14 | YNKCDLBM | Text(5) | 永农扣除地类编码 |
| 15 | YNKCXS | Double | 永农扣除系数 |
| 16 | YNKCMJ | Double | 永农扣除面积 |
| 17 | YJJBNTMJ | Double | 永久基本农田面积 |
| 18 | YNGDLX | Text(2) | 永农耕地类型 |
| 19 | YNGDPDJB | Text(2) | 永农耕地坡度级别 |
| 20 | YNGGBZL | Text(10) | 永农灌溉保证率 |
| 21 | YNTBXHDM | Text(6) | 永农图斑序号代码 |
| 22 | YNTBXHMC | Text(20) | 永农图斑序号名称 |
| 23 | YNZZSXDM | Text(6) | 永农种植属性代码 |
| 24 | YNZZSXMC | Text(20) | 永农种植属性名称 |
| 25 | YNGDDB | Long | 永农耕地等别 |
| 26 | YNGDDJ | Long | 永农耕地等级 |
| 27 | YNZLFLDM | Text(12) | 永农质量分类代码 |
| 28 | YNFRDBS | Text(1) | 永农是否为原永久基本农田 |
| 29 | YNSJNF | Long | 永农数据年份 |
| 30 | YNCFZR | Text(20) | 永农村负责人 |
| 31 | YNZMC | Text(50) | 永农种植名称 |
| 32 | YNZZRR | Text(20) | 永农种植责任人 |
| 33 | YNZRRZJHM | Text(18) | 永农责任人证件号码 |
| 34 | YNZRRMC | Text(20) | 永农责任人名称 |
| 35 | YNLXDH | Text(20) | 永农联系电话 |
| 36 | YNJZDZ | Text(50) | 永农居住地址 |
| 37 | YNBHKSSJ | Date | 永农保护开始时间 |
| 38 | YNBHJSSJ | Date | 永农保护结束时间 |
| 39 | SJMC | Text(50) | 数据名称 |
| 40 | ZRSYX | Text(100) | 自然属性 |
| 41 | YNWDGD | Text(10) | 永农温度高低 |
| 42 | YNSFWYYJJBNT | Text(10) | 永农是否为原永久基本农田 |
| 43 | YNBZ | Text(255) | 永农备注 |
| 44 | YNCZKFBJBH | Text(1) | 永农城镇开发边界编号 |
| 45 | YNCN | Text(50) | 永农产能 |
| 46 | CZLXDM | Text(30) | 操作类型代码 |
| 47 | YJJBNTLX | Text(30) | 永久基本农田类型 |
| 48 | YNMJ | Double | 永农面积 |
| 49 | YNFID | Long | 永农 FID |
| 50 | GBZLDJ | Text(15) | 高标质量等级 |
| 51 | GBDLMC | Text(50) | 高标地类名称 |
| 52 | GBXMNF | Text(50) | 高标项目年份 |
| 53 | GBXMBH | Text(100) | 高标项目编号 |
| 54 | GBXMMC | Text(100) | 高标项目名称 |
| 55 | GBZZSXMC | Text(20) | 高标种植属性名称 |
| 56 | GBBZ | Text(10) | 高标备注 |
| 57 | GBFID | Long | 高标 FID |
| 58 | YN_GBT | Text(50) | 永农/高标标识 |
| 59 | XZQC | Text(50) | 行政区村 |
| 60 | XZQCDM | Text(50) | 行政区村代码 |
| 61 | XZQXZ | Text(50) | 行政区乡镇 |
| 62 | XZQXZDM | Text(50) | 行政区乡镇代码 |
| 63 | Shape_Length | Double | 周长 |
| 64 | Shape_Area | Double | 面积 |
| 65 | Area | Double | 面积（备用） |

---

## 附录 B：日志配置模板

所有脚本必须使用统一的日志配置：

```python
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("操作名称.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
```

日志文件命名规则：`{操作名称}.log`，UTF-8 编码，与脚本同目录。

---

## 附录 C：库版本兼容矩阵

以下为所有依赖库的版本兼容性要求，确保环境配置一致：

| 库名 | 最低版本 | 推荐版本 | Python 版本 | 备注 |
|------|----------|----------|-------------|------|
| geopandas | 0.12 | 0.14+ | 3.8-3.12 | 核心矢量处理库 |
| shapely | 2.0 | 2.0+ | 3.8-3.12 | GEOS 几何引擎 |
| fiona | 1.9 | 1.9+ | 3.8-3.12 | 底层数据 I/O |
| rasterio | 1.3 | 1.3+ | 3.8-3.12 | GDAL 栅格引擎 |
| pyshp | 2.3 | 2.3+ | 3.7-3.12 | 轻量 DBF 读取 |
| scikit-learn | 1.2 | 1.3+ | 3.8-3.12 | 机器学习分类 |
| numpy | 1.24 | 1.26+ | 3.9-3.12 | 数值计算基础 |
| scipy | 1.10 | 1.11+ | 3.9-3.12 | 插值与科学计算 |
| rasterstats | 0.19 | 0.19+ | 3.8-3.12 | 区域统计 |
| pysheds | 0.3 | 0.3+ | 3.8-3.12 | 水文分析 |
| libpysal | 4.9 | 4.10+ | 3.8-3.12 | 空间权重矩阵 |
| esda | 2.6 | 2.6+ | 3.8-3.12 | 空间自相关分析 |
| pykrige | 1.7 | 1.7+ | 3.8-3.12 | 克里金插值 |
| matplotlib | 3.7 | 3.8+ | 3.9-3.12 | 静态绑图 |
| mapclassify | 0.6 | 0.6+ | 3.8-3.12 | 分级方案 |
| folium | 0.14 | 0.15+ | 3.8-3.12 | 交互式 Web 地图 |
| contextily | 1.3 | 1.4+ | 3.8-3.12 | 在线底图 |
| networkx | 3.1 | 3.2+ | 3.9-3.12 | 网络/图分析 |
| geopy | 2.3 | 2.4+ | 3.8-3.12 | 地理编码 |
| pandas | 1.5 | 2.1+ | 3.9-3.12 | 表格数据处理 |

**安装命令**：

```bash
pip install geopandas shapely fiona rasterio pyshp scikit-learn numpy scipy \
    rasterstats pysheds libpysal esda pykrige matplotlib mapclassify \
    folium contextily networkx geopy pandas
```

---

## 附录 D：常用遥感指数公式

以下遥感光谱指数广泛用于农作物监测、水体检测和建设用地分析：

| 指数 | 英文全称 | 公式 | 应用 |
|------|----------|------|------|
| NDVI | Normalized Difference Vegetation Index | (NIR - Red) / (NIR + Red) | 植被覆盖度、作物长势 |
| NDWI | Normalized Difference Water Index | (Green - NIR) / (Green + NIR) | 水体提取、洪水监测 |
| EVI | Enhanced Vegetation Index | 2.5×(NIR-Red)/(NIR+6×Red-7.5×Blue+1) | 高植被区增强植被信号 |
| NDBI | Normalized Difference Built-up Index | (SWIR - NIR) / (SWIR + NIR) | 建设用地提取 |
| SAVI | Soil Adjusted Vegetation Index | (NIR-Red)/(NIR+Red+L)×(1+L), L=0.5 | 低植被覆盖区土壤校正 |
| MNDWI | Modified NDWI | (Green - SWIR) / (Green + SWIR) | 改进的水体提取 |

### 计算公式与代码实现

```python
import numpy as np

def calc_ndvi(nir, red):
    """NDVI: vegetation health (-1 to +1, healthy veg > 0.3)"""
    return np.where((nir + red) == 0, 0, (nir - red) / (nir + red))

def calc_ndwi(green, nir):
    """NDWI: water body detection (water > 0)"""
    return np.where((green + nir) == 0, 0, (green - nir) / (green + nir))

def calc_evi(nir, red, blue):
    """EVI: enhanced vegetation index (reduces atmospheric effects)"""
    G, C1, C2, L = 2.5, 6.0, 7.5, 1.0
    denom = nir + C1 * red - C2 * blue + L
    return np.where(denom == 0, 0, G * (nir - red) / denom)

def calc_ndbi(swir, nir):
    """NDBI: built-up area detection (built-up > 0)"""
    return np.where((swir + nir) == 0, 0, (swir - nir) / (swir + nir))

def calc_savi(nir, red, L=0.5):
    """SAVI: soil-adjusted vegetation index (L=0.5 for most crops)"""
    return np.where((nir + red + L) == 0, 0,
                    (nir - red) / (nir + red + L) * (1 + L))
```

### 常用阈值参考

| 指数 | 阈值范围 | 含义 |
|------|----------|------|
| NDVI < 0.1 | 裸土/水体/建筑 | 非植被区域 |
| NDVI 0.1-0.3 | 稀疏植被 | 退化草地、收割后农田 |
| NDVI 0.3-0.6 | 中等植被 | 一般农田、灌木 |
| NDVI > 0.6 | 密植被 | 森林、长势良好作物 |
| NDWI > 0 | 水体 | 开放水面 |
| NDBI > 0 | 建设用地 | 城市/农村建筑区域 |

**Sentinel-2 波段对应**：Blue=B2, Green=B3, Red=B4, NIR=B8, SWIR=B11。
**Landsat-8 波段对应**：Blue=B2, Green=B3, Red=B4, NIR=B5, SWIR=B6。

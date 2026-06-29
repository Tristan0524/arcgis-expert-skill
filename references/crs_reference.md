# 坐标系参考手册 — 中国常用坐标系统

> 适用于永久基本农田、高标准农田等农业农村 GIS 数据处理。

---

## 1. CGCS2000 国家大地坐标系（2000国家大地坐标系）

CGCS2000 是当前中国法定的国家大地坐标系，所有新建测绘成果必须使用。

### 1.1 地理坐标系（经纬度）

| EPSG | 名称 | 用途 | proj4 |
|------|------|------|-------|
| **4490** | CGCS2000 地理坐标系 | 经纬度存储、数据交换 | `+proj=longlat +ellps=GRS80 +no_defs` |

### 1.2 投影坐标系（高斯-克吕格投影）

| EPSG | 名称 | 中央经线 | 带号 | 适用范围 |
|------|------|----------|------|----------|
| **4527** | CGCS2000 3度带 39带 | 117°E | 39 | 湖北东部（浠水、武穴）、安徽 |
| 4513 | CGCS2000 3度带 25带 | 75°E | 25 | 新疆西部 |
| 4514 | CGCS2000 3度带 26带 | 78°E | 26 | 新疆 |
| 4522 | CGCS2000 3度带 34带 | 102°E | 34 | 四川、云南 |
| 4523 | CGCS2000 3度带 35带 | 105°E | 35 | 重庆、贵州 |
| 4524 | CGCS2000 3度带 36带 | 108°E | 36 | 广西、湖南西部 |
| 4525 | CGCS2000 3度带 37带 | 111°E | 37 | 湖南、湖北西部 |
| 4526 | CGCS2000 3度带 38带 | 114°E | 38 | 湖北中部（丹江口） |
| **4527** | CGCS2000 3度带 39带 | 117°E | 39 | 湖北东部、安徽、江西 |
| 4528 | CGCS2000 3度带 40带 | 120°E | 40 | 浙江、福建 |
| 4534 | CGCS2000 3度带 46带 | 138°E | 46 | 黑龙江东部 |

**3度带带号计算公式**：`带号 = round(中央经线 / 3)`

**proj4 字符串模板**：
```
+proj=tmerc +lat_0=0 +lon_0=<中央经线> +k=1 +x_0=<带号>500000 +y_0=0 +ellps=GRS80 +units=m +no_defs
```

> **注意**：x_0（东偏移）= 带号×1000000 + 500000，如39带的东偏移为 39500000。

---

## 2. 北京 1954 坐标系（Beijing 1954）

历史遗留坐标系，部分早期测绘数据仍使用。

| EPSG | 名称 | 说明 |
|------|------|------|
| **4214** | Beijing 1954 地理坐标系 | 基于 Krassowsky 椭球 |
| 2383 | Beijing 1954 / 3度带 39 | 投影坐标系 |

**proj4**: `+proj=longlat +ellps=krass +towgs84=23.5,23.5,-209.6,0,0,0,0 +no_defs`

> **警告**：Beijing 1954 与 CGCS2000 之间存在系统性偏差（约数十米），转换时需七参数。

---

## 3. 西安 1980 坐标系（Xi'an 1980）

| EPSG | 名称 | 说明 |
|------|------|------|
| **4610** | Xian 1980 地理坐标系 | 基于 IAG 1975 椭球 |

**proj4**: `+proj=longlat +ellps=IAU76 +towgs84=24.4,-122.3,-47.7,0,0,0,0 +no_defs`

---

## 4. WGS 84（GPS 原始坐标）

| EPSG | 名称 | 说明 |
|------|------|------|
| 4326 | WGS 84 地理坐标系 | GPS 原始输出坐标系 |

> CGCS2000 与 WGS84 在厘米级精度内可视为等价（椭球参数差异极小），
> 但严格转换时需注意框架历元和板块运动改正。

---

## 5. 如何检测中国农用地数据的坐标系

### 5.1 方法一：读取 .prj 文件

```python
import geopandas as gpd

gdf = gpd.read_file("data.shp")
print(gdf.crs)
# 输出示例: EPSG:4527 或 PROJCS["CGCS2000_3_Degree_GK_Zone_39", ...]
```

### 5.2 方法二：通过坐标范围推断

| 坐标系类型 | X（东坐标）范围 | Y（北坐标）范围 |
|-----------|----------------|----------------|
| 地理坐标系（经纬度） | 73°~135° | 18°~53° |
| 3度带投影（带含带号） | XX400000~XX600000 | 0~10000000 |
| 3度带投影（不含带号） | 400000~600000 | 0~10000000 |

```python
# Detect CRS by coordinate range
bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]
x_mid = (bounds[0] + bounds[2]) / 2

if 73 < x_mid < 135:
    print("Likely geographic CRS (lon/lat)")
elif 39000000 < x_mid < 40000000:
    print("Likely CGCS2000 3-degree zone 39 (EPSG:4527)")
elif 500000 < x_mid < 600000:
    print("Projected CRS without zone prefix")
```

### 5.3 方法三：从文件名推断

```python
basename = "CGCS2000_3_Degree_GK_Zone_39_data.shp"
if "Zone_39" in basename or "39带" in basename:
    target_crs = "EPSG:4527"
```

---

## 6. 常见坐标系问题与解决方案

### 问题 1：坐标系缺失（.prj 文件丢失）

```python
# Solution: assign CRS based on known data source
gdf = gpd.read_file("data.shp")
gdf.set_crs("EPSG:4527", inplace=True)
gdf.to_file("data_fixed.shp")
```

### 问题 2：坐标系不匹配导致叠加失败

```python
# Solution: unify CRS before overlay
if gdf1.crs != gdf2.crs:
    gdf2 = gdf2.to_crs(gdf1.crs)
result = gpd.overlay(gdf1, gdf2, how='intersection')
```

### 问题 3：带号前缀不一致

```python
# Some data has zone prefix (39500000), some doesn't (500000)
# Solution: use the same EPSG code and let GeoPandas handle it
gdf1 = gdf1.to_crs("EPSG:4527")
gdf2 = gdf2.to_crs("EPSG:4527")
```

### 问题 4：面积计算结果异常

```python
# Ensure projected CRS for area calculation (not geographic!)
if gdf.crs.is_geographic:
    gdf_proj = gdf.to_crs("EPSG:4527")  # convert to projected
    gdf_proj['area_m2'] = gdf_proj.geometry.area
    gdf_proj['area_mu'] = gdf_proj['area_m2'] / 666.667  # 亩
```

---

## 7. 项目常用 EPSG 速查

| 场景 | 推荐 EPSG | 说明 |
|------|-----------|------|
| 浠水/武穴（湖北东部） | **4527** | CGCS2000 3度带39带 |
| 丹江口（湖北西北部） | **4526** | CGCS2000 3度带38带 |
| 内蒙古中部 | **4522** | CGCS2000 3度带34带 |
| 数据交换/Web展示 | **4490** | CGCS2000 经纬度 |
| GPS 原始数据 | 4326 | WGS 84 |
| 旧数据兼容 | 4214 | Beijing 1954（需转换） |

---

## 8. GeoPandas CRS 操作速查

```python
import geopandas as gpd

# Read with CRS
gdf = gpd.read_file("data.shp")
print(gdf.crs)           # Check CRS
print(gdf.crs.to_epsg()) # Get EPSG code

# Assign CRS (when missing)
gdf.set_crs("EPSG:4527", inplace=True)

# Transform CRS
gdf_4490 = gdf.to_crs("EPSG:4490")  # To geographic
gdf_4527 = gdf.to_crs("EPSG:4527")  # To projected

# CRS from proj4 string
gdf.set_crs("+proj=tmerc +lat_0=0 +lon_0=117 +k=1 +x_0=39500000 +y_0=0 +ellps=GRS80 +units=m +no_defs", inplace=True)
```

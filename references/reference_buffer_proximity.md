# 缓冲区与邻域分析参考

> 涵盖缓冲区分析、邻域查询、距离计算等空间分析方法。
> 适用于农业污染缓冲带、道路邻近分析、设施服务范围等场景。

---

## 1. 缓冲区类型

| 类型 | 说明 | 适用场景 |
|------|------|----------|
| 单环缓冲区 | 固定距离外扩一圈 | 河流保护带、道路影响范围 |
| 多环缓冲区 | 多个距离梯度（如 100m, 300m, 500m） | 污染梯度分析、设施服务分级 |
| 变距离缓冲区 | 按属性字段动态设定距离 | 按道路等级设定不同缓冲距离 |
| 负缓冲区 | 向内收缩（内缩） | 边界内缩分析、净面积计算 |
| 双侧缓冲区 | 线要素两侧等距或不等距 | 河道两侧保护带 |

---

## 2. 参数选择指南

### 2.1 距离单位

| 坐标系类型 | 距离单位 | 说明 |
|-----------|----------|------|
| 投影坐标系（EPSG:4527） | 米 (m) | 直接使用，精度最高 |
| 地理坐标系（EPSG:4490） | 度 (degree) | 不推荐，1°≈111km 随纬度变化 |

> **最佳实践**：始终在投影坐标系下进行缓冲分析，避免度→米换算误差。

### 2.2 端点样式（cap_style）

| 样式 | 值 | 效果 | 适用 |
|------|----|------|------|
| round | 1 | 圆头端点（默认） | 通用场景 |
| flat | 2 | 平直端点 | 道路段末端 |
| square | 3 | 方形端点 | 建筑退让 |

### 2.3 融合选项（dissolve）

| 选项 | 说明 |
|------|------|
| `dissolve=False` | 保留每个要素的独立缓冲区（默认） |
| `dissolve=True` | 合并所有重叠缓冲区为一个整体 |

---

## 3. 单环缓冲区

```python
import geopandas as gpd
from shapely.geometry import Point

# Read river data (projected CRS in meters)
rivers = gpd.read_file("rivers.shp")

# Single ring buffer: 50m protection zone
rivers['buffer_50m'] = rivers.geometry.buffer(50)

# Dissolved buffer (merged into one polygon)
buffer_dissolved = rivers.geometry.buffer(50).unary_union

# Save buffer result
buffer_gdf = gpd.GeoDataFrame(geometry=[buffer_dissolved], crs=rivers.crs)
buffer_gdf.to_file("river_buffer_50m.shp", encoding='utf-8')
```

---

## 4. 多环缓冲区

```python
import geopandas as gpd
from shapely.ops import unary_union

facilities = gpd.read_file("facilities.shp")

# Multi-ring buffer distances (meters)
distances = [100, 300, 500, 1000]

# Create concentric ring buffers
for d in distances:
    facilities[f'buf_{d}m'] = facilities.geometry.buffer(d)

# Create donut rings (between consecutive distances)
rings = []
for i in range(len(distances)):
    inner = facilities.geometry.buffer(distances[i - 1] if i > 0 else 0)
    outer = facilities.geometry.buffer(distances[i])
    ring = outer.difference(inner.unary_union) if i > 0 else outer
    rings.append(ring)

# Build ring GeoDataFrame with distance labels
import pandas as pd
ring_records = []
for i, ring_geom in enumerate(rings):
    d = distances[i]
    prev_d = distances[i - 1] if i > 0 else 0
    ring_records.append({
        'min_dist': prev_d,
        'max_dist': d,
        'geometry': ring_geom
    })
ring_gdf = gpd.GeoDataFrame(ring_records, crs=facilities.crs)
```

---

## 5. 变距离缓冲区

```python
import geopandas as gpd

roads = gpd.read_file("roads.shp")

# Buffer distance based on road class attribute
buffer_distances = {
    'highway': 100,
    'primary': 50,
    'secondary': 30,
    'tertiary': 15
}

roads['buffer_dist'] = roads['road_class'].map(buffer_distances).fillna(20)
roads['buffer_geom'] = roads.apply(
    lambda row: row.geometry.buffer(row['buffer_dist']), axis=1
)

# Create buffer GeoDataFrame
buffer_gdf = roads.copy()
buffer_gdf['geometry'] = roads['buffer_geom']
buffer_gdf = buffer_gdf.dissolve()  # Merge overlapping buffers
```

---

## 6. 邻近分析（Nearest Neighbor）

```python
import geopandas as gpd
from shapely.ops import nearest_points

farms = gpd.read_file("farms.shp")
markets = gpd.read_file("markets.shp")

# Find nearest market for each farm
def find_nearest(row, target_gdf):
    geom = row.geometry
    nearest_geom = nearest_points(geom, target_gdf.unary_union)[1]
    distance = geom.distance(nearest_geom)
    return distance

farms['nearest_market_dist'] = farms.apply(
    lambda row: find_nearest(row, markets), axis=1
)

# Using sjoin_nearest (GeoPandas >= 0.10)
result = gpd.sjoin_nearest(farms, markets, distance_col='dist_to_market')
```

---

## 7. 空间连接与距离筛选

```python
import geopandas as gpd

pollution_sources = gpd.read_file("pollution.shp")
farmland = gpd.read_file("farmland.shp")

# Step 1: Create 500m buffer around pollution sources
buffer_zone = pollution_sources.copy()
buffer_zone['geometry'] = pollution_sources.geometry.buffer(500)

# Step 2: Find farmland within buffer zone
affected = gpd.sjoin(farmland, buffer_zone, how='inner', predicate='intersects')

# Step 3: Calculate exact distances
def calc_distance(row, sources_gdf):
    return row.geometry.distance(sources_gdf.unary_union)

farmland['dist_to_pollution'] = farmland.apply(
    lambda row: calc_distance(row, pollution_sources), axis=1
)

# Step 4: Filter farmland within 500m
affected_farmland = farmland[farmland['dist_to_pollution'] <= 500]
print(f"受影响耕地面积: {affected_farmland.geometry.area.sum() / 666.667:.2f} 亩")
```

---

## 8. 农业应用场景

### 8.1 污染缓冲带划定

```python
# Industrial pollution 1000m buffer, agricultural waste 200m buffer
buffer_rules = {
    'industrial': 1000,
    'livestock_farm': 500,
    'waste_site': 200
}

for source_type, dist in buffer_rules.items():
    sources = pollution_sources[pollution_sources['type'] == source_type]
    if not sources.empty:
        buf = sources.geometry.buffer(dist).unary_union
        restricted = farmland[farmland.geometry.intersects(buf)]
        print(f"{source_type}: {len(restricted)} parcels affected")
```

### 8.2 道路邻近分析

```python
# Analyze farmland proximity to main roads
road_buffer = roads.geometry.buffer(200).unary_union
near_road = farmland[farmland.geometry.intersects(road_buffer)]
far_from_road = farmland[~farmland.geometry.intersects(road_buffer)]

print(f"道路200m内耕地: {len(near_road)} 块, {near_road.geometry.area.sum()/666.667:.1f} 亩")
print(f"道路200m外耕地: {len(far_from_road)} 块, {far_from_road.geometry.area.sum()/666.667:.1f} 亩")
```

---

## 9. 性能注意事项

| 场景 | 建议 |
|------|------|
| 大量要素（>10000） | 使用 STRtree 空间索引加速，先粗筛后精确计算 |
| 大距离缓冲（>10km） | 分块处理，避免内存溢出 |
| 复杂几何（多部件） | 先 `explode()` 再缓冲，或简化几何 |
| dissolve 操作 | 大量要素时先分组 dissolve，避免单次全量合并 |

```python
from shapely import STRtree

# Spatial index for efficient proximity queries
tree = STRtree(sources.geometry.values)
query_geom = farmland.geometry.values

# Batch nearest query
nearest_indices = tree.nearest(query_geom)
distances = [
    farmland.geometry.iloc[i].distance(sources.geometry.iloc[j])
    for i, j in enumerate(nearest_indices)
]
farmland['nearest_dist'] = distances
```

# 地形与水文分析参考

> 涵盖 DEM 预处理、坡度坡向、流向汇流、流域划分等地形水文分析方法。
> 适用于耕地坡度限制检查、水土流失评估、流域管理等农业场景。

---

## 1. DEM 预处理

### 1.1 填洼（Sink Filling）

DEM 中的洼地会导致流向计算错误，必须先填平：

```python
import numpy as np
import rasterio
from pysheds.grid import Grid

# Load DEM
grid = Grid.from_raster("dem.tif")
dem = grid.read_raster("dem.tif")

# Fill depressions (pits) in DEM
pit_filled = grid.fill_pits(dem)
inflated = grid.resolve_flats(pit_filled)
```

### 1.2 分辨率检查

| DEM 来源 | 分辨率 | 适用场景 |
|----------|--------|----------|
| SRTM 30m | 30m | 区域分析、流域划分 |
| ASTER GDEM 30m | 30m | 地形分析、坡度计算 |
| ALOS 12.5m | 12.5m | 精细地形、田块分析 |
| 无人机 DEM | 0.1-1m | 田间微地形、排水设计 |

> **注意**：坡度和流向计算结果对 DEM 分辨率非常敏感。
> 30m DEM 适合流域级分析，田间工程建议用 ≤5m 分辨率。

---

## 2. 坡度计算与分类

### 2.1 坡度计算方法

| 方法 | 说明 |
|------|------|
| 最大坡度（Horn） | 3×3邻域最大高程差，最常用 |
| 平均坡度 | 多方向平均，更平滑 |

### 2.2 耕地坡度分级标准（中国）

| 坡度级别 | 坡度范围 | 耕地政策 |
|---------|----------|----------|
| Ⅰ级 | ≤2° | 优质耕地 |
| Ⅱ级 | 2°~6° | 适宜耕作 |
| Ⅲ级 | 6°~15° | 需水土保持措施 |
| Ⅳ级 | 15°~25° | 限制耕作，建议梯田 |
| Ⅴ级 | **>25°** | **禁止开垦为耕地**（退耕还林） |

```python
import numpy as np
import rasterio

with rasterio.open("dem.tif") as src:
    dem = src.read(1).astype(float)
    resolution = src.res[0]  # pixel size in meters

# Calculate slope using numpy gradient
dy, dx = np.gradient(dem, resolution)
slope_rad = np.arctan(np.sqrt(dx**2 + dy**2))
slope_deg = np.degrees(slope_rad)

# Classify slope for farmland suitability
slope_class = np.zeros_like(slope_deg, dtype=np.int8)
slope_class[slope_deg <= 2] = 1
slope_class[(slope_deg > 2) & (slope_deg <= 6)] = 2
slope_class[(slope_deg > 6) & (slope_deg <= 15)] = 3
slope_class[(slope_deg > 15) & (slope_deg <= 25)] = 4
slope_class[slope_deg > 25] = 5

# Identify farmland on steep slopes (>25°, should be retired)
steep_farmland = (slope_deg > 25)
print(f"坡度>25°区域面积: {np.sum(steep_farmland) * resolution**2 / 666.667:.1f} 亩")
```

---

## 3. 坡向分析

| 坡向分类 | 角度范围 | 特征 |
|---------|----------|------|
| 北坡 | 337.5°~22.5° | 阴坡，日照少 |
| 东北坡 | 22.5°~67.5° | 半阴坡 |
| 东坡 | 67.5°~112.5° | 上午日照 |
| 东南坡 | 112.5°~157.5° | 半阳坡 |
| 南坡 | 157.5°~202.5° | 阳坡，日照充足 |
| 西南坡 | 202.5°~247.5° | 半阳坡 |
| 西坡 | 247.5°~292.5° | 下午日照 |
| 西北坡 | 292.5°~337.5° | 半阴坡 |

```python
# Calculate aspect
aspect_rad = np.arctan2(-dx, dy)
aspect_deg = np.degrees(aspect_rad)
aspect_deg = np.where(aspect_deg < 0, 360 + aspect_deg, aspect_deg)

# Classify into sun exposure categories
sun_class = np.zeros_like(aspect_deg, dtype=np.int8)
sun_class[(aspect_deg >= 157.5) & (aspect_deg < 202.5)] = 1   # South (sunny)
sun_class[(aspect_deg >= 112.5) & (aspect_deg < 157.5)] = 2   # SE
sun_class[(aspect_deg >= 202.5) & (aspect_deg < 247.5)] = 2   # SW
sun_class[(aspect_deg >= 67.5) & (aspect_deg < 112.5)] = 3    # East
sun_class[(aspect_deg >= 247.5) & (aspect_deg < 292.5)] = 3   # West
sun_class[(aspect_deg >= 22.5) & (aspect_deg < 67.5)] = 4     # NE
sun_class[(aspect_deg >= 292.5) & (aspect_deg < 337.5)] = 4   # NW
```

---

## 4. 山体阴影（Hillshade）

```python
# Hillshade calculation
azimuth = 315  # light direction (degrees from north)
altitude = 45  # light elevation angle (degrees)

az_rad = np.radians(360 - azimuth + 90)
alt_rad = np.radians(altitude)

hillshade = (
    np.sin(alt_rad) * np.cos(slope_rad) +
    np.cos(alt_rad) * np.sin(slope_rad) * np.cos(az_rad - aspect_rad)
)
hillshade = np.clip(hillshade * 255, 0, 255).astype(np.uint8)
```

---

## 5. 等高线生成

```python
import matplotlib.pyplot as plt
import rasterio

with rasterio.open("dem.tif") as src:
    dem = src.read(1)
    transform = src.transform

fig, ax = plt.subplots()
# Generate contour lines at 10m intervals
cs = ax.contour(dem, levels=np.arange(dem.min(), dem.max(), 10),
                extent=[transform[2], transform[2] + dem.shape[1]*transform[0],
                        transform[5] + dem.shape[0]*transform[4], transform[5]])

# Export contour lines as GeoDataFrame
from shapely.geometry import LineString
contours = []
for level, collection in zip(cs.levels, cs.collections):
    for path in collection.get_paths():
        vertices = path.vertices
        coords = [(transform[2] + v[0]*transform[0], 
                   transform[5] + v[1]*transform[4]) for v in vertices]
        if len(coords) > 1:
            contours.append({'elevation': level, 'geometry': LineString(coords)})

contour_gdf = gpd.GeoDataFrame(contours, crs=src.crs)
contour_gdf.to_file("contours_10m.gpkg", driver='GPKG')
```

---

## 6. 流向与汇流分析

### 6.1 D8 流向算法

D8 算法将每个像元的水流分配到 8 个邻域中坡度最陡的方向：

```python
from pysheds.grid import Grid

grid = Grid.from_raster("dem_filled.tif")
dem = grid.read_raster("dem_filled.tif")

# D8 flow direction
fdir = grid.flowdir(dem, routing='d8')

# Flow accumulation
acc = grid.accumulation(fdir)
```

### 6.2 河网提取

```python
# Extract stream network from flow accumulation
# Threshold: cells with accumulation > 1000 are streams
stream_threshold = 1000
streams = acc > stream_threshold

# Vectorize stream network
from rasterio.features import shapes
import geopandas as gpd

with rasterio.open("dem_filled.tif") as src:
    transform = src.transform

stream_features = (
    {'properties': {'type': 'stream'}, 'geometry': geom}
    for geom, val in shapes(streams.astype(np.uint8), transform=transform)
    if val == 1
)
stream_gdf = gpd.GeoDataFrame.from_features(stream_features, crs=src.crs)
stream_gdf.to_file("stream_network.shp", encoding='utf-8')
```

---

## 7. 流域划分

```python
from pysheds.grid import Grid

grid = Grid.from_raster("dem_filled.tif")
dem = grid.read_raster("dem_filled.tif")
fdir = grid.flowdir(dem, routing='d8')

# Pour point (outlet) coordinates
pour_point = (x_coord, y_coord)

# Delineate watershed from pour point
catch = grid.catchment(x=pour_point[0], y=pour_point[1], dirmap=fdir)

# Full basin partition using stream order
acc = grid.accumulation(fdir)
branches = grid.extract_river_network(fdir, acc > 500)
```

---

## 8. 性能注意事项

| 数据规模 | DEM 分辨率 | 建议 |
|----------|-----------|------|
| < 10km² | ≤ 5m | pysheds 可直接处理 |
| 10-100km² | 10-30m | 分块填洼，整体流向计算 |
| > 1000km² | ≥ 30m | 使用 RichDEM（C++ 后端） |
| 超大流域 | 90m+ | 预处理降采样后分析 |

```python
# For large DEMs, use windowed processing
import rasterio
from rasterio.windows import Window

with rasterio.open("large_dem.tif") as src:
    chunk_size = 2000
    for row_off in range(0, src.height, chunk_size):
        for col_off in range(0, src.width, chunk_size):
            window = Window(col_off, row_off, 
                          min(chunk_size, src.width - col_off),
                          min(chunk_size, src.height - row_off))
            chunk = src.read(1, window=window)
            # Process chunk...
```

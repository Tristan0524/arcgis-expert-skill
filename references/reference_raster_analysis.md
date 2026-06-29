# 栅格分析参考

> 涵盖地图代数、区域统计、重分类、栅格镶嵌、焦点统计、条件操作等栅格分析方法。
> 适用于遥感影像处理、植被指数计算、地形分析等农业场景。

---

## 1. 地图代数表达式

### 1.1 常用植被/遥感指数

| 指数 | 公式 | 用途 | 值域 |
|------|------|------|------|
| NDVI | (NIR - Red) / (NIR + Red) | 植被覆盖度 | -1 ~ +1 |
| NDWI | (Green - NIR) / (Green + NIR) | 水体提取 | -1 ~ +1 |
| EVI | 2.5×(NIR-Red)/(NIR+6×Red-7.5×Blue+1) | 增强植被指数 | -1 ~ +1 |
| NDBI | (SWIR - NIR) / (SWIR + NIR) | 建筑用地 | -1 ~ +1 |
| SAVI | ((NIR-Red)/(NIR+Red+L))×(1+L), L=0.5 | 土壤修正植被指数 | -1 ~ +1 |
| MSAVI | 修正型，自适应L值 | 稀疏植被区 | -1 ~ +1 |

### 1.2 波段运算代码

```python
import rasterio
import numpy as np

with rasterio.open("landsat_multiband.tif") as src:
    # Band indices (1-based): B2=Blue, B3=Green, B4=Red, B5=NIR
    red = src.read(4).astype(float)
    nir = src.read(5).astype(float)
    
    # NDVI calculation with nodata handling
    np.seterr(divide='ignore', invalid='ignore')
    ndvi = (nir - red) / (nir + red)
    ndvi[np.isnan(ndvi)] = -9999

# Save NDVI as GeoTIFF
with rasterio.open("ndvi.tif", 'w', driver='GTiff',
                   height=ndvi.shape[0], width=ndvi.shape[1],
                   count=1, dtype='float32', crs=src.crs,
                   transform=src.transform, nodata=-9999) as dst:
    dst.write(ndvi, 1)
```

---

## 2. 区域统计（Zonal Statistics）

矢量分区 → 栅格统计 → 结果关联的工作流：

```python
import rasterio
import geopandas as gpd
from rasterstats import zonal_stats

# Read raster and vector zones
raster_path = "ndvi.tif"
zones = gpd.read_file("village_boundaries.shp")

# Ensure same CRS
with rasterio.open(raster_path) as src:
    if zones.crs != src.crs:
        zones = zones.to_crs(src.crs)

# Calculate zonal statistics per village
stats = zonal_stats(
    zones,
    raster_path,
    stats=['min', 'max', 'mean', 'median', 'std', 'count'],
    nodata=-9999,
    all_touched=True
)

# Merge stats back to GeoDataFrame
import pandas as pd
stats_df = pd.DataFrame(stats)
result = zones.join(stats_df)

# Rename for clarity
result.rename(columns={
    'mean': 'ndvi_mean', 'max': 'ndvi_max',
    'min': 'ndvi_min', 'std': 'ndvi_std'
}, inplace=True)

# Save result
result.to_file("village_ndvi_stats.gpkg", driver='GPKG')
```

---

## 3. 重分类方法

### 3.1 值映射表

```python
import rasterio
import numpy as np

# Reclassification table: old_value -> new_class
reclass_table = {
    1: 10,   # 耕地 -> 农业用地
    2: 10,   # 园地 -> 农业用地
    3: 20,   # 林地 -> 生态用地
    4: 30,   # 草地 -> 生态用地
    5: 40,   # 水体 -> 水域
    6: 50,   # 建设用地 -> 建设
}

with rasterio.open("landcover.tif") as src:
    data = src.read(1)
    result = np.copy(data)
    for old_val, new_val in reclass_table.items():
        result[data == old_val] = new_val
```

### 3.2 范围重分类

```python
# Range-based reclassification for NDVI
# [-1, 0) -> 1 (bare/water), [0, 0.2) -> 2 (sparse), 
# [0.2, 0.5) -> 3 (moderate), [0.5, 1] -> 4 (dense)
with rasterio.open("ndvi.tif") as src:
    ndvi = src.read(1).astype(float)

classified = np.zeros_like(ndvi, dtype=np.int16)
classified[(ndvi >= -1) & (ndvi < 0)] = 1
classified[(ndvi >= 0) & (ndvi < 0.2)] = 2
classified[(ndvi >= 0.2) & (ndvi < 0.5)] = 3
classified[(ndvi >= 0.5) & (ndvi <= 1)] = 4
classified[ndvi == -9999] = 0  # nodata
```

---

## 4. 栅格镶嵌（Mosaic）

| 方法 | 说明 | 适用 |
|------|------|------|
| first | 取第一个栅格值（按顺序） | 时间优先数据 |
| last | 取最后一个栅格值 | 最新数据优先 |
| mean | 重叠区域取均值 | 平滑过渡 |
| min / max | 取最小/最大值 | 保守/激进分析 |
| blend | 加权混合 | 消除接缝 |

```python
from rasterio.merge import merge
from rasterio import open as rio_open
import glob

# Collect all tile files
tile_files = glob.glob("tiles/*.tif")
datasets = [rio_open(f) for f in tile_files]

# Merge with 'mean' method for smooth blending
mosaic, transform = merge(datasets, method='mean')

# Save merged result
with rio_open(tile_files[0]) as ref:
    profile = ref.profile.copy()
profile.update(
    height=mosaic.shape[1], width=mosaic.shape[2],
    transform=transform
)
with rio_open("mosaic_mean.tif", 'w', **profile) as dst:
    dst.write(mosaic)

# Close all datasets
for ds in datasets:
    ds.close()
```

---

## 5. 焦点统计（Focal Statistics）

```python
from scipy.ndimage import uniform_filter, generic_filter
import numpy as np
import rasterio

with rasterio.open("dem.tif") as src:
    dem = src.read(1).astype(float)

# Mean filter (3x3 window)
mean_3x3 = uniform_filter(dem, size=3, mode='nearest')

# Max filter (5x5 window)
max_5x5 = generic_filter(dem, np.max, size=5, mode='nearest')

# Standard deviation (3x3)
std_3x3 = generic_filter(dem, np.std, size=3, mode='nearest')

# Custom: range (max - min) in 3x3 window
range_3x3 = generic_filter(dem, lambda x: x.max() - x.min(), size=3)
```

---

## 6. 条件操作（Con / SetNull / IsNull）

```python
import numpy as np
import rasterio

with rasterio.open("ndvi.tif") as src:
    ndvi = src.read(1).astype(float)

# Con: conditional assignment (like ArcGIS Con)
# If NDVI > 0.5 then 1 (vegetation), else 0
vegetation = np.where(ndvi > 0.5, 1, 0)

# SetNull: set pixels to nodata based on condition
ndvi_clean = np.where(ndvi < -0.1, -9999, ndvi)

# IsNull: identify nodata pixels
null_mask = (ndvi == -9999)

# Multi-condition: combine multiple rasters
with rasterio.open("slope.tif") as src:
    slope = src.read(1).astype(float)

# Suitable area: NDVI > 0.3 AND slope < 15 degrees
suitable = np.where((ndvi > 0.3) & (slope < 15), 1, 0)
```

---

## 7. 欧氏距离栅格

```python
from scipy.ndimage import distance_transform_edt
import rasterio
import numpy as np

with rasterio.open("landcover.tif") as src:
    lc = src.read(1)
    pixel_size = src.res[0]  # assume square pixels

# Create binary mask: 1 = water bodies, 0 = others
water_mask = (lc == 5).astype(np.uint8)

# Euclidean distance from water (in pixel units)
dist_pixels = distance_transform_edt(1 - water_mask)

# Convert to meters
dist_meters = dist_pixels * pixel_size
```

---

## 8. 栅格↔矢量转换

```python
import rasterio
from rasterio.features import shapes, rasterize
import geopandas as gpd

# Raster to Vector (polygonize)
with rasterio.open("classified.tif") as src:
    image = src.read(1)
    transform = src.transform

results = (
    {'properties': {'class': val}, 'geometry': geom}
    for geom, val in shapes(image, transform=transform)
    if val > 0
)
vector_gdf = gpd.GeoDataFrame.from_features(results, crs=src.crs)

# Vector to Raster (rasterize)
with rasterio.open("dem.tif") as ref:
    out_shape = (ref.height, ref.width)
    transform = ref.transform

shapes_iter = ((row.geometry, row['class']) for _, row in vector_gdf.iterrows())
rasterized = rasterize(
    shapes_iter,
    out_shape=out_shape,
    transform=transform,
    fill=0,
    dtype='int16'
)
```

---

## 9. 性能注意事项

| 操作 | 大数据集建议 |
|------|------------|
| NDVI 计算 | 分块读取（`windowed reading`），避免全量加载 |
| 区域统计 | 使用 `rasterstats` 的 `categorical=True` 加速分类统计 |
| 焦点统计 | `scipy.ndimage` 比纯 Python 循环快 100x |
| 镶嵌 | 先统一分辨率和 CRS，再 merge |
| 重分类 | 使用 `numpy.searchsorted` 代替多条件判断 |

```python
# Windowed reading for large rasters
with rasterio.open("large_raster.tif") as src:
    window = rasterio.windows.Window(col_off=0, row_off=0, width=1000, height=1000)
    chunk = src.read(1, window=window)
```

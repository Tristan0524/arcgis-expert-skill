# 地统计与插值参考

> 涵盖 IDW、克里金、样条等空间插值方法及其参数选择。
> 适用于土壤采样插值、养分分布制图、气象数据空间化等农业场景。

---

## 1. 插值方法选择决策树

```
采样点数 < 500？
├── 是 → 数据具有空间自相关？
│   ├── 是 → 克里金（Kriging）— 最优无偏估计
│   └── 否 → IDW 或 样条（Spline）
└── 否 → IDW（快速、稳定）
         或 分块克里金

数据是否需要平滑表面？
├── 是 → 样条（Spline）— 表面最光滑
└── 否 → IDW 或 克里金 — 保留局部变化
```

### 方法对比

| 特性 | IDW | 普通克里金 | 样条 |
|------|-----|-----------|------|
| 精确插值 | 是（过采样点） | 是 | 是 |
| 不确定度估计 | 无 | 有（方差图） | 无 |
| 计算速度 | 快 | 中等 | 快 |
| 外推能力 | 无 | 有限 | 有 |
| 平滑度 | 低（牛眼效应） | 中 | 高 |
| 参数复杂度 | 低 | 高 | 低 |
| 适用样本量 | >5000也可 | <5000为佳 | 任意 |

---

## 2. IDW（反距离加权）

### 2.1 参数说明

| 参数 | 说明 | 常用值 |
|------|------|--------|
| 幂指数 (p) | 距离衰减强度，p越大近距离权重越高 | 1.5~3.0（默认2.0） |
| 搜索半径 | 参与插值的最远距离 | 根据采样密度设定 |
| 最近邻数 | 最少参与点数 | 4~12 |
| 最大点数 | 最多参与点数 | 12~20 |

### 2.2 代码实现

```python
import numpy as np
from scipy.interpolate import griddata
import geopandas as gpd

# Load soil sample points
samples = gpd.read_file("soil_samples.shp")
points = np.array([(p.x, p.y) for p in samples.geometry])
values = samples['pH'].values

# Create prediction grid
bounds = samples.total_bounds
x_grid = np.linspace(bounds[0], bounds[2], 200)
y_grid = np.linspace(bounds[1], bounds[3], 200)
xx, yy = np.meshgrid(x_grid, y_grid)

# IDW interpolation (power=2)
def idw_interpolation(points, values, xi, power=2, k=12):
    """IDW interpolation with k-nearest neighbor search."""
    from scipy.spatial import cKDTree
    tree = cKDTree(points)
    grid_points = np.column_stack([xi.ravel()])
    
    dists, indices = tree.query(grid_points, k=k)
    weights = 1.0 / (dists ** power)
    weights[np.isinf(weights)] = 1e10  # handle zero distance
    
    weighted_sum = np.sum(weights * values[indices], axis=1)
    weight_total = np.sum(weights, axis=1)
    
    result = weighted_sum / weight_total
    return result.reshape(xi.shape)

grid_points = np.column_stack([xx.ravel(), yy.ravel()])
result = idw_interpolation(points, values, grid_points, power=2, k=12)
predicted = result.reshape(xx.shape)
```

---

## 3. 克里金（Kriging）

### 3.1 变差函数模型

| 模型 | 特点 | 适用 |
|------|------|------|
| 球形（Spherical） | 有明确变程，超出后无相关性 | 土壤属性、养分 |
| 指数（Exponential） | 渐近趋近基台值 | 连续渐变现象 |
| 高斯（Gaussian） | 原点处抛物线形，极平滑 | 高程、温度 |

### 3.2 变差函数分析

```python
from pykrige.ok import OrdinaryKriging
from pykrige.uk import UniversalKriging
import numpy as np

# Ordinary Kriging
ok = OrdinaryKriging(
    points[:, 0], points[:, 1], values,
    variogram_model='spherical',  # 'spherical', 'exponential', 'gaussian'
    nlags=15,                     # number of lag distance bins
    verbose=True
)

# Display variogram parameters
print(f"Nugget: {ok.variogram_model_parameters[0]:.4f}")
print(f"Sill: {ok.variogram_model_parameters[1]:.4f}")
print(f"Range: {ok.variogram_model_parameters[2]:.4f}")

# Predict on grid
z_pred, ss_pred = ok.execute('grid', x_grid, y_grid)

# z_pred: predicted values, ss_pred: prediction variance
print(f"预测值范围: {z_pred.min():.2f} ~ {z_pred.max():.2f}")
print(f"方差范围: {ss_pred.min():.4f} ~ {ss_pred.max():.4f}")
```

### 3.3 Universal Kriging（含趋势）

```python
# Universal Kriging with linear drift
uk = UniversalKriging(
    points[:, 0], points[:, 1], values,
    variogram_model='exponential',
    drift_terms=['linear']  # accounts for regional trend
)
z_uk, ss_uk = uk.execute('grid', x_grid, y_grid)
```

---

## 4. 交叉验证

```python
from sklearn.model_selection import LeaveOneOut
from sklearn.metrics import mean_squared_error, r2_score

def cross_validate_kriging(points, values, variogram_model='spherical'):
    """Leave-one-out cross-validation for kriging."""
    loo = LeaveOneOut()
    y_true, y_pred = [], []
    
    for train_idx, test_idx in loo.split(points):
        ok = OrdinaryKriging(
            points[train_idx, 0], points[train_idx, 1], values[train_idx],
            variogram_model=variogram_model, verbose=False
        )
        z, _ = ok.execute('points', points[test_idx, 0], points[test_idx, 1])
        y_true.append(values[test_idx[0]])
        y_pred.append(z[0])
    
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2 = r2_score(y_true, y_pred)
    return rmse, r2

rmse, r2 = cross_validate_kriging(points, values)
print(f"RMSE: {rmse:.4f}, R²: {r2:.4f}")
```

---

## 5. 性能限制与建议

| 样本量 | 推荐方法 | 说明 |
|--------|---------|------|
| < 100 | 克里金 | 变差函数拟合可能不稳定 |
| 100-500 | 克里金 | 最佳适用范围 |
| 500-5000 | 克里金（分块） | 计算量增大，可用局部克里金 |
| > 5000 | **IDW** | 克里金矩阵运算过慢 |
| > 50000 | IDW + 空间索引 | 使用 KD-tree 加速邻域搜索 |

> **注意**：克里金变差函数矩阵求逆复杂度为 O(n³)，样本量每增加一倍时间增约8倍。

---

## 6. 农业应用：土壤养分分布图

```python
import rasterio
from rasterio.transform import from_bounds

# Soil sampling data
samples = gpd.read_file("soil_nitrogen.shp")
points = np.array([(p.x, p.y) for p in samples.geometry])
nitrogen = samples['N_content'].values

# Create prediction grid matching DEM extent
with rasterio.open("dem.tif") as dem:
    transform = dem.transform
    width, height = dem.width, dem.height
    x_grid = np.linspace(dem.bounds.left, dem.bounds.right, width)
    y_grid = np.linspace(dem.bounds.bottom, dem.bounds.top, height)

# Kriging interpolation
ok = OrdinaryKriging(points[:, 0], points[:, 1], nitrogen,
                     variogram_model='spherical', nlags=12)
z_pred, ss_pred = ok.execute('grid', x_grid, y_grid)

# Save as GeoTIFF
with rasterio.open("soil_nitrogen_kriging.tif", 'w', driver='GTiff',
                   height=height, width=width, count=1,
                   dtype='float32', crs=dem.crs,
                   transform=transform, nodata=-9999) as dst:
    dst.write(np.flipud(z_pred), 1)  # flip to match raster orientation
```

# 空间统计参考

> 涵盖空间自相关、热点分析、局部聚类、方向性分布等空间统计方法。
> 适用于耕地变化检测、农业产量空间分析、设施布局评估等场景。

---

## 1. 空间权重矩阵

| 类型 | 原理 | 适用场景 |
|------|------|----------|
| Queen 邻接 | 共享边或顶点（8邻域） | 面状数据（村界、地块） |
| Rook 邻接 | 仅共享边（4邻域） | 规则网格数据 |
| KNN | K个最近邻（K=4~8） | 点状数据（采样点） |
| Distance | 距离阈值内所有邻居 | 不规则分布数据 |
| Kernel | 距离衰减加权 | 连续空间分析 |

```python
import geopandas as gpd
from libpysal.weights import Queen, KNN, DistanceBand

villages = gpd.read_file("villages.shp")

# Queen contiguity (shared edge or vertex)
w_queen = Queen.from_dataframe(villages)
w_queen.transform = 'r'  # row-standardize

# K nearest neighbors (for point data)
w_knn = KNN.from_dataframe(villages, k=6)
w_knn.transform = 'r'

# Distance-based (threshold distance)
w_dist = DistanceBand.from_dataframe(villages, threshold=5000)
w_dist.transform = 'r'
```

---

## 2. 全局空间自相关（Global Moran's I）

### 2.1 结果解释

| Moran's I 值 | 含义 | 空间模式 |
|-------------|------|----------|
| 接近 +1 | 强正自相关 | 相似值聚集（高-高、低-低） |
| 接近 0 | 无自相关 | 随机分布 |
| 接近 -1 | 强负自相关 | 相异值相邻（棋盘格） |

**统计显著性**：
- **p-value < 0.05** 且 **|z-score| > 1.96** → 空间模式显著（95%置信）
- p-value < 0.01 且 |z-score| > 2.58 → 高度显著（99%置信）

### 2.2 计算代码

```python
import esda
import numpy as np

# Farmland area ratio per village
y = villages['farmland_ratio'].values

# Global Moran's I
mi = esda.Moran(y, w_queen, permutations=999)

print(f"Moran's I: {mi.I:.4f}")
print(f"p-value: {mi.p_sim:.4f}")
print(f"z-score: {mi.z_sim:.4f}")
print(f"Expected I (random): {mi.EI:.4f}")

# Interpretation
if mi.p_sim < 0.05:
    if mi.I > 0:
        print("显著正自相关：耕地分布呈聚集模式")
    else:
        print("显著负自相关：耕地分布呈分散模式")
else:
    print("空间分布不显著（随机分布）")
```

---

## 3. Geary's C

| 指标 | 值域 | 正自相关 | 随机 | 负自相关 |
|------|------|---------|------|---------|
| Moran's I | [-1, +1] | > 0 | ≈ 0 | < 0 |
| Geary's C | [0, 2] | < 1 | ≈ 1 | > 1 |

```python
gc = esda.Geary(y, w_queen, permutations=999)
print(f"Geary's C: {gc.C:.4f}")
print(f"p-value: {gc.p_sim:.4f}")
# Geary's C < 1 indicates positive spatial autocorrelation
```

---

## 4. 热点分析（Getis-Ord Gi*）

### 4.1 显著性与解释

| Gi* z-score | 含义 | 分类 |
|-------------|------|------|
| z > 2.58 | 高值显著聚集（99%置信） | **热点区域** |
| z > 1.96 | 高值较显著聚集（95%置信） | 热点区域 |
| -1.96 ≤ z ≤ 1.96 | 无显著聚集 | 不显著 |
| z < -1.96 | 低值较显著聚集 | **冷点区域** |
| z < -2.58 | 低值显著聚集（99%置信） | 冷点区域 |

```python
from libpysal.weights import DistanceBand

# Distance-based weight for hot spot analysis
w_hotspot = DistanceBand.from_dataframe(villages, threshold=10000)
w_hotspot.transform = 'b'  # binary weights

gi_star = esda.G_Local(y, w_hotspot, transform='B')

villages['gi_zscore'] = gi_star.z_sim
villages['gi_pvalue'] = gi_star.p_sim

# Classify hot/cold spots
def classify_hotspot(z):
    if z > 2.58: return '热点 (99%)'
    if z > 1.96: return '热点 (95%)'
    if z < -2.58: return '冷点 (99%)'
    if z < -1.96: return '冷点 (95%)'
    return '不显著'

villages['hotspot_class'] = villages['gi_zscore'].apply(classify_hotspot)
```

---

## 5. 局部 Moran's I（LISA）

### 5.1 象限解释

| 象限 | 含义 | 空间模式 |
|------|------|----------|
| **HH** | 高值被高值包围 | 热点聚集区 |
| **LL** | 低值被低值包围 | 冷点聚集区 |
| **HL** | 高值被低值包围 | 空间异常值 |
| **LH** | 低值被高值包围 | 空间异常值 |

```python
lisa = esda.Moran_Local(y, w_queen, permutations=999)

# LISA cluster map classification
# q: 1=HH, 2=LH, 3=LL, 4=HL
villages['lisa_q'] = lisa.q
villages['lisa_p'] = lisa.p_sim

# Only keep significant clusters (p < 0.05)
villages['lisa_sig'] = np.where(
    lisa.p_sim < 0.05, lisa.q, 0  # 0 = not significant
)

cluster_labels = {0: '不显著', 1: 'HH (高-高)', 2: 'LH (低-高)',
                  3: 'LL (低-低)', 4: 'HL (高-低)'}
villages['lisa_label'] = villages['lisa_sig'].map(cluster_labels)
```

---

## 6. 标准差椭圆（方向性分布）

```python
import numpy as np

def standard_deviational_ellipse(gdf, field=None):
    """Calculate standard deviational ellipse for point features."""
    coords = np.array([(g.centroid.x, g.centroid.y) for g in gdf.geometry])
    
    if field is not None:
        weights = gdf[field].values
        weights = weights / weights.sum()
    else:
        weights = np.ones(len(coords)) / len(coords)
    
    # Weighted mean center
    mean_x = np.sum(coords[:, 0] * weights)
    mean_y = np.sum(coords[:, 1] * weights)
    
    # Deviations from mean
    dx = coords[:, 0] - mean_x
    dy = coords[:, 1] - mean_y
    
    # Calculate rotation angle
    A = np.sum(weights * (dx**2 - dy**2))
    B = np.sqrt(A**2 + 4 * (np.sum(weights * dx * dy))**2)
    C = 2 * np.sum(weights * dx * dy)
    theta = np.arctan2(A + B, C) / 2
    
    # Standard distances along axes
    cos_t, sin_t = np.cos(theta), np.sin(theta)
    sigma_x = np.sqrt(np.sum(weights * (dx*cos_t + dy*sin_t)**2))
    sigma_y = np.sqrt(np.sum(weights * (-dx*sin_t + dy*cos_t)**2))
    
    return mean_x, mean_y, sigma_x, sigma_y, np.degrees(theta)

# Usage: analyze farmland distribution direction
cx, cy, sx, sy, angle = standard_deviational_ellipse(farmland_gdf, 'area')
print(f"中心: ({cx:.0f}, {cy:.0f})")
print(f"X标准距: {sx:.0f}m, Y标准距: {sy:.0f}m")
print(f"旋转角: {angle:.1f}°")
```

---

## 7. 农业应用：耕地变化热点分析

```python
import geopandas as gpd
import esda
from libpysal.weights import Queen

# Load farmland change data (two periods)
change = gpd.read_file("farmland_change.shp")
change['area_change'] = change['area_2026'] - change['area_2020']
change['change_rate'] = change['area_change'] / change['area_2020']

# Build spatial weights
w = Queen.from_dataframe(change)
w.transform = 'r'

# Hot spot analysis on change rate
gi = esda.G_Local(change['change_rate'].values, w, transform='B')

# Map significant hotspots of farmland loss
change['gi_z'] = gi.z_sim
loss_hotspots = change[(change['gi_z'] < -1.96)]  # cold spots = farmland loss clusters
gain_hotspots = change[(change['gi_z'] > 1.96)]   # hot spots = farmland gain clusters

print(f"耕地减少热点村数: {len(loss_hotspots)}")
print(f"耕地增加热点村数: {len(gain_hotspots)}")
```

# 制图与可视化参考

> 涵盖分类方法、色彩方案、静态地图、交互式 Web 地图、中文标注等制图技术。
> 适用于农业数据可视化、专题图制作、报告配图等场景。

---

## 1. 分类方法选择

| 方法 | 原理 | 适用数据类型 |
|------|------|-------------|
| 自然间断（Natural Breaks / Jenks） | 最小化类内方差 | 不均匀分布数据 |
| 等间距（Equal Interval） | 等分数据范围 | 均匀分布数据 |
| 分位数（Quantile） | 每类数量相等 | 偏态分布 |
| Jenks-Caspall | Jenks 的快速近似 | 大数据集 |
| 最大断点（Maximum Breaks） | 在最大间隔处分类 | 有明显断点的数据 |
| 手动分类 | 自定义断点 | 有标准分级时 |

```python
import mapclassify
import numpy as np

data = np.array([2.1, 3.5, 4.8, 7.2, 8.9, 12.3, 15.6, 22.1, 35.8, 50.2])

# Compare classification methods
classifiers = {
    'NaturalBreaks': mapclassify.NaturalBreaks(data, k=5),
    'EqualInterval': mapclassify.EqualInterval(data, k=5),
    'Quantiles': mapclassify.Quantiles(data, k=5),
    'JenksCaspall': mapclassify.JenksCaspall(data, k=5),
}

for name, cls in classifiers.items():
    print(f"{name}: bins={cls.bins}, counts={cls.counts}")
```

---

## 2. 色彩方案设计

| 类型 | 用途 | matplotlib 色板 |
|------|------|-----------------|
| 连续型（Sequential） | 低→高渐变 | `YlGn`, `Blues`, `RdYlGn` |
| 发散型（Diverging） | 正负差异 | `RdBu`, `coolwarm`, `BrBG` |
| 离散型（Qualitative） | 类别区分 | `Set2`, `tab10`, `Paired` |
| 感知均匀（Perceptual） | 精确读数 | `viridis`, `plasma`, `cividis` |

**农业常用配色**：
- 耕地：绿色系（`YlGn`）
- 产量/NDVI：红绿发散（`RdYlGn`）
- 坡度：棕黄色系（`YlOrBr`）
- 热点分析：红蓝发散（`RdBu`）

---

## 3. 静态地图制作

```python
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib
import mapclassify

# Set Chinese font support
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

farmland = gpd.read_file("farmland.shp")

fig, ax = plt.subplots(1, 1, figsize=(12, 10))

# Choropleth map with natural breaks classification
farmland.plot(
    column='area_mu',
    scheme='NaturalBreaks', k=5,
    cmap='YlGn',
    legend=True,
    legend_kwds={'loc': 'lower right', 'fontsize': 10},
    edgecolor='gray', linewidth=0.5,
    ax=ax
)

ax.set_title('浠水县耕地面积分布（亩）', fontsize=16, fontweight='bold')
ax.set_axis_off()

# Add scale bar and north arrow
from matplotlib_scalebar.scalebar import ScaleBar
ax.add_artist(ScaleBar(1, location='lower left'))

plt.tight_layout()
plt.savefig("farmland_map.png", dpi=300, bbox_inches='tight')
plt.close()
```

---

## 4. 交互式 Web 地图（folium）

```python
import folium
import geopandas as gpd
import branca.colormap as cm

farmland = gpd.read_file("farmland.shp")
farmland_web = farmland.to_crs(epsg=4326)  # folium requires WGS84

# Initialize map centered on data centroid
center = [farmland_web.geometry.centroid.y.mean(),
          farmland_web.geometry.centroid.x.mean()]
m = folium.Map(location=center, zoom_start=12, tiles='OpenStreetMap')

# Add choropleth layer
folium.Choropleth(
    geo_data=farmland_web.__geo_interface__,
    data=farmland_web,
    columns=['XZQC', 'area_mu'],
    key_on='feature.properties.XZQC',
    fill_color='YlGn',
    fill_opacity=0.7,
    line_opacity=0.3,
    legend_name='耕地面积（亩）'
).add_to(m)

# Add markers for key facilities
for _, row in facilities.iterrows():
    folium.Marker(
        location=[row.geometry.y, row.geometry.x],
        popup=f"{row['name']}: {row['type']}",
        icon=folium.Icon(color='red', icon='info-sign')
    ).add_to(m)

# Layer control
folium.LayerControl().add_to(m)

m.save("interactive_map.html")
```

### 4.1 热力图

```python
from folium.plugins import HeatMap

points = gpd.read_file("sample_points.shp").to_crs(epsg=4326)
heat_data = [[p.y, p.x, w] for p, w in 
             zip(points.geometry, points['weight'])]

HeatMap(heat_data, radius=15, blur=10).add_to(m)
```

---

## 5. 底图集成（contextily）

```python
import contextily as ctx
import matplotlib.pyplot as plt

# Data must be in Web Mercator (EPSG:3857) for web tiles
farmland_3857 = farmland.to_crs(epsg=3857)

fig, ax = plt.subplots(figsize=(12, 10))
farmland_3857.plot(column='area_mu', cmap='YlGn', alpha=0.6,
                   edgecolor='gray', ax=ax)

# Add basemap tiles
ctx.add_basemap(ax, source=ctx.providers.OpenStreetMap.Mapnik, zoom=12)
# Alternative tile sources:
# ctx.providers.Esri.WorldImagery (satellite)
# ctx.providers.CartoDB.Positron (light gray)

ax.set_axis_off()
plt.savefig("map_with_basemap.png", dpi=300, bbox_inches='tight')
```

---

## 6. 布局元素

```python
import matplotlib.pyplot as plt
from matplotlib_scalebar.scalebar import ScaleBar
from matplotlib.patches import FancyArrow

fig, ax = plt.subplots(figsize=(10, 8))
farmland.plot(column='type', categorical=True, cmap='Set2', ax=ax)

# Scale bar
scalebar = ScaleBar(1, units='m', location='lower left',
                    frameon=True, box_alpha=0.8)
ax.add_artist(scalebar)

# North arrow (manual)
ax.annotate('N', xy=(0.95, 0.95), xycoords='axes fraction',
            fontsize=20, ha='center', fontweight='bold',
            arrowprops=dict(arrowstyle='->', lw=2, color='black'))

# Legend with Chinese labels
handles = [plt.Rectangle((0, 0), 1, 1, fc='green', alpha=0.6),
           plt.Rectangle((0, 0), 1, 1, fc='orange', alpha=0.6)]
ax.legend(handles, ['耕地', '园地'], loc='upper left', fontsize=12)

ax.set_title('浠水县土地利用分类图', fontsize=16)
ax.set_axis_off()
plt.savefig("layout_map.png", dpi=300, bbox_inches='tight')
```

---

## 7. 中文标注注意事项

```python
import matplotlib
import matplotlib.pyplot as plt

# Method 1: Set globally (recommended)
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'STSong']
plt.rcParams['axes.unicode_minus'] = False

# Method 2: Set per-text element
from matplotlib.font_manager import FontProperties
zh_font = FontProperties(fname='C:/Windows/Fonts/simhei.ttf', size=12)
ax.text(x, y, '浠水县', fontproperties=zh_font)

# Method 3: Use font family
matplotlib.rcParams['font.family'] = ['Microsoft YaHei']

# Common Chinese font paths on Windows:
# SimHei: C:/Windows/Fonts/simhei.ttf
# Microsoft YaHei: C:/Windows/Fonts/msyh.ttc
# SimSun: C:/Windows/Fonts/simsun.ttc
```

---

## 8. 性能注意事项

| 场景 | 建议 |
|------|------|
| 大量面要素（>10000） | 简化几何后再绑制，或用 `alpha` 降低渲染开销 |
| folium 大量标记 | 使用 `MarkerCluster` 聚合 |
| 高分辨率底图 | 限制 zoom 级别，避免瓦片请求过多 |
| 多图层叠加 | 分图层绑制，设置不同的 `alpha` 值 |

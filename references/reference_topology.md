# 拓扑验证参考

> 涵盖拓扑规则、间隙检测、重叠检测、碎屑过滤等拓扑验证方法。
> 适用于农田图斑数据质量检查、行政区划边界验证等场景。

---

## 1. 拓扑规则列表

| 规则 | 说明 | 常见违反原因 |
|------|------|-------------|
| 无间隙（No Gaps） | 相邻面之间无缝隙 | 数字化精度不足、坐标截断 |
| 无重叠（No Overlaps） | 面要素不互相覆盖 | 重复录入、合并操作错误 |
| 无碎屑（No Slivers） | 不存在极小面积碎多边形 | 叠加操作产生微小面 |
| 无悬挂线（No Dangles） | 线要素端点必须连接 | 数字化不完整 |
| 面内无自相交 | 多边形边界不自交 | 数字化错误 |
| 点必须在面内 | 标注点/设施点位于指定区域内 | 坐标错误 |

---

## 2. 中国农田数据常见拓扑错误

| 数据类型 | 常见错误 | 影响 |
|---------|---------|------|
| 高标准农田 | 图斑重叠（同一地块重复登记） | 面积重复统计 |
| 永久基本农田 | 村界间隙（相邻村边界不密合） | 管理归属争议 |
| 耕地变更 | 碎屑多边形（变更后残留小面） | 面积计算偏差 |
| 土地确权 | 自相交多边形 | 空间查询失败 |

---

## 3. 几何有效性检查

```python
import geopandas as gpd
from shapely.validation import explain_validity

gdf = gpd.read_file("farmland.shp", encoding='utf-8')

# Check geometry validity
invalid_mask = ~gdf.geometry.is_valid
invalid_count = invalid_mask.sum()
print(f"无效几何数量: {invalid_count} / {len(gdf)}")

# Explain validity issues for invalid geometries
for idx in gdf[invalid_mask].index[:5]:
    geom = gdf.geometry.iloc[idx]
    print(f"  要素 {idx}: {explain_validity(geom)}")

# Fix invalid geometries
gdf['geometry'] = gdf.geometry.make_valid()
print(f"修复后无效几何: {(~gdf.geometry.is_valid).sum()}")
```

---

## 4. 重叠检测（自相交检查）

```python
import geopandas as gpd
from shapely.ops import unary_union

gdf = gpd.read_file("farmland.shp", encoding='utf-8')

# Method 1: Self-intersection via spatial index
overlaps = []
sindex = gdf.sindex

for idx, row in gdf.iterrows():
    possible = list(sindex.intersection(row.geometry.bounds))
    for p_idx in possible:
        if p_idx <= idx:
            continue
        other = gdf.geometry.iloc[p_idx]
        if row.geometry.intersects(other):
            intersection = row.geometry.intersection(other)
            if intersection.area > 0:  # exclude touching (area=0)
                overlaps.append({
                    'feature_1': idx,
                    'feature_2': p_idx,
                    'overlap_area_m2': intersection.area
                })

overlap_gdf = gpd.GeoDataFrame(overlaps)
print(f"检测到 {len(overlaps)} 处重叠")

# Method 2: Unary union comparison (faster for large datasets)
total_area = gdf.geometry.area.sum()
merged_area = unary_union(gdf.geometry).area
overlap_area = total_area - merged_area
print(f"总面积: {total_area/666.667:.1f} 亩")
print(f"合并面积: {merged_area/666.667:.1f} 亩")
print(f"重叠面积: {overlap_area/666.667:.1f} 亩")
```

---

## 5. 间隙检测

```python
import geopandas as gpd
from shapely.ops import unary_union
from shapely.geometry import MultiPolygon

gdf = gpd.read_file("village_boundaries.shp", encoding='utf-8')

# Step 1: Merge all village boundaries
merged = unary_union(gdf.geometry)

# Step 2: Get the convex hull (approximate outer boundary)
outer_boundary = merged.convex_hull

# Step 3: Find gaps (areas inside hull but outside merged)
gaps = outer_boundary.difference(merged)

# Step 4: Filter significant gaps (>100 m²)
if gaps.geom_type == 'MultiPolygon':
    gap_polygons = list(gaps.geoms)
elif gaps.geom_type == 'Polygon':
    gap_polygons = [gaps]
else:
    gap_polygons = []

significant_gaps = [
    {'gap_id': i, 'geometry': gap, 'area_m2': gap.area}
    for i, gap in enumerate(gap_polygons)
    if gap.area > 100  # threshold in m²
]

gap_gdf = gpd.GeoDataFrame(significant_gaps, crs=gdf.crs)
print(f"检测到 {len(significant_gaps)} 处显著间隙（>100 m²）")
total_gap_area = sum(g['area_m2'] for g in significant_gaps)
print(f"总间隙面积: {total_gap_area/666.667:.1f} 亩")
```

---

## 6. 碎屑多边形过滤

```python
import geopandas as gpd

gdf = gpd.read_file("overlay_result.shp", encoding='utf-8')

# Calculate area for each polygon
gdf['area_m2'] = gdf.geometry.area
gdf['area_mu'] = gdf['area_m2'] / 666.667

# Define sliver threshold (e.g., < 10 m² or < 0.015 亩)
sliver_threshold = 10  # m²

slivers = gdf[gdf['area_m2'] < sliver_threshold]
print(f"碎屑多边形: {len(slivers)} 个")
print(f"碎屑总面积: {slivers['area_m2'].sum():.1f} m²")

# Remove slivers and dissolve into neighbors
clean_gdf = gdf[gdf['area_m2'] >= sliver_threshold].copy()

# Alternative: merge slivers with largest adjacent polygon
def merge_slivers(gdf, threshold=10):
    """Merge small polygons with their largest neighbor."""
    slivers = gdf[gdf.geometry.area < threshold].copy()
    non_slivers = gdf[gdf.geometry.area >= threshold].copy()
    
    for _, sliver in slivers.iterrows():
        neighbors = non_slivers[non_slivers.geometry.intersects(sliver.geometry)]
        if not neighbors.empty:
            largest = neighbors.loc[neighbors.geometry.area.idxmax()]
            merged_geom = largest.geometry.union(sliver.geometry)
            non_slivers.loc[largest.name, 'geometry'] = merged_geom
    
    return non_slivers

clean_gdf = merge_slivers(gdf, threshold=sliver_threshold)
```

---

## 7. 拓扑验证报告生成

```python
import geopandas as gpd
from datetime import datetime
from pathlib import Path

def topology_report(gdf, output_path, dataset_name="数据集"):
    """Generate comprehensive topology validation report."""
    report = []
    report.append(f"=== 拓扑验证报告 ===")
    report.append(f"数据集: {dataset_name}")
    report.append(f"验证时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"要素总数: {len(gdf)}")
    report.append("")
    
    # 1. Validity check
    invalid = (~gdf.geometry.is_valid).sum()
    report.append(f"[几何有效性] 无效几何: {invalid}")
    
    # 2. Empty/null geometry
    empty = gdf.geometry.is_empty.sum()
    null_geom = gdf.geometry.isna().sum()
    report.append(f"[空几何] 空几何: {empty}, 空值: {null_geom}")
    
    # 3. Self-intersection (overlap area)
    from shapely.ops import unary_union
    total_area = gdf.geometry.area.sum()
    merged_area = unary_union(gdf.geometry).area
    overlap = total_area - merged_area
    report.append(f"[重叠] 重叠面积: {overlap/666.667:.2f} 亩")
    
    # 4. Sliver polygons (< 10 m²)
    areas = gdf.geometry.area
    slivers = (areas < 10).sum()
    report.append(f"[碎屑] 面积 < 10m²: {slivers} 个")
    
    # 5. Geometry types
    geom_types = gdf.geometry.geom_type.value_counts().to_dict()
    report.append(f"[几何类型] {geom_types}")
    
    # Write report
    report_text = "\n".join(report)
    Path(output_path).write_text(report_text, encoding='utf-8')
    print(report_text)
    return report_text

# Usage
gdf = gpd.read_file("farmland.shp", encoding='utf-8')
topology_report(gdf, "topology_report.log", "浠水高标准农田")
```

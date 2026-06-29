# 图斑融合工作流 — 永农与高标数据叠加

> 从丹江口/武穴项目提炼的图斑融合与分类标识工作流。
> 核心目标：将永久基本农田（YN）与高标准农田（GB）两个图层叠加融合，
> 生成带 YN_GBT 分类标识的统一图层。

---

## 1. 输入要求

| 输入数据 | 说明 |
|----------|------|
| 永农图层 (YN) | 永久基本农田图斑，含 YNBSM、YNDLBM、YJJBNTMJ 等字段 |
| 高标图层 (GB) | 高标准农田图斑，含 GBXMBH、GBXMMC、GBZLDJ 等字段 |
| 行政边界 | 镇/村边界 Shapefile，用于空间匹配和裁剪 |

---

## 2. 三级 Fallback 叠加策略

叠加操作是图斑融合的核心，采用三级容错机制确保覆盖率：

### Level 1：精确叠加（overlay intersection）

```python
import geopandas as gpd

# Standard overlay with exact geometry intersection
result = gpd.overlay(yn_gdf, gb_gdf, how='intersection')
# Produces features where YN and GB overlap, with merged attributes
```

**适用场景**：几何质量良好、坐标系一致的数据。

### Level 2：缓冲叠加（buffered overlay）

```python
# When exact overlay misses edge features due to topology gaps
yn_gdf_buffered = yn_gdf.copy()
yn_gdf_buffered['geometry'] = yn_gdf.geometry.buffer(0.001)  # Small buffer

result = gpd.overlay(yn_gdf_buffered, gb_gdf, how='intersection')
# Recovers features missed by exact overlay
```

**适用场景**：边界存在微小缝隙或坐标偏移的数据。

### Level 3：空间连接 fallback（sjoin nearest）

```python
# Last resort: spatial join by nearest neighbor
result = gpd.sjoin_nearest(yn_gdf, gb_gdf, how='left', max_distance=10)
# Matches features even with significant positional offset
```

**适用场景**：坐标偏移严重、不同来源数据叠加。

---

## 3. 属性重构

### 3.1 字段合并策略

叠加后的图层需要整合两个源图层的属性：

```python
# After overlay, merge attribute fields from both layers
merged_fields = {
    # YN fields -> keep all
    'YNBSM': 'left',      # 永农标识码
    'YNDLBM': 'left',     # 永农地类编码
    'YJJBNTMJ': 'left',   # 永农面积
    # GB fields -> keep all
    'GBXMBH': 'right',    # 高标项目编号
    'GBXMMC': 'right',    # 高标项目名称
    'GBZLDJ': 'right',    # 高标质量等级
}
```

### 3.2 字段名安全处理

Shapefile 字段名限制10字节，中文占3字节：

```python
def safe_field_name(name, max_bytes=10):
    # Safely truncate field name by UTF-8 byte count
    encoded = str(name).encode('utf-8', 'ignore')
    if len(encoded) <= max_bytes:
        return name
    return encoded[:max_bytes].decode('utf-8', 'ignore')
```

### 3.3 属性值清洗

```python
def clean_attribute_value(val):
    # Remove null bytes, replacement characters, and whitespace
    if pd.isna(val) or val is None:
        return ""
    s = str(val).replace('\x00', '').replace('\ufffd', '').strip()
    return s.encode('utf-8', 'ignore').decode('utf-8')
```

---

## 4. YN_GBT 分类标识

叠加完成后，为每个图斑打上分类标签：

| YN_GBT 值 | 含义 | 判断条件 |
|-----------|------|----------|
| `YN_GBT` | 永农与高标重叠 | 该图斑同时属于永农和高标 |
| `YN_only` | 仅永农 | 属于永农但不属于高标 |
| `GBT_only` | 仅高标 | 属于高标但不属于永农 |
| （空值） | 未分类 | 叠加前既非永农也非高标 |

```python
def assign_yn_gbt_label(row):
    has_yn = pd.notna(row.get('YNBSM')) and row.get('YNBSM') != ''
    has_gb = pd.notna(row.get('GBXMBH')) and row.get('GBXMBH') != ''
    
    if has_yn and has_gb:
        return 'YN_GBT'
    elif has_yn:
        return 'YN_only'
    elif has_gb:
        return 'GBT_only'
    else:
        return ''
```

---

## 5. 基于 STRtree 的空间匹配

大规模图斑（5万+）叠加时，使用 STRtree 空间索引提升性能：

```python
from shapely.strtree import STRtree

# Build spatial index on boundary layer
def build_spatial_index(gdf, name_field):
    valid_gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
    tree = STRtree(valid_gdf.geometry.values)
    return valid_gdf, tree

# Find best matching boundary for each patch
def find_best_match(geom, valid_gdf, tree, name_field):
    if geom is None or geom.is_empty:
        return None
    
    # STRtree fast candidate lookup
    candidate_indices = tree.query(geom, predicate='intersects')
    if len(candidate_indices) == 0:
        return None
    
    candidates = valid_gdf.iloc[candidate_indices]
    best_name = None
    best_area = 0
    
    for idx, row in candidates.iterrows():
        intersection = geom.intersection(row.geometry)
        if not intersection.is_empty and intersection.area > best_area:
            best_area = intersection.area
            best_name = row[name_field]
    
    return best_name
```

**性能对比**：
| 方法 | 5万图斑耗时 | 适用场景 |
|------|------------|----------|
| 逐对遍历 | 数小时 | 小数据集 |
| STRtree | 数分钟 | 大数据集（推荐） |

---

## 6. 拓扑保持

### 6.1 五步几何净化流程

```python
def geometry_cleanse(gdf, buffer_dist=0.0001, simplify_tol=0.001, min_area=0.000001):
    # Step 1: Filter null geometries
    gdf = gdf[gdf.geometry.notnull()].copy()
    
    # Step 2: Micro-buffer to fix zero-width geometries
    gdf['geometry'] = gdf.geometry.buffer(buffer_dist)
    
    # Step 3: make_valid to fix invalid geometries
    gdf['geometry'] = gdf.geometry.make_valid()
    
    # Step 4: Simplify to reduce vertex count
    gdf['geometry'] = gdf.geometry.simplify(simplify_tol)
    
    # Step 5: Filter small fragments
    gdf = gdf.explode(index_parts=False).reset_index(drop=True)
    gdf = gdf[gdf.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])]
    gdf = gdf[gdf.geometry.area > min_area]
    
    return gdf
```

### 6.2 面积一致性校验

```python
# After overlay, verify area consistency
original_area = yn_gdf.geometry.area.sum()
result_area = result.geometry.area.sum()
ratio = result_area / original_area

if ratio < 0.95 or ratio > 1.05:
    logger.warning(f"Area ratio anomaly: {ratio:.4f}")
```

---

## 7. 大数据分块处理

超过5万条记录时，采用 Fiona 逐批读取避免内存溢出：

```python
import fiona

def chunked_process(shp_path, callback, batch_size=10000):
    stats = {'total': 0, 'success': 0, 'failed': 0}
    
    with fiona.open(shp_path, encoding='utf-8') as src:
        stats['total'] = len(src)
        for i, feature in enumerate(src):
            try:
                callback(feature, i)
                stats['success'] += 1
            except Exception:
                stats['failed'] += 1
            
            if (i + 1) % batch_size == 0:
                pct = (i + 1) / stats['total'] * 100
                print(f"Progress: {i+1}/{stats['total']} ({pct:.1f}%)")
    
    return stats
```

---

## 8. 输出与验证

| 验证项 | 检查方法 | 通过标准 |
|--------|----------|----------|
| 图斑总数 | 比对融合前后数量 | 合理范围内 |
| YN_GBT 分布 | 统计各分类占比 | 无异常分布 |
| 面积总和 | 融合前后面积对比 | 偏差 < 5% |
| 几何有效性 | `geometry.is_valid` 全量检查 | 100% 有效 |
| 字段完整性 | 空值率统计 | 关键字段非全空 |

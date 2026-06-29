# 数据质量验证工作流 — 属性表检查与修复

> 从浠水数据质量统计报告、村名添加脚本、GIS工具函数库提炼。
> 目标：系统性评估永农/高标 Shapefile 的数据质量，识别并修复问题。

---

## 1. 数据质量检查维度

| 检查维度 | 说明 | 工具方法 |
|----------|------|----------|
| 空值分析 | 各字段空值数量和占比 | `pandas.isna()` 统计 |
| 零值分析 | 数值字段零值占比 | `(gdf[col] == 0).sum()` |
| 几何有效性 | 无效几何和空几何数量 | `geometry.is_valid`, `geometry.is_empty` |
| 面积合理性 | 面积范围、异常值 | `geometry.area` 统计 |
| 字段完整性 | 必填字段是否全部填充 | 关键字段非空率 |
| 村名一致性 | XZQC/YNCN 与标准列表匹配 | 标准列表比对 |

---

## 2. 空值/零值分析方法

### 2.1 逐字段统计

```python
import geopandas as gpd
import pandas as pd

def analyze_null_zero(gdf):
    results = []
    for col in gdf.columns:
        if col == 'geometry':
            continue
        
        total = len(gdf)
        null_count = int(gdf[col].isna().sum())
        null_pct = null_count / total * 100
        
        # Zero analysis for numeric fields
        zero_count = 0
        zero_pct = 0.0
        if pd.api.types.is_numeric_dtype(gdf[col]):
            zero_count = int((gdf[col] == 0).sum())
            zero_pct = zero_count / total * 100
        
        results.append({
            'field': col,
            'null_count': null_count,
            'null_pct': null_pct,
            'zero_count': zero_count,
            'zero_pct': zero_pct
        })
    
    # Sort by null percentage descending
    df = pd.DataFrame(results).sort_values('null_pct', ascending=False)
    return df
```

### 2.2 浠水数据质量报告摘要（94,183条记录）

| 字段分组 | 空值占比 | 评级 |
|----------|----------|------|
| 联系电话（YNLXDH） | 100% | 极差 |
| 村负责人（YNCFZR） | 100% | 极差 |
| 保护时间（YNBHKSSJ/YNBHJSSJ） | 100% | 极差 |
| 高标项目信息（GBXMBH/GBXMMC等） | 100% | 极差 |
| 种植属性（YNZZSXMC/GBZZSXMC） | 100% | 极差 |
| 耕地质量（YNGDPDJB/YNGGBZL） | 100% | 极差 |
| 权属信息（YNQSXZ/YNQSDWMC） | 100% | 极差 |
| 行政区（XZQC/XZQXZ） | **0%** | **优良** |
| 图斑编号（YJJBNTTBBH） | **0%** | **优良** |
| 面积字段（YJJBNTMJ） | **0%** | **优良** |
| 地类名称（YNDLMC） | **0%** | **优良** |

**结论**：19个关键字段100%为空，基础属性（图斑编号、面积、地类、行政区）完整。

---

## 3. 数据质量评级标准

| 等级 | 空值率 | 零值率（数值字段） | 几何有效率 | 说明 |
|------|--------|-------------------|-----------|------|
| **优良** | < 5% | < 1% | ≥ 99% | 数据可直接使用 |
| **合格** | 5%~20% | 1%~10% | ≥ 95% | 需关注缺失字段 |
| **较差** | 20%~50% | 10%~30% | ≥ 90% | 需补充数据 |
| **极差** | > 50% | > 30% | < 90% | 需重新采集或大幅补充 |

---

## 4. 几何验证检查清单

### 4.1 基础几何检查

```python
def geometry_validation(gdf, description=""):
    stats = {
        'total': len(gdf),
        'null_geom': int(gdf.geometry.isna().sum()),
        'empty_geom': int(gdf.geometry.is_empty.sum()),
        'invalid_geom': int((~gdf.geometry.is_valid).sum()),
    }
    
    # Geometry type distribution
    geom_types = gdf.geometry.geom_type.value_counts().to_dict()
    stats['geom_type_dist'] = geom_types
    
    # Area statistics
    areas = gdf.geometry.area
    stats['area_stats'] = {
        'min': float(areas.min()),
        'max': float(areas.max()),
        'mean': float(areas.mean()),
        'sum': float(areas.sum()),
        'zero_area': int((areas == 0).sum()),
    }
    
    return stats
```

### 4.2 检查清单

| 检查项 | 方法 | 通过标准 | 修复方法 |
|--------|------|----------|----------|
| 空几何 | `geometry.isna()` | 0 个 | 删除或重新采集 |
| 空几何（is_empty） | `geometry.is_empty` | 0 个 | 删除记录 |
| 无效几何 | `~geometry.is_valid` | 0 个 | `make_valid()` |
| 零面积 | `geometry.area == 0` | 0 个 | 删除或修复 |
| 混合几何类型 | `geom_type` 统计 | 仅含 Polygon | 分离/转换 |
| 微小碎片 | `geometry.area < threshold` | 合理范围 | 面积过滤 |
| 自相交 | `geometry.is_valid` | 无自相交 | `buffer(0)` 或 `make_valid()` |

---

## 5. 村名校验与修正

### 5.1 标准村名列表验证

```python
STANDARD_VILLAGES = {'明家洲村', '龙旗寺村', '洪岗村', ...}  # 86 villages

def validate_village_names(gdf, village_field='XZQC'):
    unique_names = gdf[village_field].dropna().unique()
    
    valid_names = []
    invalid_names = []
    
    for name in unique_names:
        normalized = normalize_village_name(name)
        if normalized in STANDARD_VILLAGES:
            valid_names.append(name)
        else:
            invalid_names.append(name)
    
    return {
        'valid': valid_names,
        'invalid': invalid_names,
        'coverage': len(valid_names) / len(unique_names) * 100
    }
```

### 5.2 村名规范化处理

```python
def normalize_village_name(name):
    if not name:
        return None
    # Remove all whitespace
    normalized = ''.join(name.split())
    # Keep only Chinese characters and digits
    normalized = ''.join(
        c for c in normalized 
        if '\u4e00' <= c <= '\u9fff' or c.isdigit()
    )
    return normalized
```

### 5.3 常见村名问题

| 问题类型 | 示例 | 修复方法 |
|----------|------|----------|
| 多余空格 | `"巴水驿 村"` → `"巴水驿村"` | 去除空白 |
| 繁简混用 | `"鑄山村"` → `"铸山村"` | 统一简体 |
| 特殊字符 | `"五一村_1"` → `"五一村"` | 去除非中文字符 |
| 编码乱码 | `"宸翠村"` → 需人工核实 | GBK/UTF-8 重新解码 |

---

## 6. 属性值编码修复

Shapefile 常见 GBK/UTF-8 编码问题：

```python
def decode_bytes_value(val):
    # Decode priority: GBK -> UTF-8 -> str() fallback
    if isinstance(val, bytes):
        try:
            return val.decode('gbk')
        except UnicodeDecodeError:
            try:
                return val.decode('utf-8')
            except UnicodeDecodeError:
                return str(val)
    return val

def multi_encoding_read(shp_path):
    # Try multiple encodings: utf-8 -> gb18030 -> gbk -> cp936
    encodings = ['utf-8', 'gb18030', 'gbk', 'cp936']
    for enc in encodings:
        try:
            sf = shapefile.Reader(shp_path, encoding=enc)
            sf.record(0)  # Test first record
            return sf
        except Exception:
            continue
    return None
```

---

## 7. 数据质量报告模板

```markdown
## 数据质量报告

### 基本信息
- 图层名称: {layer_name}
- 要素数量: {feature_count}
- 字段数量: {field_count}
- 坐标系: {crs}

### 空值统计
- 全空字段数: {fully_null_count}
- 高空值字段数（>50%）: {high_null_count}
- 关键字段空值率: {key_field_null_pct}%

### 几何质量
- 空几何: {null_geom_count}
- 无效几何: {invalid_geom_count}
- 几何类型分布: {geom_type_dist}

### 数据质量等级: {grade}

### 建议措施
1. {recommendation_1}
2. {recommendation_2}
```

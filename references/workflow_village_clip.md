# 村级裁剪工作流 — 详细步骤参考

> 从 `高标永农村级裁剪.py`、`村名添加.py`、`裁剪问题修复增强版.py` 提炼的完整工作流。
> 功能：使用镇级下辖各行政村边界，对永农/高标数据逐村裁剪输出独立 Shapefile。

---

## 1. 输入要求

| 输入数据 | 格式 | 说明 |
|----------|------|------|
| 待裁剪主图层 | Shapefile (.shp) | 包含65字段完整属性表的永农/高标数据 |
| 村级边界目录 | 目录/Shapefile | 每个村一个 .shp 文件，文件名为村名（如 `巴水驿村.shp`） |
| 输出目录 | 目录 | 存放裁剪结果，按 `前缀_镇名村级裁剪_村名.shp` 命名 |

**数据命名规范**：
- 村级边界：`{村名}.shp`（如 `巴水驿村.shp`）
- 裁剪输出：`{县名}_{镇名}村级裁剪_{村名}.shp`（如 `浠水_巴河镇村级裁剪_巴水驿村.shp`）

---

## 2. 处理流水线总览

```
主图层(.shp) ──┐
               ├──> 逐村裁剪 ──> 村名填充 ──> 验证 ──> 输出(.shp)
村级边界目录 ──┘
```

**核心原则**：
1. **不新增字段** — 保持原始65字段结构完全不变
2. **不融合图斑** — 每个图斑独立保留，不做 dissolve
3. **字段顺序不变** — 字段名称、顺序、数据类型完全一致

---

## 3. Step 1：读取与预处理

```python
import geopandas as gpd
from pathlib import Path

# Read main data layer
crop_data = gpd.read_file(crop_data_path)
original_columns = list(crop_data.columns)
original_dtypes = crop_data.dtypes.to_dict()
```

**关键检查项**：
- 数据非空（`not crop_data.empty`）
- 文件路径存在
- 村级边界目录包含 .shp 文件

---

## 4. Step 2：几何修复（fix_geometry）

处理无效几何、空几何和混合几何类型：

```python
def fix_geometry(gdf):
    # Step 1: Remove empty and null geometries
    gdf = gdf[~gdf.geometry.is_empty]
    gdf = gdf[gdf.geometry.notnull()]
    
    # Step 2: Fix invalid geometries
    gdf['geometry'] = gdf.geometry.make_valid()
    
    # Step 3: Ensure validity
    gdf = gdf[gdf.geometry.is_valid]
    return gdf
```

**混合几何处理**（POLYGON + LINESTRING）：
```python
def separate_geometry_types(gdf):
    polygon_types = ['Polygon', 'MultiPolygon']
    line_types = ['LineString', 'MultiLineString']
    polygon_data = gdf[gdf.geometry.geom_type.isin(polygon_types)].copy()
    line_data = gdf[gdf.geometry.geom_type.isin(line_types)].copy()
    return polygon_data, line_data

def convert_line_to_polygon(line_gdf, buffer_distance=0.1):
    # Buffer lines to create polygons
    line_gdf['geometry'] = line_gdf.geometry.buffer(buffer_distance)
    line_gdf['geometry'] = line_gdf.geometry.make_valid()
    return line_gdf
```

---

## 5. Step 3：坐标系统一

```python
# Ensure CRS consistency before clipping
if crop_data.crs != village_boundary.crs:
    village_boundary = village_boundary.to_crs(crop_data.crs)
```

> 参见 `crs_reference.md` 了解中国常用坐标系。

---

## 6. Step 4：空间裁剪

### 6.1 标准裁剪流程

```python
# Spatial join to find intersecting features
spatial_join = gpd.sjoin(crop_data, village_boundary, how='inner', predicate='intersects')
intersected_indices = spatial_join.index

# Extract original features (preserves field structure)
clipped_data = crop_data.loc[intersected_indices].copy()

# Clip geometry only (does NOT modify attributes)
def clip_geometry(row, boundary):
    try:
        return row.geometry.intersection(boundary.geometry.iloc[0])
    except:
        return row.geometry

clipped_data['geometry'] = clipped_data.apply(
    lambda row: clip_geometry(row, village_boundary_fixed), axis=1
)

# Remove empty geometries after clipping
clipped_data = clipped_data[~clipped_data.geometry.is_empty]
clipped_data = clipped_data[clipped_data.geometry.notnull()]
```

### 6.2 增强裁剪（三级缓冲 fallback）

用于修复标准裁剪失败的村（如太子山村、袁家桥村）：

```python
def enhanced_clip(row, boundary, buffer1, buffer2):
    try:
        # Level 1: Try original boundary
        result = row.geometry.intersection(boundary.geometry.iloc[0])
        
        # Level 2: If empty, try small buffer (0.0001)
        if result.is_empty:
            result = row.geometry.intersection(buffer1.geometry.iloc[0])
        
        # Level 3: If still empty, try larger buffer (0.001)
        if result.is_empty:
            result = row.geometry.intersection(buffer2.geometry.iloc[0])
        
        return result
    except:
        return row.geometry
```

**缓冲边界创建**：
```python
buffered_boundary_1 = village_boundary.copy()
buffered_boundary_1['geometry'] = village_boundary.geometry.buffer(0.0001)

buffered_boundary_2 = village_boundary.copy()
buffered_boundary_2['geometry'] = village_boundary.geometry.buffer(0.001)
```

---

## 7. Step 5：字段结构验证

```python
# Validate field count consistency
if len(original_columns) != len(clipped_data.columns):
    raise ValueError("Field count mismatch after clipping")

# Validate field order and names
if original_columns != list(clipped_data.columns):
    raise ValueError("Field order or names changed")

# Validate data types
for col in original_columns:
    if original_dtypes[col] != clipped_data[col].dtype:
        raise ValueError(f"Field {col} dtype changed")
```

---

## 8. Step 6：输出保存

```python
# Filter to Polygon/MultiPolygon only (avoid GDAL errors)
valid_geom_types = ['Polygon', 'MultiPolygon']
valid_data = clipped_data[clipped_data.geometry.geom_type.isin(valid_geom_types)].copy()

# Save result
output_path = output_dir / f"浠水_巴河镇村级裁剪_{village_name}.shp"
valid_data.to_file(output_path, encoding='utf-8')
```

---

## 9. Step 7：村名填充（XZQC字段）

从文件名解析村名，填充到 XZQC 字段：

```python
def extract_village_name(shp_file_path):
    # Parse: "浠水_巴河镇村级裁剪_巴水驿村.shp" -> "巴水驿村"
    file_name = Path(shp_file_path).stem
    parts = file_name.split('_')
    if len(parts) >= 3:
        return '_'.join(parts[2:])
    return None

# Fill XZQC field (no new fields added)
gdf['XZQC'] = village_name
gdf.to_file(shp_file_path, encoding='utf-8')
```

**村名规范化**：去除空白、统一简体中文、与标准列表比对验证。

---

## 10. Step 8：结果验证

| 验证项 | 方法 | 通过标准 |
|--------|------|----------|
| 字段数量 | `len(columns)` 比对 | 与原始一致 |
| 字段顺序 | 列表比对 | 完全一致 |
| 数据类型 | dtype 逐字段比对 | 完全一致 |
| 几何类型 | `geom_type` 过滤 | 仅含 Polygon/MultiPolygon |
| 图斑数量 | 记录相交数 vs 裁剪后数 | 不应异常增加 |
| 村名匹配 | 标准列表验证 | 在86个标准村名中 |

---

## 11. 错误处理策略

| 错误类型 | 处理方式 |
|----------|----------|
| 空几何 | `geometry.is_empty` 过滤 + `make_valid()` 修复 |
| 线状几何 | buffer 转换为面状几何 |
| 坐标系不匹配 | 自动转换到主图层坐标系 |
| 裁剪结果为空 | 跳过该村，记录日志 |
| 字段结构变化 | 返回 None，标记为失败 |
| 增强裁剪仍失败 | 记录 traceback，跳过该村 |

---

## 12. 日志与统计

处理完成后输出统计摘要：

```
总村级边界数: 86
成功裁剪并保存: 82
无相交要素（空结果）: 2
处理失败: 2
```

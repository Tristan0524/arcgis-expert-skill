# ArcGIS 专家技能系统 — Qoder 使用指南

> 本指南介绍如何在 Qoder 环境中使用 ArcGIS 专家技能系统进行地理空间数据处理与分析。

---

## 一、系统概述

### 1.1 系统简介

ArcGIS 专家技能系统是一套面向中国农田管理领域的地理空间数据处理解决方案，涵盖矢量处理、栅格分析、遥感分类、空间统计、地形分析、网络分析和制图可视化等全流程能力。系统基于开源 Python 地理空间技术栈（geopandas/shapely/rasterio），无需 ArcGIS 授权即可运行。

### 1.2 系统架构

系统由三个核心组件构成：

| 组件 | 文件 | 说明 |
|------|------|------|
| 技能描述文件 | `SKILL.md` | AI 技能定义，包含规则、工作流模板和领域知识，Qoder 自动加载 |
| Python 工具库 | `scripts/` 目录 | 20 个子模块，提供 100+ 可复用 GIS 函数 |
| MCP 服务器 | `mcp-server/` 目录 | 33 个 MCP 工具，AI 可直接调用执行空间分析操作 |

### 1.3 支持的 ArcGIS 操作类别总览

| 序号 | 操作类别 | 操作数量 | 主要功能 |
|:---:|----------|:---:|----------|
| 1 | 数据读写 | 4 | Shapefile 多编码读取、安全写入、分块读取、坐标系复制 |
| 2 | 几何操作 | 4 | 几何纯化、安全叠置、边界合并、几何修复 |
| 3 | 空间分析 | 4 | STRtree 索引、最佳匹配、边界裁剪、空间连接 |
| 4 | 字段工具 | 5 | DBF 字段截断、属性清洗、字段验证、安全重命名 |
| 5 | 遥感分类 | 5 | 基础/增强特征提取、随机森林、KMeans、精度评估 |
| 6 | 工作流 | 4 | 村级裁剪、图斑融合、村名填充、质量检查 |
| 7 | 缓冲区与邻域分析 | 7 | 单环/多环/可变/负缓冲区、邻近表、点距离 |
| 8 | 融合操作 | 3 | 按字段融合统计、消除小多边形、图层合并 |
| 9 | 栅格分析 | 9 | 地图代数、分区统计、重分类、欧氏距离、镶嵌、栅格/矢量互转、焦点统计、条件栅格 |
| 10 | 地形分析 | 7 | 坡度、坡向、山体阴影、等高线、流向、流量累积、流域划分 |
| 11 | 空间统计 | 5 | 热点分析、全局 Moran's I、局部 Moran、标准差椭圆、均值中心 |
| 12 | 插值分析 | 5 | IDW、普通/通用克里金、样条插值、变异函数 |
| 13 | 制图可视化 | 5 | 分级专题图、渐变符号、Web 地图、值分类、热力图 |
| 14 | 格式转换 | 9 | SHP/GeoJSON/GPKG/KML/CSV 互转、批量转换、GDB 读取 |
| 15 | 拓扑验证 | 5 | 拓扑验证、缝隙/重叠/碎部检测、拓扑报告生成 |
| 16 | 网络分析 | 4 | 网络构建、最短路径、最近设施、服务区分析 |
| 17 | 选择与拆分 | 3 | 按属性选择、按位置选择、按属性拆分 |

---

## 二、Qoder 环境配置

### 2.1 前置条件

- Python 3.8 或更高版本（推荐 3.10+）
- Qoder IDE（已安装并激活）
- ArcGIS 专家技能系统文件（`arcgis-expert-skill/` 目录）

### 2.2 安装依赖包

在终端中执行以下命令安装所有依赖：

```bash
# 进入技能系统目录
cd f:\研究生\未来工作\慧水泽田\arcgis-expert-skill

# 安装 MCP 服务器及所有依赖
pip install -r mcp-server/requirements.txt
```

`requirements.txt` 包含以下核心依赖：

| 包名 | 版本要求 | 用途 |
|------|----------|------|
| mcp | ≥1.0.0 | MCP 服务器框架 |
| geopandas | ≥0.12 | 矢量数据处理 |
| shapely | ≥2.0 | 几何运算引擎 |
| fiona | ≥1.9 | Shapefile I/O |
| rasterio | ≥1.3 | 栅格数据处理 |
| scikit-learn | ≥1.0 | 机器学习分类 |
| numpy | ≥1.21 | 数值计算 |
| scipy | ≥1.10 | 科学计算与插值 |
| libpysal + esda | ≥4.9 / ≥2.5 | 空间统计分析 |
| pykrige | ≥1.7 | 克里金插值 |
| matplotlib | ≥3.7 | 制图输出 |
| folium | ≥0.14 | Web 地图 |
| networkx | ≥3.0 | 网络分析 |

### 2.3 SKILL.md 加载方式

Qoder 会自动识别项目目录中的 `SKILL.md` 文件。确保文件位于以下位置之一：

1. **项目根目录**：`f:\研究生\未来工作\慧水泽田\arcgis-expert-skill\SKILL.md`
2. **Qoder skills 目录**：将 `SKILL.md` 复制到 Qoder 的技能目录中

加载后，Qoder 会自动应用其中的 GIS 规则、工作流模板和领域知识。

### 2.4 MCP 服务器配置步骤

**第一步**：打开 Qoder 设置，找到 MCP Servers（MCP 服务器）配置区域。

**第二步**：添加新的 MCP 服务器，配置内容如下：

```json
{
  "name": "arcgis-expert-mcp",
  "description": "ArcGIS/地理空间数据处理MCP服务器",
  "version": "1.0.0",
  "command": "python",
  "args": ["server.py"],
  "transport": "stdio"
}
```

工作目录设置为：`f:\研究生\未来工作\慧水泽田\arcgis-expert-skill\mcp-server`

**第三步**：保存配置后，Qoder 会自动启动 MCP 服务器。

**第四步**：验证连接 — 在 Qoder 对话中输入"读取一个 shapefile"，若 AI 响应并调用 `read_shapefile` 工具，则表示连接成功。

---

## 三、对话式使用方式（通过 SKILL.md）

加载 SKILL.md 后，您只需用自然语言描述 GIS 任务，AI 会自动识别操作类型并调用相应的工具完成处理。

### 示例1：缓冲区分析

```
用户："帮我在这个shapefile周围创建500米的缓冲区"
AI 自动执行：
  1. 识别操作类型 → 缓冲区分析
  2. 调用 MCP 工具 create_buffer(shp_path, distance=500, output_path)
  3. 内部调用 scripts.buffer_analysis.create_buffer()
  4. 验证输出结果并报告要素统计
```

### 示例2：村级裁剪

```
用户："把浠水县的高标永农数据按村界裁剪"
AI 自动执行：
  1. 识别操作类型 → 村级裁剪工作流
  2. 读取 SKILL.md 中的 village_clip_workflow 模板
  3. 调用 MCP 工具 batch_process(workflow_type="village_clip", config={...})
  4. 逐村裁剪 → 输出各村 Shapefile → 汇总统计
```

### 示例3：遥感分类

```
用户："对这块区域的遥感影像进行土地利用分类"
AI 自动执行：
  1. 选择分类方法（监督/非监督）
  2. 调用 extract_raster_features 提取光谱特征（NDVI/NDWI/NDBI）
  3. 调用 classify_land_use 执行 KMeans 或 Random Forest 分类
  4. 评估精度（轮廓系数或分类精度）→ 输出分类结果
```

### 示例4：空间热点分析

```
用户："分析耕地变化的空间热点"
AI 自动执行：
  1. 选择 Getis-Ord Gi* 热点分析方法
  2. 调用 hot_spot_analysis(shp_path, field="YJJBNTMJ", weight_type="queen")
  3. 构建 Queen 邻接空间权重矩阵
  4. 计算 Gi* 统计量 → 识别热点/冷点 → 输出热点图
```

### 示例5：格式转换

```
用户："把这个shapefile转成GeoJSON"
AI 自动执行：
  1. 识别输入/输出格式
  2. 调用 convert_format(input_path, output_path, target_format="geojson")
  3. 内部调用 scripts.format_converter.shp_to_geojson()
  4. 处理编码（自动检测 UTF-8/GB18030）→ 输出 GeoJSON
```

### 示例6：数据质量检查

```
用户："检查一下这个数据的质量"
AI 自动执行：
  1. 调用 batch_process(workflow_type="quality_check", config={...})
  2. 检查几何有效性、坐标系一致性、字段完整性
  3. 验证村名匹配率
  4. 输出综合质量检查报告
```

### 示例7：地形坡度分析

```
用户："根据DEM数据生成坡度图"
AI 自动执行：
  1. 调用 terrain_analysis(dem_path, output_path, analysis_type="slope")
  2. 内部调用 scripts.terrain_analysis.calculate_slope()
  3. 计算坡度（度数或百分比）→ 输出坡度栅格
```

### 示例8：空间插值

```
用户："根据采样点数据插值生成连续表面"
AI 自动执行：
  1. 选择插值方法（IDW/克里金/样条）
  2. 调用 interpolate_surface(points_shp, value_field, output_raster, method="idw")
  3. 生成连续表面栅格 → 输出结果
```

### 示例9：拓扑验证

```
用户："检查这些多边形有没有重叠或缝隙"
AI 自动执行：
  1. 调用 validate_topology(shp_path, rules=["must_be_valid", "no_overlaps", "no_gaps"])
  2. 检测无效几何、多边形重叠、缝隙和碎部多边形
  3. 输出拓扑验证报告，标明问题数量和位置
```

### 示例10：最短路径分析

```
用户："在路网中找到从A点到B点的最短路径"
AI 自动执行：
  1. 调用 network_shortest_path(lines_shp, origin=[x1,y1], destination=[x2,y2])
  2. 从线要素构建 networkx 图
  3. 执行 Dijkstra/A* 算法 → 输出路径节点和总代价
```

---

## 四、MCP 工具调用方式

系统提供 33 个 MCP 工具，按功能分类如下：

### 4.1 数据读写工具（4 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `read_shapefile` | 读取 Shapefile，自动处理多编码（UTF-8/GB18030/GBK） | `shp_path`：文件路径 | "读取 D:/data/farmland.shp 的基本信息" |
| `check_and_unify_crs` | 检查并统一多个 Shapefile 的坐标系 | `shp_paths`：文件列表；`target_epsg`：目标 EPSG | "检查这3个文件的坐标系并统一为 EPSG:4527" |
| `validate_field_schema` | 验证字段结构是否符合预期 | `shp_path`：文件路径；`expected_fields`：期望字段列表 | "检查字段结构是否包含 YN_GBT 和 XZQC" |
| `validate_geometry` | 验证并修复无效几何 | `shp_path`：输入路径；`output_path`：输出路径 | "修复这个 shapefile 中的无效几何" |

### 4.2 几何操作工具（4 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `clip_by_boundary` | 按边界裁剪，支持多缓冲区回退 | `data_shp_path`、`boundary_shp_path`、`output_path` | "用村界裁剪高标永农数据" |
| `spatial_join` | 空间连接，按空间关系合并属性 | `left_shp`、`right_shp`、`predicate`、`how` | "将耕地数据与村界进行空间连接" |
| `overlay_with_fallback` | 空间叠置（3级回退策略） | `shp1_path`、`shp2_path`、`how` | "对永农和高标图层做交集叠置" |
| `fill_administrative_names` | 用 STRtree 索引自动填充行政区划名称 | `data_shp`、`boundary_dir`、`name_field` | "根据村界文件填充村名字段" |

### 4.3 缓冲区与邻域分析工具（3 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `create_buffer` | 创建缓冲区（圆角/平角/方角） | `shp_path`、`distance`、`cap_style` | "为河流创建 100 米缓冲区" |
| `near_analysis` | 邻近分析，计算到最近要素的距离 | `source_shp`、`target_shp`、`max_distance` | "计算每个农田到最近道路的距禃" |
| `dissolve_features` | 按字段融合要素，支持聚合统计 | `shp_path`、`by_field`、`agg_fields` | "按村名融合农田图斑并统计面积总和" |

### 4.4 栅格分析工具（7 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `raster_calculator` | 栅格计算器（地图代数） | `raster_paths`、`expression` | "计算 NDVI = (r1 - r2) / (r1 + r2)" |
| `zonal_statistics` | 分区统计（均值/总和/标准差等） | `zonal_shp`、`raster_path`、`stats` | "统计每个村的平均 NDVI 值" |
| `reclassify_raster` | 栅格重分类 | `raster_path`、`class_table`、`output_path` | "将坡度栅格重分为 5 个等级" |
| `euclidean_distance` | 欧氏距离栅格 | `source_shp`、`template_raster`、`output_path` | "计算到河流的欧氏距离" |
| `mosaic_rasters` | 多栅格镶嵌合并 | `raster_paths`、`output_path`、`method` | "将4幅影像镶嵌为一幅" |
| `raster_vector_convert` | 栅格与矢量互转 | `input_path`、`output_path`、`direction` | "将分类栅格转为多边形" |
| `batch_convert` | 批量格式转换 | `input_dir`、`output_dir`、`target_format` | "将目录下所有 shapefile 转为 GeoJSON" |

### 4.5 地形分析工具（2 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `terrain_analysis` | 坡度/坡向/山体阴影/等高线 | `dem_path`、`analysis_type`、`params` | "根据 DEM 生成坡度图" |
| `watershed_analysis` | 流域分析，提取流域边界 | `dem_path`、`pour_point`、`output_path` | "根据 DEM 和注水点提取流域" |

### 4.6 空间统计工具（2 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `hot_spot_analysis` | 热点分析（Getis-Ord Gi*） | `shp_path`、`field`、`weight_type` | "分析耕地面积的空间热点" |
| `spatial_autocorrelation` | 全局空间自相关（Moran's I / Geary's C） | `shp_path`、`field`、`method` | "计算耕地面积的 Moran's I" |

### 4.7 插值分析工具（1 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `interpolate_surface` | 空间插值（IDW/克里金/样条） | `points_shp`、`value_field`、`method`、`params` | "用克里金方法插值生成土壤 pH 表面" |

### 4.8 制图工具（1 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `create_map` | 专题图/交互式 Web 地图 | `shp_path`、`field`、`map_type`、`cmap` | "创建耕地面积的分级专题图" |

### 4.9 格式转换工具（2 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `convert_format` | 单文件格式转换 | `input_path`、`output_path`、`target_format` | "将 shapefile 转为 GeoPackage" |
| `batch_convert` | 批量格式转换 | `input_dir`、`output_dir`、`target_format` | "批量将 shapefile 转为 KML" |

### 4.10 拓扑验证工具（1 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `validate_topology` | 拓扑规则检查 | `shp_path`、`rules` | "检查多边形是否有重叠和缝隙" |

### 4.11 选择与分割工具（2 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `select_features` | 按属性/位置选择要素 | `shp_path`、`method`、`expression`/`select_shp` | "选择面积大于100亩的耕地" |
| `split_features` | 按属性字段拆分要素 | `shp_path`、`split_field`、`output_dir` | "按村名将数据拆分为独立文件" |

### 4.12 网络分析工具（3 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `network_shortest_path` | 网络最短路径 | `lines_shp`、`origin`、`destination` | "在路网中查找最短路径" |
| `closest_facility` | 最近设施分析 | `lines_shp`、`incidents_shp`、`facilities_shp` | "查找每个事故点最近的医院" |
| `batch_process` | 批量工作流执行 | `workflow_type`、`config` | "执行村级裁剪工作流" |

### 4.13 批处理工具（1 个）

| 工具名称 | 功能描述 | 主要参数 | 调用示例 |
|----------|----------|----------|----------|
| `batch_process` | 执行预定义 GIS 工作流 | `workflow_type`：village_clip / patch_fusion / village_name / quality_check；`config`：配置字典 | "执行数据质量检查工作流" |

---

## 五、Python 工具库直接调用

对于需要在 Python 脚本中直接使用的场景，可以导入 `scripts` 包中的函数。

### 5.1 读取 Shapefile（自动处理中文编码）

```python
import sys
sys.path.insert(0, r"f:\研究生\未来工作\慧水泽田\arcgis-expert-skill")
from scripts import read_shapefile_multi_encoding

# 自动尝试 UTF-8、GB18030、GBK、CP936 编码
gdf = read_shapefile_multi_encoding(r"D:\data\浠水数据处理结果.shp")
print(f"要素数量: {len(gdf)}")
print(f"坐标系: {gdf.crs}")
print(f"字段列表: {[c for c in gdf.columns if c != 'geometry']}")
```

### 5.2 按边界裁剪

```python
from scripts import read_shapefile_multi_encoding, clip_by_boundary, write_shapefile_safe

data_gdf = read_shapefile_multi_encoding(r"D:\data\高标永农.shp")
boundary_gdf = read_shapefile_multi_encoding(r"D:\data\村界.shp")

# 裁剪，自动处理空结果回退
clipped = clip_by_boundary(data_gdf, boundary_gdf)
write_shapefile_safe(clipped, r"D:\output\裁剪结果.shp", encoding='utf-8')
```

### 5.3 几何验证与修复

```python
from scripts import read_shapefile_multi_encoding, repair_geometries, write_shapefile_safe

gdf = read_shapefile_multi_encoding(r"D:\data\待验证数据.shp")
print(f"修复前: {len(gdf)} 个要素, 无效几何: {(~gdf.geometry.is_valid).sum()}")

repaired = repair_geometries(gdf)
print(f"修复后: {len(repaired)} 个要素")
write_shapefile_safe(repaired, r"D:\output\修复结果.shp", encoding='utf-8')
```

### 5.4 缓冲区分析

```python
from scripts import read_shapefile_multi_encoding, create_buffer, write_shapefile_safe

gdf = read_shapefile_multi_encoding(r"D:\data\河流.shp")

# 创建 500 米缓冲区
buffer_gdf = create_buffer(gdf, distance=500.0, cap_style='round')
write_shapefile_safe(buffer_gdf, r"D:\output\河流缓冲区.shp", encoding='utf-8')

# 多环缓冲区
from scripts import create_multi_ring_buffer
multi_ring = create_multi_ring_buffer(gdf, distances=[100, 300, 500, 1000])
write_shapefile_safe(multi_ring, r"D:\output\多环缓冲区.shp", encoding='utf-8')
```

### 5.5 空间统计热点分析

```python
from scripts import read_shapefile_multi_encoding, hot_spot_analysis, write_shapefile_safe

gdf = read_shapefile_multi_encoding(r"D:\data\耕地数据.shp")

# Getis-Ord Gi* 热点分析
result = hot_spot_analysis(gdf, field='YJJBNTMJ', weight_type='queen')
write_shapefile_safe(result, r"D:\output\热点分析结果.shp", encoding='utf-8')
print(f"热点区域: {(result['Gi_zscore'] > 1.96).sum()} 个")
print(f"冷点区域: {(result['Gi_zscore'] < -1.96).sum()} 个")
```

### 5.6 完整工作流调用

```python
from scripts import village_clip_workflow, quality_check_workflow

# 村级裁剪工作流
result = village_clip_workflow(
    data_shp=r"D:\data\高标永农.shp",
    boundary_dir=r"D:\data\村界",
    output_dir=r"D:\output\村级裁剪结果"
)
print(f"裁剪完成: {result}")

# 数据质量检查工作流
quality = quality_check_workflow(
    data_shp=r"D:\data\待检查数据.shp",
    expected_epsg=4527
)
print(f"质量检查结果: {quality}")
```

---

## 六、常用工作流快速参考

### 6.1 村级裁剪工作流（village_clip_workflow）

**输入**：全县高标永农 Shapefile + 各村边界 Shapefile 目录

**步骤**：
1. 读取全县数据 → 验证坐标系
2. 遍历各村边界文件
3. 对每个村执行空间裁剪（含缓冲区回退）
4. 修复裁剪后几何 → 写入输出文件

**输出**：各村独立的 Shapefile 文件

### 6.2 图斑融合工作流（patch_fusion_workflow）

**输入**：高标准农田 Shapefile + 永久基本农田 Shapefile

**步骤**：
1. 读取两个图层 → 统一坐标系
2. 执行空间叠置（intersection）
3. 标识重合区域（YN_GBT 字段：永农/高标/重合）
4. 合并非重合区域 → 去重处理

**输出**：融合标识后的 Shapefile（含 YN_GBT 字段）

### 6.3 村名填充工作流（village_name_workflow）

**输入**：待填充图斑 Shapefile + 村界目录

**步骤**：
1. 加载所有村界 → 构建 STRtree 空间索引
2. 对每个图斑查找最佳匹配村界
3. 填充 XZQC 字段

**输出**：村名字段已填充的 Shapefile

### 6.4 数据质量验证工作流（quality_check_workflow）

**输入**：待检查 Shapefile

**步骤**：
1. 检查几何有效性 → 统计空几何和无效几何
2. 验证坐标系一致性
3. 检查字段完整性
4. 验证村名匹配率

**输出**：综合质量检查报告（JSON 格式）

### 6.5 遥感分类工作流

**输入**：遥感影像（.tif）+ 图斑 Shapefile

**步骤**：
1. 提取光谱特征（NDVI/NDWI/NDBI 等 7 维指数）
2. 或提取增强特征（23 维 RGB 统计特征）
3. 执行 KMeans 非监督分类 或 Random Forest 监督分类
4. 评估精度（轮廓系数 / 分类准确率）

**输出**：含分类标签的 Shapefile + 精度评估报告

### 6.6 缓冲区分析工作流

**输入**：点/线/面 Shapefile + 缓冲距离

**步骤**：
1. 读取输入数据 → 验证投影坐标系
2. 创建缓冲区（单环/多环/可变距离/负缓冲区）
3. 修复可能的几何问题

**输出**：缓冲区 Shapefile

### 6.7 栅格分析工作流

**输入**：栅格文件 + 矢量分区

**步骤**：
1. 栅格计算（地图代数表达式）
2. 分区统计（按多边形计算均值/总和/标准差）
3. 重分类 → 镶嵌 → 栅格矢量互转

**输出**：分析结果栅格/矢量文件

### 6.8 地形分析工作流

**输入**：DEM 栅格文件

**步骤**：
1. 计算坡度（度数/百分比）
2. 计算坡向 → 生成山体阴影
3. 提取等高线 → 流向/流量累积
4. 流域划分

**输出**：坡度/坡向/等高线/流域栅格或矢量文件

### 6.9 空间统计工作流

**输入**：含数值字段的 Shapefile

**步骤**：
1. 构建空间权重矩阵（Queen/Rook 邻接）
2. 全局 Moran's I 检验空间自相关
3. 局部 Getis-Ord Gi* 识别热点/冷点
4. 标准差椭圆分析空间分布方向

**输出**：含统计字段的 Shapefile + 分析报告

### 6.10 插值分析工作流

**输入**：采样点 Shapefile + 数值字段

**步骤**：
1. 选择插值方法（IDW / 普通克里金 / 样条）
2. 计算变异函数（克里金方法）
3. 生成连续表面栅格

**输出**：插值结果栅格文件

### 6.11 制图输出工作流

**输入**：含制图字段的 Shapefile

**步骤**：
1. 选择分级方法（等间距/自然断裂/分位数/标准差均值）
2. 选择配色方案
3. 生成静态专题图（.png/.jpg）或交互式 Web 地图（.html）

**输出**：专题地图文件

---

## 七、常见问题与故障排除

### 7.1 编码问题（中文乱码）

**症状**：读取 Shapefile 后中文字段显示为乱码。

**原因**：Shapefile 使用 GB18030/GBK 编码，但读取时按 UTF-8 解析。

**解决方法**：
- 使用 `read_shapefile_multi_encoding()` 函数，自动按 UTF-8 → GB18030 → GBK → CP936 顺序尝试
- 写入时使用 `write_shapefile_safe(gdf, path, encoding='utf-8')`，统一输出为 UTF-8
- 确保 `.cpg` 文件内容为 `UTF-8`

### 7.2 坐标系不匹配问题

**症状**：裁剪/叠置结果为空，或要素位置偏移。

**原因**：两个 Shapefile 使用不同的坐标系（如 EPSG:4527 vs EPSG:4490）。

**解决方法**：
- 操作前使用 `check_and_unify_crs` 工具检查并统一坐标系
- 目标坐标系推荐 EPSG:4527（CGCS2000 / 3-degree Gauss-Kruger zone 39）
- 手动转换：`gdf = gdf.to_crs(epsg=4527)`

### 7.3 几何无效问题

**症状**：空间操作报错 "TopologyException" 或 "Self-intersection"。

**原因**：Shapefile 中包含自相交、空几何或混合几何类型。

**解决方法**：
- 使用 `validate_geometry` MCP 工具自动修复
- 或调用 `repair_geometries()` 函数：移除空几何 → `make_valid()` 修复 → 过滤非多边形
- 对于叠置失败，使用 `overlay_with_fallback`（3 级回退策略）

### 7.4 大文件内存问题

**症状**：处理大规模 Shapefile（>100,000 要素）时内存不足或速度极慢。

**解决方法**：
- 使用 `read_shapefile_chunked()` 分块读取
- 构建 STRtree 空间索引加速空间查询：`build_spatial_index(gdf, field)`
- 减少不必要的字段（64+ 字段的大文件可先裁剪字段）
- 分批处理后合并结果

### 7.5 依赖安装问题

**症状**：`pip install` 报错或某些库无法导入。

**解决方法**：
```bash
# 升级 pip
python -m pip install --upgrade pip

# 单独安装问题库
pip install geopandas shapely fiona rasterio --no-cache-dir

# Windows 用户若遇到 GDAL 编译错误，使用预编译 wheel：
pip install --index-url https://www.lfd.uci.edu/~gohlke/pythonlibs/ GDAL
# 或使用 conda：
conda install -c conda-forge geopandas rasterio
```

### 7.6 MCP 服务器连接问题

**症状**：Qoder 无法连接 MCP 服务器，工具列表为空。

**解决方法**：
1. 检查 Python 是否在系统 PATH 中：`python --version`
2. 确认 `mcp` 包已安装：`pip show mcp`
3. 检查 server.json 配置中的 `command` 和 `args` 路径是否正确
4. 在终端手动测试：`cd mcp-server && python server.py`
5. 查看 Qoder 日志中的 MCP 服务器启动错误

---

## 八、文件结构说明

```
arcgis-expert-skill/
├── SKILL.md                    # AI 技能定义文件（核心，1800+ 行）
│                               # 包含：身份定义、技术栈、业务规则、
│                               # 工作流模板、坐标系知识、验证清单、
│                               # 缓冲区/栅格/地形/统计/插值/制图/
│                               # 格式拓扑/网络分析等 16 大类知识
├── INSTALL.md                  # 安装指南
├── skillkit.json               # 技能元数据配置
│
├── scripts/                    # Python 工具库（20 个子模块）
│   ├── __init__.py             # 包入口，导出 100+ 函数
│   ├── gis_io.py               # Shapefile 多编码读写
│   ├── geometry_ops.py         # 几何纯化、叠置、修复
│   ├── spatial_analysis.py     # STRtree 索引、裁剪、空间连接
│   ├── field_utils.py          # DBF 字段名截断、属性清洗
│   ├── classification.py       # 遥感特征提取与分类
│   ├── workflow.py             # 高层工作流编排（4 种工作流）
│   ├── validators.py           # 数据质量验证检查
│   ├── logging_utils.py        # 日志、计时、工具函数
│   ├── buffer_analysis.py      # 缓冲区分析（单环/多环/可变/负）
│   ├── proximity.py            # 邻近分析、点距离
│   ├── dissolve_ops.py         # 融合、消除小多边形、合并
│   ├── raster_analysis.py      # 地图代数、分区统计、重分类
│   ├── terrain_analysis.py     # DEM 坡度/坡向/水文分析
│   ├── spatial_statistics.py   # 热点分析、Moran's I
│   ├── interpolation.py        # IDW/克里金/样条插值
│   ├── cartography.py          # 专题制图、Web 地图
│   ├── format_converter.py     # SHP/GeoJSON/GPKG/KML/CSV 转换
│   ├── topology.py             # 拓扑验证、缝隙/重叠检测
│   ├── network_analysis.py     # 网络图、最短路径、服务区
│   └── selection.py            # 按属性/位置选择、拆分
│
├── mcp-server/                 # MCP 服务器
│   ├── server.py               # MCP 服务器主程序（33 个工具定义）
│   ├── server.json             # MCP 服务器配置
│   ├── requirements.txt        # Python 依赖列表
│   ├── README.md               # MCP 服务器说明文档
│   └── tools/                  # 工具描述 JSON 文件（33 个）
│       ├── read_shapefile.json
│       ├── clip_by_boundary.json
│       ├── check_and_unify_crs.json
│       ├── validate_geometry.json
│       ├── spatial_join.json
│       ├── fill_administrative_names.json
│       ├── overlay_with_fallback.json
│       ├── validate_field_schema.json
│       ├── extract_raster_features.json
│       ├── classify_land_use.json
│       ├── batch_process.json
│       ├── create_buffer.json
│       ├── near_analysis.json
│       ├── dissolve_features.json
│       ├── raster_calculator.json
│       ├── zonal_statistics.json
│       ├── reclassify_raster.json
│       ├── euclidean_distance.json
│       ├── terrain_analysis.json
│       ├── hot_spot_analysis.json
│       ├── spatial_autocorrelation.json
│       ├── interpolate_surface.json
│       ├── create_map.json
│       ├── convert_format.json
│       ├── validate_topology.json
│       ├── select_features.json
│       ├── watershed_analysis.json
│       ├── network_shortest_path.json
│       ├── closest_facility.json
│       ├── mosaic_rasters.json
│       ├── raster_vector_convert.json
│       ├── batch_convert.json
│       └── split_features.json
│
├── references/                 # 参考文档（16 个）
│   ├── crs_reference.md        # 坐标系参考（EPSG:4527 等）
│   ├── domain_glossary.md      # 领域术语表
│   ├── field_schema.md         # 字段结构定义（65 字段）
│   ├── reference_buffer_proximity.md
│   ├── reference_cartography.md
│   ├── reference_data_formats.md
│   ├── reference_interpolation.md
│   ├── reference_network_analysis.md
│   ├── reference_raster_analysis.md
│   ├── reference_spatial_statistics.md
│   ├── reference_terrain_hydrology.md
│   ├── reference_topology.md
│   ├── workflow_classification.md
│   ├── workflow_data_quality.md
│   ├── workflow_patch_fusion.md
│   └── workflow_village_clip.md
│
└── distributions/              # 各 IDE 分发包
    ├── README.md
    ├── claude/                 # Claude 分发包
    ├── copilot/                # GitHub Copilot 分发包
    └── cursor/                 # Cursor 分发包
```

---

> **提示**：本系统针对中国农田管理业务场景深度优化，坐标系默认 EPSG:4527（CGCS2000 投影），编码自动兼容 GB18030/GBK，字段结构遵循永久基本农田和高标准农田国家标准。

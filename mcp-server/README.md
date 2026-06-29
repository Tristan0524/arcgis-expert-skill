# ArcGIS Expert MCP Server

ArcGIS/地理空间数据处理 MCP 服务器，基于 Model Context Protocol 暴露 GIS 工具函数，供 AI Agent 直接调用。

## 功能概览

本 MCP 服务器提供 11 个地理空间数据处理工具，覆盖从数据读取到批量工作流的完整流程：

### P0 核心工具
| 工具名 | 功能说明 |
|--------|----------|
| `read_shapefile` | 读取 Shapefile，自动处理编码（UTF-8/GB18030/GBK/CP936） |
| `clip_by_boundary` | 按边界裁剪数据，支持多缓冲区回退策略 |
| `check_and_unify_crs` | 检查/统一坐标参考系统（CRS） |
| `validate_geometry` | 验证并修复无效几何要素 |

### P1 重要工具
| 工具名 | 功能说明 |
|--------|----------|
| `spatial_join` | 空间连接（支持 intersects/within/contains） |
| `fill_administrative_names` | 使用 STRtree 空间索引自动填充行政村名 |
| `overlay_with_fallback` | 空间叠置分析（3 级回退策略） |
| `validate_field_schema` | 字段结构验证（缺失/多余/类型不匹配） |

### P2 高级工具
| 工具名 | 功能说明 |
|--------|----------|
| `extract_raster_features` | 遥感影像光谱特征提取（NDVI/NDWI/NDBI 等） |
| `classify_land_use` | 土地利用分类（KMeans/Random Forest） |
| `batch_process` | 批量工作流执行（村级裁剪/图斑融合/村名填充/质量检查） |

## 环境要求

- Python 3.8+
- 依赖库：见 `requirements.txt`

## 安装步骤

```bash
# 进入 MCP 服务器目录
cd f:\研究生\未来工作\慧水泽田\arcgis-expert-skill\mcp-server

# 安装依赖
pip install -r requirements.txt
```

## 配置说明

### Qoder 配置

在 Qoder 的 MCP 配置文件中添加：

```json
{
  "arcgis-expert-mcp": {
    "command": "python",
    "args": ["f:/研究生/未来工作/慧水泽田/arcgis-expert-skill/mcp-server/server.py"],
    "transport": "stdio"
  }
}
```

### Cursor 配置

在 Cursor 的 MCP 设置（Settings → MCP Servers）中添加：

```json
{
  "name": "arcgis-expert-mcp",
  "command": "python",
  "args": ["f:/研究生/未来工作/慧水泽田/arcgis-expert-skill/mcp-server/server.py"]
}
```

### 通用 MCP 客户端

支持任何实现 Model Context Protocol 的客户端，配置 `command` 和 `args` 指向 `server.py` 即可。

## 目录结构

```
mcp-server/
├── server.py           # 主服务器入口
├── server.json         # 服务器元数据
├── requirements.txt    # Python 依赖
├── README.md           # 本文件
└── tools/              # 工具 JSON Schema 定义
    ├── read_shapefile.json
    ├── clip_by_boundary.json
    ├── check_and_unify_crs.json
    ├── validate_geometry.json
    ├── spatial_join.json
    ├── fill_administrative_names.json
    ├── overlay_with_fallback.json
    ├── validate_field_schema.json
    ├── extract_raster_features.json
    ├── classify_land_use.json
    └── batch_process.json
```

## 技术说明

- **传输协议**: stdio（标准输入/输出）
- **编码处理**: 自动回退 UTF-8 → GB18030 → GBK → CP936
- **几何修复**: 5 步净化流水线 + 3 级叠置回退
- **空间索引**: STRtree（适用于大规模数据集）
- **坐标系**: 推荐 EPSG:4527（CGCS2000 投影坐标系）

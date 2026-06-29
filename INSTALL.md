# 安装指南

ArcGIS 地理空间数据处理专家技能 — 跨平台安装与配置说明。

## 目录

- [前置条件](#前置条件)
- [Qoder 安装](#qoder-安装)
- [Cursor 安装](#cursor-安装)
- [Claude Code 安装](#claude-code-安装)
- [GitHub Copilot 安装](#github-copilot-安装)
- [MCP 服务器安装](#mcp-服务器安装)
- [依赖安装](#依赖安装)
- [验证安装](#验证安装)
- [常见问题](#常见问题)

---

## 前置条件

| 条件 | 说明 |
|------|------|
| Python | 3.8 或更高版本 |
| 操作系统 | Windows / macOS / Linux |
| 磁盘空间 | ≥500 MB（含依赖库） |
| 核心依赖 | geopandas, shapely, fiona, rasterio, scikit-learn, numpy |

> **注意**：本技能不依赖 arcpy，无需安装 ArcGIS Desktop 或 ArcGIS Pro。

---

## Qoder 安装

Qoder 直接使用 `SKILL.md` 作为技能定义文件，无需额外分发。

### 步骤

1. 确保 `arcgis-expert-skill/SKILL.md` 文件存在于项目工作区中
2. Qoder 会自动识别并加载 `SKILL.md` 中的技能定义
3. 如需手动配置 MCP 服务器，参见 [MCP 服务器安装](#mcp-服务器安装)

### 文件说明

```
arcgis-expert-skill/
├── SKILL.md          ← Qoder 直接使用此文件
├── skillkit.json     ← 技能清单
├── mcp-server/       ← MCP 服务器
├── references/       ← 参考文档
└── scripts/          ← 脚本工具
```

---

## Cursor 安装

Cursor 使用 `.cursorrules` 文件定义项目级规则。

### 步骤

1. 将 `distributions/cursor/.cursorrules` 复制到你的项目根目录：

```bash
cp arcgis-expert-skill/distributions/cursor/.cursorrules /你的项目根目录/.cursorrules
```

2. Cursor 会在打开项目时自动加载 `.cursorrules` 中的规则
3. 如需 MCP 服务器支持，参见 [MCP 服务器安装 - Cursor](#cursor-mcp-配置)

### 注意事项

- `.cursorrules` 文件已精简至 300 行以内，符合 Cursor 的实际限制
- 包含所有 P0 级关键规则、核心工作流摘要和验证要求

---

## Claude Code 安装

Claude Code 使用项目根目录下的 `CLAUDE.md` 文件作为指令。

### 步骤

1. 将 `distributions/claude/CLAUDE.md` 复制到你的项目根目录：

```bash
cp arcgis-expert-skill/distributions/claude/CLAUDE.md /你的项目根目录/CLAUDE.md
```

2. Claude Code 在启动时会自动读取 `CLAUDE.md` 中的指令
3. 如需 MCP 服务器支持，参见 [MCP 服务器安装 - Claude Code](#claude-code-mcp-配置)

### 注意事项

- `CLAUDE.md` 包含完整 P0 规则、工作流参考和 MCP 工具清单
- Claude Code 支持通过 MCP 直接调用地理空间工具函数

---

## GitHub Copilot 安装

GitHub Copilot 使用 `.github/copilot-instructions.md` 文件定义项目指令。

### 步骤

1. 将 Copilot 指令文件复制到你的项目：

```bash
mkdir -p /你的项目根目录/.github
cp arcgis-expert-skill/distributions/copilot/.github/copilot-instructions.md /你的项目根目录/.github/copilot-instructions.md
```

2. GitHub Copilot 在生成代码时会参考此文件中的规则

### 注意事项

- Copilot 指令文件为精简格式，仅包含核心规则和数据处理约定
- 不包含 MCP 服务器集成（Copilot 目前不支持 MCP 协议）

---

## MCP 服务器安装

MCP（Model Context Protocol）服务器提供 11 个地理空间数据处理工具，可被支持 MCP 协议的 AI 客户端直接调用。

### 前置安装

```bash
# 进入 MCP 服务器目录
cd arcgis-expert-skill/mcp-server

# 安装 Python 依赖
pip install -r requirements.txt
```

### Qoder MCP 配置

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

### Cursor MCP 配置

在 Cursor 设置中（Settings → MCP Servers）添加：

```json
{
  "name": "arcgis-expert-mcp",
  "command": "python",
  "args": ["f:/研究生/未来工作/慧水泽田/arcgis-expert-skill/mcp-server/server.py"]
}
```

### Claude Code MCP 配置

使用命令行添加 MCP 服务器：

```bash
claude mcp add arcgis-expert-mcp -- python f:/研究生/未来工作/慧水泽田/arcgis-expert-skill/mcp-server/server.py
```

### 通用 MCP 客户端

任何支持 Model Context Protocol 的客户端，只需配置：
- **command**: `python`
- **args**: `["<完整路径>/arcgis-expert-skill/mcp-server/server.py"]`
- **transport**: `stdio`

### MCP 工具清单

| 优先级 | 工具名 | 功能说明 |
|--------|--------|----------|
| P0 | `read_shapefile` | 读取 Shapefile，自动处理编码 |
| P0 | `clip_by_boundary` | 按边界裁剪，支持多缓冲区回退 |
| P0 | `check_and_unify_crs` | 检查/统一坐标参考系统 |
| P0 | `validate_geometry` | 验证并修复无效几何 |
| P1 | `spatial_join` | 空间连接 |
| P1 | `fill_administrative_names` | STRtree 空间索引填充村名 |
| P1 | `overlay_with_fallback` | 空间叠置分析（3 级回退） |
| P1 | `validate_field_schema` | 字段结构验证 |
| P2 | `extract_raster_features` | 遥感光谱特征提取 |
| P2 | `classify_land_use` | 土地利用分类 |
| P2 | `batch_process` | 批量工作流执行 |

---

## 依赖安装

### 一键安装所有依赖

```bash
pip install geopandas>=0.12 shapely>=2.0 fiona>=1.9 rasterio>=1.3 scikit-learn>=1.2 numpy>=1.24
```

### 或使用 MCP 服务器的 requirements.txt

```bash
cd arcgis-expert-skill/mcp-server
pip install -r requirements.txt
```

### Windows 特殊说明

- `rasterio` 和 `fiona` 在 Windows 上可能需要预编译二进制包
- 推荐使用 `pip install` 自动下载 wheel 包
- 如遇编译错误，可从 [Unofficial Windows Binaries](https://www.lfd.uci.edu/~gohlke/pythonlibs/) 下载对应版本的 `.whl` 文件手动安装

```bash
# 示例：手动安装 rasterio
pip install rasterio‑1.3.10‑cp310‑cp310‑win_amd64.whl
```

---

## 验证安装

### 1. 验证 Python 依赖

```python
import geopandas
import shapely
import fiona
import rasterio
import sklearn
import numpy

print("geopandas:", geopandas.__version__)
print("shapely:", shapely.__version__)
print("fiona:", fiona.__version__)
print("rasterio:", rasterio.__version__)
print("scikit-learn:", sklearn.__version__)
print("numpy:", numpy.__version__)
print("✅ 所有依赖安装成功")
```

### 2. 验证 Qoder 集成

- 打开 Qoder，确认 `SKILL.md` 被自动加载
- 在对话中提及 ArcGIS 或地理空间相关任务，验证技能被激活

### 3. 验证 Cursor 集成

- 打开 Cursor 项目，确认 `.cursorrules` 被识别
- 在 Chat 或 Compose 中测试地理空间操作建议

### 4. 验证 Claude Code 集成

- 启动 Claude Code，确认 `CLAUDE.md` 被读取
- 测试命令：`请帮我读取一个 Shapefile 文件`

### 5. 验证 MCP 服务器

```bash
# 直接运行服务器测试启动
python arcgis-expert-skill/mcp-server/server.py
```

服务器应启动并等待 stdio 输入，按 Ctrl+C 可退出。

### 6. 验证文件完整性

确认分发包中的文件齐全：

```
arcgis-expert-skill/
├── SKILL.md                          ← Qoder 技能定义
├── skillkit.json                     ← 技能清单
├── INSTALL.md                        ← 本文件
├── mcp-server/                       ← MCP 服务器
│   ├── server.py
│   ├── server.json
│   ├── requirements.txt
│   └── tools/
├── distributions/
│   ├── README.md
│   ├── cursor/
│   │   └── .cursorrules
│   ├── claude/
│   │   └── CLAUDE.md
│   └── copilot/
│       └── .github/
│           └── copilot-instructions.md
├── references/
└── scripts/
```

---

## 常见问题

### Q: 安装后 geopandas 报错 `ModuleNotFoundError: No module named 'fiona'`

**A**: `fiona` 是 `geopandas` 的底层依赖，需单独安装：

```bash
pip install fiona
```

### Q: Windows 上安装 rasterio 失败

**A**: rasterio 依赖 GDAL C 库。在 Windows 上建议使用预编译 wheel 包：

```bash
pip install --only-binary :all: rasterio
```

### Q: Cursor 没有识别 .cursorrules 文件

**A**: 确保 `.cursorrules` 文件位于项目根目录（与 `.git` 同级），而非子目录中。

### Q: Claude Code 没有读取 CLAUDE.md

**A**: 确保 `CLAUDE.md` 位于项目根目录，且文件名为大写 `CLAUDE.md`。

### Q: MCP 服务器启动后无响应

**A**: MCP 服务器使用 `stdio` 传输协议，需要通过 MCP 客户端（如 Qoder、Cursor、Claude Code）调用，不支持直接 HTTP 访问。

### Q: Shapefile 读取时编码报错

**A**: 使用多编码 fallback 策略读取：

```python
for enc in ['utf-8', 'gb18030', 'gbk', 'cp936']:
    try:
        gdf = gpd.read_file(path, encoding=enc)
        break
    except (UnicodeDecodeError, ValueError):
        continue
```

### Q: 坐标转换报错 `CRS not found`

**A**: 确保 EPSG:4527 坐标系已正确安装：

```python
import pyproj
print(pyproj.get_authorities())  # 确认包含 EPSG
gdf = gdf.set_crs(epsg=4527)
```

### Q: 多个平台可以同时使用吗？

**A**: 可以。每个平台的配置文件是独立的，互不干扰。MCP 服务器支持多个客户端同时连接。

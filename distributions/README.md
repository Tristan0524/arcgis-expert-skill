# 分发包说明

本目录包含 ArcGIS 地理空间数据处理专家技能的多平台分发文件。每个平台的配置文件均从源文件 `SKILL.md` 派生，针对各平台的格式要求进行了适配。

## 目录结构

```
distributions/
├── README.md                          ← 本文件
├── cursor/
│   └── .cursorrules                   ← Cursor 项目规则文件
├── claude/
│   └── CLAUDE.md                      ← Claude Code 指令文件
└── copilot/
    └── .github/
        └── copilot-instructions.md    ← GitHub Copilot 指令文件
```

## 源文件与分发关系

| 源文件 | 目标平台 | 分发文件 | 格式说明 |
|--------|----------|----------|----------|
| `SKILL.md` | Qoder | `SKILL.md`（直接使用） | YAML 前置 + Markdown 正文 |
| `SKILL.md` | Cursor | `distributions/cursor/.cursorrules` | 纯 Markdown，无 YAML 前置，≤300 行 |
| `SKILL.md` | Claude Code | `distributions/claude/CLAUDE.md` | Markdown，含 MCP 配置说明 |
| `SKILL.md` | GitHub Copilot | `distributions/copilot/.github/copilot-instructions.md` | 精简 Markdown，核心规则 |

## 各平台文件说明

### Cursor — `.cursorrules`

Cursor 的规则文件使用纯 Markdown 格式，不需要 YAML 前置元数据。文件内容包含：

- 项目上下文（ArcGIS/地理空间专家，中国农田管理领域）
- 所有 P0 级关键规则（8 条强制规则）
- 核心工作流摘要（村级裁剪、图斑融合、村名填充）
- 验证要求和数据 I/O 约定

文件已控制在 300 行以内，符合 Cursor 的实际性能限制。

### Claude Code — `CLAUDE.md`

Claude Code 的指令文件包含：

- 项目描述与范围
- P0 级关键规则（完整代码示例）
- 工作流参考摘要
- MCP 服务器配置指令（`claude mcp add` 命令）
- MCP 工具清单（11 个工具）
- 验证清单

### GitHub Copilot — `copilot-instructions.md`

GitHub Copilot 的指令文件为精简格式，仅包含：

- 核心原则与约束
- 地理空间操作关键规则
- 数据处理约定（编码、字段名、大文件）
- 验证要求

> **注意**：GitHub Copilot 目前不支持 MCP 协议，因此不包含 MCP 服务器集成说明。

## 安装方法

详细的安装步骤请参阅项目根目录下的 [`INSTALL.md`](../INSTALL.md)。

快速参考：

```bash
# Cursor
cp distributions/cursor/.cursorrules /你的项目/.cursorrules

# Claude Code
cp distributions/claude/CLAUDE.md /你的项目/CLAUDE.md

# GitHub Copilot
mkdir -p /你的项目/.github
cp distributions/copilot/.github/copilot-instructions.md /你的项目/.github/copilot-instructions.md
```

## 维护说明

所有分发文件均从 `SKILL.md` 源文件生成。当 `SKILL.md` 更新时，需同步更新各平台的分发文件以保持内容一致。

`skillkit.json` 清单文件定义了各平台的分发路径映射，可用于自动化生成流程。

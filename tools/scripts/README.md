# AI 开发者自动化工具集

本目录包含用于减少 AI 驱动开发行政开销的自动化脚本。

## 工具列表

### 1. AI 上下文管理器 (`ai_context_manager.py`)
该脚本使用 LLM 自动更新项目的 `CONTEXT.md` 文件，确保项目进度实时同步。

**使用方法：**
```bash
# 方式 1：直接传递变更信息
python ai_context_manager.py "完成了 ADR 生成器的实现并添加了文档"

# 方式 2：交互式输入
python ai_context_manager.py
```

**环境变量：**
- `OPENAI_API_KEY`: 必需。您的 OpenAI API 密钥。
- `OPENAI_API_BASE`: 可选。API 基础路径 (默认: `https://api.openai.com/v1`)。

---

### 2. ADR 生成器 (`adr_generator.py`)
该脚本引导用户通过一系列提示生成标准化的架构决策记录 (Architecture Decision Record) 文件。

**使用方法：**
```bash
python adr_generator.py
```
脚本将提示您输入决策标题、背景、替代方案和最终结论，并在 `docs/adr/` 目录下生成 `.md` 文件。

## 安装依赖
```bash
pip install openai
```

## 规模治理约定（P2）

- `tools/scripts/*.py` 顶层文件较多（历史累积）；新增能力优先放入子包（如 `rules_engine/`、`hooks/`、`search/`、`agents/`）。
- 顶层脚本保留“CLI 入口/薄编排”；可复用逻辑下沉到 `_*.py` 或子包模块。
- 新增入口需同时满足：`--help` 可用、`Makefile` 或 `docs/guides/source-of-truth.md` 有发现路径、对应测试存在。

# .jcode/scripts

本目录是 **JCode skill / hook 入口脚本**（薄包装层）。

## 边界

- **这里放什么**：供 `.jcode/hooks.json`、JCode workflow、人工调用的入口脚本；负责参数解析与调用转发。
- **不放什么**：可复用业务逻辑、复杂规则实现、可打包库代码。业务逻辑应放在 `tools/scripts/`。
- **依赖方向**：`.jcode/scripts/*` 可以调用 `tools/scripts/*`；反向依赖应避免。

## 现有模式

- `hooks_runner.py`：转发到 `tools.scripts.agents.hooks_runner`（薄包装示例）。
- 其他 `*-*.py`：对应某个 skill/agent 的 CLI 入口。

新增入口脚本时，优先保持“薄包装 + tools 实现 + 测试在 tests/”。

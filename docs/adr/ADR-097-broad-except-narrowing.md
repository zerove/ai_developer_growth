# ADR-097: 宽捕获收窄与 `BLE001`/`SIM`/`S110`/`S112` 分批入禁

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: 全仓 `pyproject.toml` ruff 配置、`tools/scripts/` 与 `.jcode/scripts/` 的 105 处 `except Exception` 捕获点

## 背景

优化方案 P1 第 8 项记录「宽泛异常收窄（分文件批）：AST 实测 `except Exception` 155 处、静默 pass/continue 约 30 处。门禁路径补警告日志、解析边界收窄异常类型；随之以 `ruff --extend-select BLE,S,SIM` 试跑后分批入禁（先评估存量，吸取 UP042 先例，不要一次拉满）」。2026-12-12 实测复核：

1. **`except Exception` 现 157 处**（`grep` 口径），`ruff BLE001` 在 `tools/scripts/` 命中 **105 处**（其余为已带 `# noqa: BLE001` 的既有标注或测试侧）；
2. **`BLE,S,SIM` 全量试跑 7906 条**，分布为：`S101` assert 7421 条（测试目录绝大多数，生产代码仅 8 处）、`S603` subprocess 无 `shell=` 60 处、`S607` 部分路径执行 32 处、`SIM*` 合计约 180 处、`S110` try-except-pass 7 处、`S112` try-except-continue 3 处（生产面 1 处）；
3. **UP042 先例**（`pyproject.toml` 已有注释）：新规则一次拉满会与既有刻意设计冲突（`StrEnum` 破坏 279 处类型契约）。`S101` 大面积命中测试代码属同型误伤：`assert` 在测试中是正当用途，整族入禁须先做 per-file 豁免；
4. **`S603`/`S607` 非本项问题域**：`subprocess.run` 显式 `shell=False` 与 PATH 解析约定属 ADR-093/既有命令执行面的刻意选择，逐处标注成本远超本项收益，本项不入禁，仅记录。

## 决策

1. **分批入禁（本项范围）**：`pyproject.toml` 的 `[tool.ruff.lint] select` 追加 `BLE001`、`SIM`（全族）、`S110`、`S112`；不追加 `S` 全族（`S101`/`S603`/`S607`/`S108` 等另案评估）；
2. **105 处 `BLE001` 逐处处置**，二选一：
   - 能收窄则收窄：解析边界（YAML/JSON/TOML/AST/tree-sitter 加载）收窄为具体异常类型（如 `(OSError, ValueError)`、`yaml.YAMLError`）；门禁路径补 `logging` 警告后保留宽捕获；
   - 确需保留宽捕获的真边界（插件发现、外部命令、第三方解析回退）加 `# noqa: BLE001` 并注明真边界理由（如既有 `_sc_sbom.py` 降级日志模式）；
3. **`SIM` 自动修后人工复核**：`ruff check --fix --select SIM` 仅限 `tools/`、`.jcode/scripts/`、`tests/` 三面；自动修后逐文件 `git diff` 复核逻辑等价（重点 `SIM105` suppressible-exception、`SIM108` 三元、嵌套 with 合并）；
4. **`S110`/`S112` 与 `BLE001` 同批**：静默 pass/continue 处或补日志、或改显式重抛，与捕获点收窄同文件一并处理，不另起批次；
5. **一次一条路径**：`BLE001` 收窄 → `SIM` 自动修 → `pyproject` 入禁 → 全量 `ruff check` 复验（0 错误）→ 定向测试 + 全量质量门禁后推送。

## 后果

- ✅ 宽捕获从 105 处隐性存在变为显式清单（收窄或标注），新宽捕获会被门禁拦截；
- ✅ `SIM` 样式项清零，后续风格类改动不再积累；
- ⚠️ `S101`（生产 8 处 assert）与 `S603`/`S607`/`S108` 未入禁，属已知保留面，另案评估时须先做 per-file 豁免设计，禁止整族直入；
- ⚠️ 收窄异常类型可能在边界外逸出未预期类型（如 `UnicodeDecodeError` 属 `ValueError` 子类故在内；`MemoryError` 等不在内）——收窄以「输入文件与解析库」为界，外部进程/网络边界保留宽捕获；
- ⚠️ `# noqa: BLE001` 标注须带理由注释，无理由的纯 noqa 视为未处置，复核时打回。

# 项目规范 (SPEC)

> 本文件是 `context-sync.py audit` 的规范审计输入 (默认 `--spec-file SPEC.md`)。
> 条目从 `.adg/rules.yml` 与仓内治理文档提炼, 只收**可机检**项;
> 每条标注唯一机器来源, 文档口径与之冲突以源为准。

## 安全 (来源: `.adg/rules.yml` security 类)

- 禁止 `eval(`/`exec(`/`__import__(` 动态执行入口 (sec-001);
  `os.system(` 禁用, 改 `subprocess.run` 参数列表 (sec-002);
  `import pickle` 慎用 (sec-003); `yaml.load` 必须带 `Loader=` (sec-004)。
- 子进程调用必须带显式 `timeout`: 纯本地只读命令 10s、网络类 60s、
  审计/门禁类长任务 300s (见 `tools/scripts/_common.py` 的
  `run_command` 默认值 `DEFAULT_COMMAND_TIMEOUT`)。

## 错误处理

- 禁止裸 `except:`; 捕获须指定具体异常类型 (仓内 AST 实测裸 except 0 处)。
- 配置/解析类降级必须留日志 (`logger.warning` 级别以上), 禁止静默
  折叠为「无配置」; 探测/缓存类至少 `logger.debug`。
- 宽泛 `except Exception` 仅限有日志的兜底边界 (如 `_sc_sbom` 解析降级)。

## 数值门禁 (唯一来源: `pyproject.toml [tool.adg]`)

- 行覆盖率下限 `cov_min`、分支覆盖率下限 `branch_cov_min` 以该文件
  为准 (当前 80 / 75); 其余文档只写指针, 不复述数值。
- 单文件行数上限以 `rules_engine.max_lines_per_file` 为准。

## 纪律

- 密钥不得硬编码; SQL 不得字符串拼接 (参数化);
- 平台命令 (git/gh) 调用须走带超时的执行路径, 不得裸 `subprocess.run`。

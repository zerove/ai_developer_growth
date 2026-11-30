# 开发工作流指南

本指南定义了使用 jcode 进行 AI Developer Growth 项目开发的标准工作流。

## 快速开始

### 1. 开发新功能

```bash
# 1. 创建功能分支
git checkout -b feature/new-feature

# 2. 开发代码
# ... 编写代码 ...

# 3. 运行本地检查
python .jcode/scripts/governance-auditor.py lint
python .jcode/scripts/governance-auditor.py test

# 4. 提交代码
git add .
git commit -m "feat: 描述新功能"

# 5. 推送并创建 PR
git push origin feature/new-feature
```

### 2. 添加治理文档

```bash
# 1. 创建文档
cat > docs/efficiency/ai-new-doc.md << 'EOF'
---
title: "AI 新文档标准 (AI New Doc)"
description: 文档描述
category: 治理层
tags: ['AI', 'new-doc']
difficulty: 进阶
updated: 2026-07-22
---

# AI 新文档标准 (AI New Doc)

## 导航
- 上一篇: [[ai-previous-doc]]
- 下一篇: [[ai-next-doc]]

## 相关文档
- [[GOVERNANCE|通用治理标准]]
EOF

# 2. 验证文档格式
python .jcode/scripts/governance-docs-validator.py validate

# 3. 更新索引
python .jcode/scripts/governance-docs-validator.py sync-refs

# 4. 提交
git add docs/efficiency/ai-new-doc.md
git commit -m "
```

### 3. 添加测试

```bash
# 1. 创建测试文件
cat > tests/test_new_feature.py << 'EOF'
import unittest
from tools.scripts.new_feature import new_function

class TestNewFeature(unittest.TestCase):
    def test_new_function(self):
        result = new_function()
        self.assertEqual(result, expected)

if __name__ == "__main__":
    unittest.main()
EOF

# 2. 运行测试
python -m pytest tests/test_new_feature.py -v

# 3. 检查覆盖率
python -m pytest tests/ --cov=tools/scripts --cov-report=term-missing

# 4. 提交
git add tests/test_new_feature.py
git commit -m "
```


### 代码质量检查

```bash
# Lint 检查
python .jcode/scripts/governance-auditor.py lint

# Format 检查
python .jcode/scripts/governance-auditor.py format

# 类型检查
python .jcode/scripts/governance-auditor.py typecheck

# 测试
python .jcode/scripts/governance-auditor.py test

# 完整审计
python .jcode/scripts/governance-auditor.py full
```

```bash
# 验证文档格式
python .jcode/scripts/governance-docs-validator.py validate

# 检查索引引用
python .jcode/scripts/governance-docs-validator.py check-index

# 同步交叉引用
python .jcode/scripts/governance-docs-validator.py sync-refs

# 完整验证
python .jcode/scripts/governance-docs-validator.py full
```


```bash
# 验证治理文档
python .jcode/scripts/governance-auditor.py validate-governance-docs
python .jcode/scripts/governance-auditor.py check-ai-sdlc-compliance

# 审计幻觉风险
python .jcode/scripts/governance-auditor.py audit-hallucination-risks
```

### 知识库维护

```bash
# 扫描案例
python .jcode/scripts/knowledge-curator.py scan
python .jcode/scripts/knowledge-curator.py audit

# 验证案例
python .jcode/scripts/knowledge-curator.py validate case-studies/new-case.md

# 同步工具矩阵
python .jcode/scripts/knowledge-curator.py sync

# 更新 MOC
python .jcode/scripts/knowledge-curator.py update-moc
```

## 质量门禁检查清单

### 提交前检查

- [ ] Ruff lint 通过
- [ ] Ruff format 通过
- [ ] MyPy 类型检查通过
- [ ] Pytest 测试通过
- [ ] 覆盖率 ≥ 80%

### PR 审查检查

- [ ] 所有 CI 检查通过
- [ ] 案例格式验证通过
- [ ] 断链检查通过
- [ ] 无安全漏洞

### 发布前检查

- [ ] 完整审计通过
- [ ] 治理文档验证通过
- [ ] 效率报告生成
- [ ] 贡献者排行榜更新

## 故障排除

```bash
# 查看详细错误
python -m pytest tests/ -v --tb=long

# 运行特定测试
python -m pytest tests/test_specific.py -v

# 检查覆盖率
python -m pytest tests/ --cov=tools/scripts --cov-report=html
```

### 断链修复

```bash
# 检查断链
python -m tools.scripts.link_auditor . --check-all

```

### 治理文档问题

```bash
# 检查问题
python .jcode/scripts/governance-docs-validator.py validate

# 同步引用
python .jcode/scripts/governance-docs-validator.py sync-refs
```

# TEST_BASELINE · 测试基线报告（Phase 0 现状审计）

> 基线版本：app **v2.7.2** / schema **2** / prompt **1.8.3**（settings，review.txt 头部标 1.8.0）
> 执行时间：2026-11-28 16:52–16:55
> 执行环境：Windows 11 · Python 3.11 · 本地服务 127.0.0.1:8765 · LLM 已配置（DeepSeek）

---

## 一、基线测试结果

| 测试 | 命令 | 结果 | 说明 |
|---|---|---|---|
| 结构回归 | `python scripts/regression.py` | ✅ **8/8 PASS** | — |
| UI 契约 | `python scripts/ui_contract_check.py` | ✅ **6/6 PASS** | C1 ID 引用完整 / C2 令牌未绕过 / C3 动效降级 / C4 动效令牌 / C5 无外部依赖 / C6 契约落点 |
| Python 编译 | `python -m py_compile app/*.py scripts/*.py` | ✅ 通过 | — |
| JS 语法 | `node --check app/static/app.js` | ✅ 通过 | — |
| 全量自检（离线） | `python scripts/self_test.py --no-llm` | ⚠️ **77/78 检查、26/27 需求** | **1 项 FAIL：`目录归类（报告/文档/便携版）`** |
| test_file 三模块 | `python scripts/test_with_test_file.py` | ✅ **5 篇全通过** | 作文批改 / 范文对比 / 弱项归纳 |

---

## 二、FAIL 项根因分析

**`self_test.py` 的「目录归类（报告/文档/便携版）」检查 FAIL**（第 196–199 行）：

```python
check("目录归类（报告/文档/便携版）",
      all((ROOT / d).is_dir() for d in ("报告", "文档", "便携版", "prompts"))
      and (ROOT / "文档" / "详细设计文档.md").exists()
      and (ROOT / "便携版" / "考研写作工具-便携版.html").exists())
```

- 检查要求 `报告/`、`文档/`、`便携版/`、`prompts/` 四个目录**必须存在**。
- 实测：`报告/` 目录**不存在**（`文档/`、`便携版/`、`prompts/` 均存在）。
- **根因**：版本管理规范 R0 规定「`报告/` 只作暂存，归档后报告不得散落在 `报告/`」；v2.7.x 各任务归档后把 `报告/` 目录一并清空/移除，但 `self_test.py` 的该断言未同步更新，仍要求 `报告/` 目录存在。
- **副作用**：`test_with_test_file.py` 在写报告时会 `mkdir` 重建 `报告/`，因此该 FAIL 会在「先跑 test_file、后跑 self_test」的顺序下被偶然掩盖。这是**规格（R0 归档规则）与测试断言之间的脆弱耦合**，非纯功能缺陷，但属于必须修复的基线不一致。

**结论**：基线**非全绿**，存在 1 项测试-规格不一致。该 FAIL 不涉及批改/对比/弱项三核心功能（三者均通过）。

---

## 三、test_file 三模块逐项结果

| 作文 | 题号 | 档次 | 错误 | 我方亮点 | 范文亮点 | 引擎 |
|---|---|---|---|---|---|---|
| 18年大作文 | E2018-B | 5 档 | 2（suggestion） | 4 | 8 | llm |
| 18年小作文 | E2018-A | 5 档 | 2（suggestion） | 4 | 5 | llm |
| 19年大作文 | E2019-B | 5 档 | 5（suggestion） | 4 | 5 | llm |
| 20年大作文 | E2020-B | 5 档 | 5（suggestion） | 4 | 6 | llm |
| 21年大作文 | E2021-B | 5 档 | 1（suggestion） | 4 | 5 | llm |

> 三模块（作文批改 `/api/analyze`、范文对比 `/api/compare`、弱项归纳 `/api/weakness`）均正常执行并产出有效结果；错误 span 逐字可回溯；C 阶段 `errors_used_only_from_stage_b` 均为 true。
> 注：当前 test_file 仅覆盖**大作文 + 1 篇小作文**，无模考复盘测试用例（模考功能已移除，见 AUDIT_REPORT）。

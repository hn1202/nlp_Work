# 本地网页应用端到端验证记录

验证时间：2026-11-23。验证方式：启动服务后用真实 HTTP 请求逐接口测试。

## 启动

```bash
python app/server.py
# http://127.0.0.1:8765
```

## 接口实测结果

| 接口 | 实测输出 |
|---|---|
| `GET /api/health` | `{"status":"OK","host":"127.0.0.1","port":8765}` |
| `GET /api/meta` | version 1.2.0；questions 40；essays 80；topics 100；templates 24；db_path `app/data/app.db` |
| `GET /api/questions?section=B&year=2024` | `E2024-B`，2 篇范文 |
| `GET /api/questions/E2024-B` | 题目详情 + F1 审题 + 两篇来源（英语真题网、启航考研） |
| `GET /api/topics/random?section=A` | 随机返回 `TA02 资助贫困儿童` |
| `POST /api/analyze`（`examples/demo_submission.json`） | submission 1；engine local-rule；halted false；2 条错误；band 3；rubric 逐字引用 |
| `GET /api/compare?submission_id=1&essay_id=M2024-B-1` | band 3；2 条错误；1 条范文亮点；rubric_quote 非空 |
| `POST /api/practice/topic` | `scored:false`；返回主题内容建议；历史输入 1 条 |
| `GET /api/weakness` | ranking `[collocation:1, structure_monotony:1]`；engine local-rule |
| `GET /api/uploads` | 2 条上传留痕，kind 为 `api_analyze` / `api_practice_topic` |

## 结构校验

规则引擎生成的 STAGE_B 与 STAGE_C 分别送入 `scripts/validate.py`：

```text
STAGE_B validate rc 0  status PASS
STAGE_C validate rc 0  status PASS
```

通过项包括：原文 span 100% exact match、rubric_quote 与 §4 逐字一致、evidence 全部锚定原文、cross_check 为 true、无违规术语。

## 前端

- `/`、`/static/style.css`、`/static/app.js` 均返回 200。
- `node --check app/static/app.js` 通过。

## 说明

验证后数据库已重置为空，用户从干净状态开始。如需复现，重新执行上面的 POST 请求即可。

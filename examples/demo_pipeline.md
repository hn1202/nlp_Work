# 演示：从原始响应到校验通过

本目录给出两个真实可跑的响应样例，分别对应 F3 的 STAGE_A 与 STAGE_C。它们遵循 §9 输出纪律：首行标识 + 一个 JSON 代码块。

## 1. STAGE_A（不合规，HALT）

```bash
python scripts/validate.py \
  --input examples/stage_a_response.txt \
  --context examples/context_stage_a.json \
  --pretty
```

结果：`status: PASS`，通过 5 项检查（必填字段、词数误差、门槛一致性、compliant 公式一致性、无违规术语）。
含义：该响应正确判定 `compliant=false`，因此 F3 必须停止，不能进入 B/C。

## 2. STAGE_C（档次判定）

```bash
python scripts/validate.py \
  --input examples/stage_c_response.txt \
  --context examples/context_stage_c.json \
  --pretty
```

结果：`status: PASS`，通过 5 项检查（rubric 引文逐字一致、全部 evidence 锚定原文、cross_check 为 true、字段完整、无违规术语）。

## 3. 全量回归

```bash
python scripts/regression.py
```

结果（本次实测）：

```text
status: PASS
total: 8, passed: 8, failed: 0
R-01 evidence 锚定            PASS
R-02 C 阶段引入新错误          FAIL(符合预期，被校验器拦截)
R-03 词汇替换字段完整          PASS
R-04 出现"相似度"              FAIL(符合预期，被校验器拦截)
R-05 骨架句缺 ___ / 词汇不足    FAIL(符合预期，被校验器拦截)
R-06a A 阶段不合规 HALT        PASS
R-06b A 阶段结论自相矛盾        FAIL(符合预期，被校验器拦截)
R-07 档次校准                  PASS
```

`expected: FAIL` 的夹具用于验证校验器确实能拦住违规行为，不是工具故障。

## 4. 记忆链路

```bash
python scripts/memory.py record --feature F3 --stage STAGE_B \
  --payload examples/stage_b_payload.json --task-type Postgrad1B_Cartoon
python scripts/memory.py aggregate
```

`aggregate` 输出降序的 `frequency_ranking`，即 F5 微训练的输入。演示后已把 `memory/*.json` 重置为空，用户从干净状态开始。

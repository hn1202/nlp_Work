#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PG1-WRITING-TOOL-SPEC v1.1.0 结构校验器。

把 §1 GLOBAL_INVARIANTS 与各 feature validators 变成可执行检查。
用法：
  python scripts/validate.py --input response.txt --context context.json
  cat response.txt | python scripts/validate.py --stdin --context context.json
  python scripts/validate.py --envelope envelope.json

response.txt 形如：
  [FEATURE:F3][STAGE:STAGE_A][PROMPT_VER:1.7.0]
  ```json
  {...}
  ```

context.json 形如：
  {"essay_text": "...", "task_type": "Postgrad1B_Cartoon",
   "section": "B", "error_list": [...], "source_essay": "..."}

退出码：0 = 通过；1 = 存在 violation；2 = 输入错误。
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUBRIC_PATH = ROOT / "data" / "rubric.json"
TIER_PATH = ROOT / "data" / "lexical_tier.json"

HEADER_RE = re.compile(r"\[FEATURE:(F\d)\]\[STAGE:(STAGE_[ABC]|NA)\]\[PROMPT_VER:([0-9.]+)\]")
JSON_BLOCK_RE = re.compile(r"```json\s*(.*?)\s*```", re.S)
FORBIDDEN_TERMS = ["相似度", "查重", "plagiarism"]
EN_PROSE_FIELDS = {"min_risk_en", "upgrade_en", "example_filled", "pattern", "correction", "expression"}
ACTION_VERBS_ZH = ["改写", "重写", "替换", "合并", "拆分"]
MICRO_VERBS = ["改写", "重写", "替换", "合并", "拆分"]
SUBCLAUSES = {"content", "lexis", "grammar", "cohesion", "format", "register", "effect"}
TIERS = {"T1", "T2", "T3", "T4"}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class Report:
    def __init__(self, feature, stage):
        self.feature = feature
        self.stage = stage
        self.passed = []
        self.violations = []
        self.warnings = []

    def ok(self, check):
        self.passed.append(check)

    def fail(self, inv, detail):
        self.violations.append({"inv": inv, "detail": detail})

    def warn(self, detail):
        self.warnings.append(detail)

    def to_dict(self):
        return {
            "status": "PASS" if not self.violations else "FAIL",
            "feature": self.feature,
            "stage": self.stage,
            "passed": self.passed,
            "violations": self.violations,
            "warnings": self.warnings,
            "summary": {
                "passed_count": len(self.passed),
                "violation_count": len(self.violations),
            },
        }


def require_keys(rep, obj, keys, inv="INV-08"):
    missing = [k for k in keys if k not in obj]
    if missing:
        rep.fail(inv, "missing required keys: " + ", ".join(missing))
    else:
        rep.ok("required_keys_present")


def is_null_or(obj, key, typ):
    v = obj.get(key)
    return v is None or isinstance(v, typ)


def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def word_count(text):
    return len(re.findall(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", text))


def json_strings(obj, fields=None):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and (fields is None or k in fields):
                out.append((k, v))
            elif isinstance(v, (dict, list)):
                out.extend(json_strings(v, fields))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(json_strings(item, fields))
    return out


def check_forbidden_terms(rep, payload):
    hits = []
    for _, text in json_strings(payload):
        for term in FORBIDDEN_TERMS:
            if term.lower() in text.lower():
                hits.append(term)
    if hits:
        rep.fail("INV-04", "forbidden template/plagiarism terms found: " + ", ".join(sorted(set(hits))))
    else:
        rep.ok("INV-04_no_plagiarism_terms")


def check_memorizable(rep, payload, source):
    """INV-06：检测非原文中出现的连续 >=2 句完整英文。"""
    found = []
    for key, text in json_strings(payload, EN_PROSE_FIELDS):
        if "___" in text:
            continue
        sentences = split_sentences(text)
        run = []
        for s in sentences + [""]:
            if s and word_count(s) >= 5 and re.search(r"[.!?]$", s):
                run.append(s)
            else:
                if len(run) >= 2:
                    joined = " ".join(run)
                    if source and joined in source:
                        pass
                    else:
                        found.append(joined)
                run = []
    if found:
        rep.fail("INV-06", "memorizable 2+ sentence run(s): " + found[0][:160])
    else:
        rep.ok("INV-06_no_full_memorizable_paragraph")


def validate_common(rep, payload):
    check_forbidden_terms(rep, payload)
    if "execution_failed" in payload and payload.get("execution_failed") is True:
        require_keys(rep, payload, ["execution_failed", "reason", "partial"])


def validate_stage_a(rep, p, ctx):
    require_keys(rep, p, ["compliant", "relevance", "reason_zh", "word_count", "below_threshold",
                          "copied_spans", "task_type_guess", "issues"])
    if p.get("relevance") not in {"relevant", "partially_relevant", "off_topic"}:
        rep.fail("F3A", "invalid relevance: %r" % p.get("relevance"))
    if not isinstance(p.get("word_count"), int):
        rep.fail("F3A", "word_count must be integer")
    if not isinstance(p.get("compliant"), bool):
        rep.fail("F3A", "compliant must be boolean")
    if p.get("compliant") is False and not p.get("issues"):
        rep.fail("F3A", "compliant=false requires non-empty issues")
    if ctx.get("essay_text") and isinstance(p.get("word_count"), int):
        actual = word_count(ctx["essay_text"])
        if actual and abs(actual - p["word_count"]) / actual > 0.05:
            rep.fail("F3A", "word_count deviates >5%% from tokenized essay (%d vs %d)" % (p["word_count"], actual))
        else:
            rep.ok("F3A_word_count_within_5pct")
    if not p.get("reason_zh"):
        rep.fail("INV-09", "STAGE_A.reason_zh empty")
    if any(term in str(p.get("reason_zh", "")) for term in FORBIDDEN_TERMS):
        rep.fail("INV-04", "forbidden term in reason_zh")

    # A2/A3/A4 一致性：门槛 100/160，照搬占比 <20%
    task_type = str(ctx.get("task_type") or p.get("task_type_guess") or "")
    threshold = 100 if task_type.startswith("Postgrad1A") else 160
    if isinstance(p.get("word_count"), int):
        expected_below = p["word_count"] < threshold
        if p.get("below_threshold") != expected_below:
            rep.fail("F3A/A2", "below_threshold mismatch: got %r expected %r (threshold %d)"
                     % (p.get("below_threshold"), expected_below, threshold))
        else:
            rep.ok("F3A_threshold_consistent")
    spans = p.get("copied_spans") or []
    copied_words = sum(word_count(s) for s in spans if isinstance(s, str))
    wc = p.get("word_count") or 0
    ratio = copied_words / wc if wc else 0.0
    if ratio >= 0.2:
        rep.fail("F3A/A3", "copied_spans ratio %.2f >= 0.20" % ratio)
    truth = str(ctx.get("task_type") or "")
    guess = str(p.get("task_type_guess") or "")
    task_match = True
    if truth and guess:
        task_match = ((truth.startswith("Postgrad1A") == guess.startswith("Postgrad1A"))
                      and (truth.startswith("Postgrad1B") == guess.startswith("Postgrad1B")))
    expected_compliant = (p.get("relevance") != "off_topic" and not p.get("below_threshold")
                          and ratio < 0.2 and task_match)
    if isinstance(p.get("compliant"), bool) and p["compliant"] != expected_compliant:
        rep.fail("F3A", "compliant inconsistent with A1-A4: got %r expected %r"
                 % (p["compliant"], expected_compliant))
    else:
        rep.ok("F3A_compliant_formula_consistent")


def validate_stage_b(rep, p, ctx):
    require_keys(rep, p, ["error_list", "dimension_summary", "attempted_complexity_count"])
    errors = p.get("error_list")
    if not isinstance(errors, list):
        rep.fail("F3B", "error_list must be array")
        return
    essay = ctx.get("essay_text", "")
    required_item = ["id", "span", "dimension", "error_type", "severity", "correction",
                     "reason_zh", "tier_before", "tier_after", "collocation_natural",
                     "replace_verdict", "attempted_complexity"]
    dims = {"grammar", "lexis", "syntax", "cohesion", "content"}
    counts = {d: 0 for d in dims}
    for i, e in enumerate(errors):
        if not isinstance(e, dict):
            rep.fail("INV-08", "error_list[%d] not object" % i)
            continue
        missing = [k for k in required_item if k not in e]
        if missing:
            rep.fail("INV-08", "error_list[%d] missing keys: %s" % (i, ",".join(missing)))
            continue
        if not e["span"] or e["span"] not in essay:
            rep.fail("F3B/R1", "error_list[%d].span not exact substring of essay: %r" % (i, e["span"]))
        if e["dimension"] not in dims:
            rep.fail("F3B", "error_list[%d].dimension invalid: %r" % (i, e["dimension"]))
        else:
            counts[e["dimension"]] += 1
        if e["severity"] not in {"error", "suggestion"}:
            rep.fail("INV-05", "error_list[%d].severity invalid" % i)
        reason = e.get("reason_zh")
        if not reason or len(re.findall(r"[。！？!?]", reason)) > 1:
            rep.fail("INV-09", "error_list[%d].reason_zh empty or >1 sentence" % i)
        if not e.get("correction"):
            rep.fail("INV-09", "error_list[%d].correction empty" % i)
        tb, ta = e.get("tier_before"), e.get("tier_after")
        if tb is not None and tb not in TIERS:
            rep.fail("INV-07", "error_list[%d].tier_before invalid" % i)
        if ta is not None and ta not in TIERS:
            rep.fail("INV-07", "error_list[%d].tier_after invalid" % i)
        if tb in TIERS and ta in TIERS:
            tier_order = ["T1", "T2", "T3", "T4"]
            jump = tier_order.index(ta) - tier_order.index(tb)
            if jump > 2:
                rep.fail("INV-03", "error_list[%d] tier jump >2" % i)
            if jump > 0 and e.get("collocation_natural") is not True and e.get("replace_verdict") != "keep_original":
                rep.fail("INV-03", "error_list[%d] upgraded tier without natural collocation" % i)
        if e["dimension"] == "lexis" and e.get("replace_verdict") not in {"replace", "keep_original"}:
            rep.fail("INV-03", "error_list[%d] lexis item lacks replace_verdict" % i)
        if e.get("replace_verdict") == "replace" and not isinstance(e.get("collocation_natural"), bool):
            rep.fail("INV-03", "error_list[%d] replace without collocation_natural bool" % i)

    summary = p.get("dimension_summary") or {}
    for d, n in counts.items():
        if summary.get(d) != n:
            rep.fail("F3B", "dimension_summary.%s=%r but counted %d" % (d, summary.get(d), n))
    if not errors:
        rep.ok("F3B_error_list_empty_allowed")
    else:
        rep.ok("F3B_span_exact_match_100pct")
        rep.ok("F3B_dimension_summary_consistent")
    check_memorizable(rep, p, essay)


def validate_stage_c(rep, p, ctx):
    require_keys(rep, p, ["band", "score_range", "within_band", "rubric_quote", "evidence",
                          "rationale_trace", "upgrade_paths", "cross_check"])
    band = p.get("band")
    if band not in {0, 1, 2, 3, 4, 5}:
        rep.fail("F3C", "invalid band: %r" % band)
        return
    section = ctx.get("section") or ("A" if str(ctx.get("task_type", "")).startswith("Postgrad1A") else "B")
    rubric = load_json(RUBRIC_PATH)["sections"][section]["bands"][str(band)]
    if p.get("rubric_quote") != rubric["descriptor"]:
        rep.fail("F3C/Rubric", "rubric_quote not verbatim from §4/%s/band%s" % (section, band))
    else:
        rep.ok("F3C_rubric_quote_verbatim")
    if p.get("score_range") != rubric["score_range"]:
        rep.fail("F3C", "score_range mismatch: %r != %r" % (p.get("score_range"), rubric["score_range"]))
    if p.get("within_band") not in {"high", "mid", "low"}:
        rep.fail("F3C", "invalid within_band")
    essay = ctx.get("essay_text", "")
    evidence = p.get("evidence") or []
    if len(evidence) < 2:
        rep.fail("INV-01", "evidence length < 2")
    for i, ev in enumerate(evidence):
        if not isinstance(ev, dict) or "span" not in ev or "supports" not in ev:
            rep.fail("INV-01", "evidence[%d] malformed" % i)
            continue
        if not ev["span"] or ev["span"] not in essay:
            rep.fail("INV-01", "evidence[%d].span not in essay" % i)
        if ev["supports"] not in SUBCLAUSES:
            rep.fail("INV-01", "evidence[%d].supports invalid" % i)
    if evidence:
        rep.ok("INV-01_all_evidence_anchored")
    trace = p.get("rationale_trace") or []
    for i, t in enumerate(trace):
        if not isinstance(t, dict):
            rep.fail("F3C", "rationale_trace[%d] malformed" % i)
            continue
        if not all(k in t for k in ("claim", "evidence_span", "rubric_ref")):
            rep.fail("F3C", "rationale_trace[%d] missing keys" % i)
        if t.get("evidence_span") not in essay:
            rep.fail("INV-01", "rationale_trace[%d].evidence_span not in essay" % i)
        if t.get("rubric_ref") not in SUBCLAUSES:
            rep.fail("F3C", "rationale_trace[%d].rubric_ref invalid" % i)
    ids = {e.get("id") for e in (ctx.get("error_list") or []) if isinstance(e, dict)}
    upgrades = p.get("upgrade_paths") or []
    for i, u in enumerate(upgrades):
        if not isinstance(u, dict):
            rep.fail("INV-02", "upgrade_paths[%d] malformed" % i)
            continue
        if not all(k in u for k in ("target_error_id", "action_zh", "expected_effect")):
            rep.fail("INV-02", "upgrade_paths[%d] missing keys" % i)
        if u.get("target_error_id") not in ids:
            rep.fail("INV-02", "upgrade_paths[%d].target_error_id not in STAGE_B.error_list" % i)
    if isinstance(band, int) and band <= 4 and not (2 <= len(upgrades) <= 3):
        rep.fail("F3C", "band<=4 requires 2-3 upgrade_paths, got %d" % len(upgrades))
    cross = p.get("cross_check") or {}
    if cross.get("errors_used_only_from_stage_b") is not True:
        rep.fail("INV-02", "cross_check.errors_used_only_from_stage_b must be true")
    else:
        rep.ok("INV-02_cross_check_true")


def validate_f1(rep, p, ctx):
    require_keys(rep, p, ["task_type", "core_message_zh", "required_points", "deviation_traps", "outline_check"])
    section = ctx.get("section") or ("A" if str(p.get("task_type", "")).startswith("Postgrad1A") else "B")
    minimum = 4 if section == "A" else 3
    if len(p.get("required_points") or []) < minimum:
        rep.fail("F1", "required_points < %d for section %s" % (minimum, section))
    traps = p.get("deviation_traps") or []
    if not (2 <= len(traps) <= 3):
        rep.fail("F1", "deviation_traps must be 2-3")
    for i, t in enumerate(traps):
        if not isinstance(t, dict) or not t.get("direction") or not t.get("reason"):
            rep.fail("F1", "deviation_traps[%d] missing direction/reason" % i)
    for i, o in enumerate(p.get("outline_check") or []):
        if not isinstance(o, dict):
            rep.fail("F1", "outline_check[%d] malformed" % i)
            continue
        if o.get("status") not in {"on_topic", "marginal", "off_topic"}:
            rep.fail("F1", "outline_check[%d].status invalid" % i)
        if not o.get("evidence_from_prompt"):
            rep.fail("F1", "outline_check[%d].evidence_from_prompt empty" % i)
    if any(term in json.dumps(p, ensure_ascii=False) for term in FORBIDDEN_TERMS):
        rep.fail("INV-04", "forbidden term in F1 output")


def validate_f2(rep, p, ctx):
    require_keys(rep, p, ["functional_sentence", "paragraph_function", "match", "match_reason_zh", "detail_directions"])
    if p.get("match") not in {"match", "marginal", "mismatch"}:
        rep.fail("F2", "invalid match")
    dirs = p.get("detail_directions") or []
    if not (2 <= len(dirs) <= 3):
        rep.fail("F2", "detail_directions must be 2-3")
    for i, d in enumerate(dirs):
        if not isinstance(d, dict):
            rep.fail("F2", "detail_directions[%d] malformed" % i)
            continue
        missing = [k for k in ("direction_type", "direction_desc_zh", "min_risk_en", "upgrade_en",
                               "collocation_check_zh", "usage_flag") if k not in d]
        if missing:
            rep.fail("INV-08", "detail_directions[%d] missing %s" % (i, ",".join(missing)))
            continue
        if d.get("usage_flag") not in {"direct_use", "rewrite_before_use"}:
            rep.fail("F2", "detail_directions[%d].usage_flag invalid" % i)
        if d.get("upgrade_en") is not None and not d.get("collocation_check_zh"):
            rep.fail("F2", "detail_directions[%d] upgrade_en without collocation_check_zh" % i)
    check_memorizable(rep, p, ctx.get("essay_text") or ctx.get("source_essay") or "")


def validate_f4(rep, p, ctx):
    require_keys(rep, p, ["paragraph_functions", "skeleton_patterns", "topic_lexicon"])
    paras = p.get("paragraph_functions") or []
    patterns = p.get("skeleton_patterns") or []
    if len(patterns) < len(paras):
        rep.fail("F4", "skeleton_patterns count < paragraph_functions count")
    for i, pat in enumerate(patterns):
        if not isinstance(pat, dict):
            rep.fail("F4", "skeleton_patterns[%d] malformed" % i)
            continue
        if not all(k in pat for k in ("pattern", "applicable_function", "example_filled")):
            rep.fail("INV-08", "skeleton_patterns[%d] missing keys" % i)
        if "___" not in str(pat.get("pattern", "")):
            rep.fail("INV-06", "skeleton_patterns[%d] lacks ___ placeholder" % i)
    lex = p.get("topic_lexicon") or []
    if not (5 <= len(lex) <= 8):
        rep.fail("F4", "topic_lexicon must be 5-8, got %d" % len(lex))
    for i, item in enumerate(lex):
        if not isinstance(item, dict) or not all(k in item for k in ("expression", "tier", "typical_collocation")):
            rep.fail("F4", "topic_lexicon[%d] malformed" % i)
            continue
        if item.get("tier") not in TIERS:
            rep.fail("INV-07", "topic_lexicon[%d].tier invalid" % i)
    check_memorizable(rep, p, ctx.get("source_essay") or "")


def validate_f5(rep, p, ctx):
    require_keys(rep, p, ["frequency_ranking", "micro_tasks"])
    ranking = p.get("frequency_ranking") or []
    counts = [r.get("count") for r in ranking if isinstance(r, dict)]
    if counts != sorted(counts, reverse=True):
        rep.fail("F5", "frequency_ranking not descending")
    tasks = p.get("micro_tasks") or []
    if len(tasks) != 6:
        rep.fail("F5", "micro_tasks length must be 6, got %d" % len(tasks))
    for i, t in enumerate(tasks):
        if not isinstance(t, dict) or not all(k in t for k in ("error_type", "task_zh", "pass_criterion_zh")):
            rep.fail("F5", "micro_tasks[%d] malformed" % i)
            continue
        if not any(v in t["task_zh"] for v in MICRO_VERBS):
            rep.fail("INV-10", "micro_tasks[%d].task_zh lacks action verb" % i)
        if not t.get("pass_criterion_zh"):
            rep.fail("F5", "micro_tasks[%d].pass_criterion_zh empty" % i)


def validate_f6(rep, p, ctx):
    require_keys(rep, p, ["time_allocation", "struggle_cost", "hard_rule_next_round"])
    ta = p.get("time_allocation") or {}
    if not isinstance(ta.get("within_range"), bool):
        rep.fail("F6", "time_allocation.within_range must be bool")
    rule = str(p.get("hard_rule_next_round", ""))
    if not re.search(r"\d", rule):
        rep.fail("F6", "hard_rule_next_round lacks numeric threshold")
    if not any(v in rule for v in ACTION_VERBS_ZH):
        rep.fail("F6", "hard_rule_next_round lacks action verb")
    if rule:
        rep.ok("F6_hard_rule_actionable")
    ids = {e.get("id") for e in (ctx.get("error_list") or []) if isinstance(e, dict)}
    for eid in (p.get("struggle_cost") or {}).get("trade_off_error_ids", []) or []:
        if ids and eid not in ids:
            rep.fail("F6", "trade_off_error_id %s not in STAGE_B.error_list" % eid)


VALIDATORS = {
    ("F3", "STAGE_A"): validate_stage_a,
    ("F3", "STAGE_B"): validate_stage_b,
    ("F3", "STAGE_C"): validate_stage_c,
    ("F1", "NA"): validate_f1,
    ("F2", "NA"): validate_f2,
    ("F4", "NA"): validate_f4,
    ("F5", "NA"): validate_f5,
    ("F6", "NA"): validate_f6,
}


def parse_input(text):
    """返回 (feature, stage, payload, declared_version)。"""
    header = HEADER_RE.search(text)
    block = JSON_BLOCK_RE.search(text)
    raw = block.group(1) if block else text
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("invalid JSON: %s" % exc)
    if isinstance(data, dict) and "payload" in data and "feature" in data:
        return data["feature"], data.get("stage", "NA"), data["payload"], data.get("prompt_version")
    if header:
        return header.group(1), header.group(2), data, header.group(3)
    return None, None, data, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--envelope")
    ap.add_argument("--context")
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()

    sources = [args.input, args.envelope]
    if args.stdin:
        text = sys.stdin.read()
    else:
        picked = [s for s in sources if s]
        if len(picked) != 1:
            print(json.dumps({"status": "ERROR", "detail": "provide exactly one of --input/--stdin/--envelope"}, ensure_ascii=False))
            return 2
        text = Path(picked[0]).read_text(encoding="utf-8")

    ctx = load_json(args.context) if args.context else {}
    try:
        feature, stage, payload, version = parse_input(text)
    except ValueError as exc:
        print(json.dumps({"status": "ERROR", "detail": str(exc)}, ensure_ascii=False))
        return 2

    if feature is None:
        print(json.dumps({"status": "ERROR", "detail": "cannot determine feature/stage; add header line or use envelope"}, ensure_ascii=False))
        return 2

    rep = Report(feature, stage)
    validate_common(rep, payload)
    fn = VALIDATORS.get((feature, stage))
    if fn is None:
        rep.fail("INV-08", "no validator registered for %s/%s" % (feature, stage))
    else:
        fn(rep, payload, ctx)

    if version and version not in {"1.1.0", "1.2.0", "1.3.0", "1.4.0", "1.5.0", "1.6.0", "1.7.0"}:
        rep.warn("PROMPT_VER %s not in supported versions 1.1.0/1.2.0/1.3.0/1.4.0/1.5.0/1.6.0/1.7.0" % version)

    out = rep.to_dict()
    print(json.dumps(out, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0 if not rep.violations else 1


if __name__ == "__main__":
    sys.exit(main())

"""產生學習總結報告。"""
from __future__ import annotations

import json
from collections import Counter

from .config import ERROR_TYPES, LEVELS, SCENARIOS, SCORE_KEYS
from .llm import chat_json

REPORT_PROMPT = """You are an English speaking coach writing a learning report for a Taiwanese learner.
Level: {level_en}. Scenario: {scenario_en}.
Below is every round: the AI question, the learner's answer, the corrected sentence and errors.
{turns}

Error statistics: {error_counts}
Average scores (1-5): {avg_scores}

Write in Traditional Chinese (English examples may stay in English).
Return ONLY a JSON object:
{{
  "summary_zh": "整體表現總結（2-3 句）",
  "strengths_zh": ["做得好的地方", "..."],
  "weaknesses_zh": ["需要加強的地方（具體指出錯誤類型與例子）", "..."],
  "useful_expressions": ["3-5 useful English sentences for this scenario the learner should memorise"],
  "next_practice_zh": "下次練習建議（建議的程度、情境與要加強的重點）"
}}"""


def compute_stats(session: dict) -> dict:
    turns = [t for t in session["turns"] if t.get("analysis")]
    counts = Counter()
    for t in turns:
        for e in t["analysis"]["errors"]:
            counts[e["type"]] += 1
    valid = [t for t in turns if t["analysis"].get("ok")]
    avg = {}
    for k in SCORE_KEYS:
        vals = [t["analysis"]["scores"][k] for t in valid]
        avg[k] = round(sum(vals) / len(vals), 1) if vals else None
    return {
        "rounds_completed": len(turns),
        "voice_rounds": sum(1 for t in turns if t.get("input_mode") == "voice"),
        "text_rounds": sum(1 for t in turns if t.get("input_mode") == "text"),
        "correct_rounds": sum(1 for t in valid if t["analysis"]["is_correct"]),
        "error_counts": dict(counts.most_common()),
        "avg_scores": avg,
    }


def generate_learning_report(llm, session: dict) -> dict:
    """整理學習總結與改善建議；LLM 失敗時只回傳統計數據。"""
    stats = compute_stats(session)
    report = {"stats": stats, "summary_zh": "", "strengths_zh": [], "weaknesses_zh": [],
              "useful_expressions": [], "next_practice_zh": ""}
    if stats["rounds_completed"] == 0:
        report["summary_zh"] = "這次還沒有完成任何一輪練習，下次試著至少回答一題吧！"
        return report

    lines = []
    for t in session["turns"]:
        a = t.get("analysis") or {}
        errs = "; ".join(f"{e['type']}: {e['original']} -> {e['correction']}" for e in a.get("errors", []))
        lines.append(f"Round {t['round']}\n  AI: {t['question']}\n  Learner: {t['transcript']}\n"
                     f"  Corrected: {a.get('corrected_sentence', '')}\n  Errors: {errs or 'none'}")
    prompt = REPORT_PROMPT.format(
        level_en=LEVELS[session["level"]]["en"], scenario_en=SCENARIOS[session["scenario"]]["en"],
        turns="\n".join(lines),
        error_counts=json.dumps({ERROR_TYPES[k]: v for k, v in stats["error_counts"].items()},
                                ensure_ascii=False),
        avg_scores=json.dumps(stats["avg_scores"]))
    try:
        data = chat_json(llm, [{"role": "user", "content": prompt}], temperature=0.4) or {}
    except Exception:  # noqa: BLE001
        data = {}
    for key in ("summary_zh", "next_practice_zh"):
        report[key] = str(data.get(key) or "")
    for key in ("strengths_zh", "weaknesses_zh", "useful_expressions"):
        val = data.get(key) or []
        report[key] = [str(v) for v in val] if isinstance(val, list) else [str(val)]
    if not report["summary_zh"]:
        report["summary_zh"] = "（AI 總結暫時無法產生，以下為統計結果。）"
    return report

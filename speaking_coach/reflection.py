"""Reflection Agent：分析使用者英文（文法、用字、自然度、切題），並給計畫調整建議。

一次 LLM 呼叫同時完成「分析」與「下一輪重點建議」，節省 API 次數與等待時間。
"""
from __future__ import annotations

import json

from .config import ERROR_TYPES, LEVELS, SCENARIOS, SCORE_KEYS
from .llm import chat_json

REFLECTION_PROMPT = """You are the Reflection Agent of an English speaking coach for Taiwanese learners.
Analyse the learner's latest spoken answer (it came from speech recognition, so ignore
capitalisation and punctuation problems).

Learner level: {level_en}
Scenario: {scenario_en}
This round's goal: {goal}
Question the AI asked: "{question}"
Learner's answer: "{answer}"
Errors already made in earlier rounds: {past_errors}

Check grammar, word choice, naturalness and whether the answer is on topic.
Be encouraging and judge relative to the learner's level (do not nitpick a beginner's
simple but correct sentence). Only list real errors.

Allowed error types (use these keys only): {error_types}

Return ONLY a JSON object:
{{
  "is_correct": true/false,
  "corrected_sentence": "the learner's answer with errors fixed (keep their meaning)",
  "better_expression": "a more natural way a native speaker would say it",
  "errors": [{{"type": "<error key>", "original": "wrong part", "correction": "fixed part",
              "explanation_zh": "用繁體中文簡短說明為什麼錯"}}],
  "on_topic": true/false,
  "scores": {{"grammar": 1-5, "vocabulary": 1-5, "naturalness": 1-5, "relevance": 1-5}},
  "feedback_zh": "一兩句繁體中文的整體回饋，先稱讚再提醒",
  "next_focus_zh": "下一輪建議加強的重點（繁體中文，20字內）",
  "plan_adjustment_zh": "為什麼要這樣調整計畫（繁體中文，30字內）"
}}"""


def _clamp_score(v, default=3) -> int:
    try:
        return max(1, min(5, int(round(float(v)))))
    except (TypeError, ValueError):
        return default


def normalize_analysis(data: dict | None, answer: str) -> dict:
    """把模型輸出整理成固定格式，避免缺欄位或型別錯誤導致介面壞掉。"""
    data = data if isinstance(data, dict) else {}
    errors = []
    for e in data.get("errors") or []:
        if not isinstance(e, dict):
            continue
        etype = str(e.get("type", "other")).strip().lower().replace(" ", "_").replace("-", "_")
        if etype not in ERROR_TYPES:
            etype = "other"
        errors.append({
            "type": etype,
            "type_zh": ERROR_TYPES[etype],
            "original": str(e.get("original", "")),
            "correction": str(e.get("correction", "")),
            "explanation_zh": str(e.get("explanation_zh", "")),
        })
    scores_in = data.get("scores") if isinstance(data.get("scores"), dict) else {}
    scores = {k: _clamp_score(scores_in.get(k)) for k in SCORE_KEYS}
    on_topic = data.get("on_topic")
    on_topic = True if on_topic is None else bool(on_topic)
    if not on_topic and not any(e["type"] == "off_topic" for e in errors):
        errors.append({"type": "off_topic", "type_zh": ERROR_TYPES["off_topic"],
                       "original": answer, "correction": "",
                       "explanation_zh": "回答和問題不太相關，試著直接回答問題。"})
    return {
        "is_correct": bool(data.get("is_correct", not errors)) and not errors,
        "corrected_sentence": str(data.get("corrected_sentence") or answer),
        "better_expression": str(data.get("better_expression") or ""),
        "errors": errors,
        "on_topic": on_topic,
        "scores": scores,
        "feedback_zh": str(data.get("feedback_zh") or ""),
        "next_focus_zh": str(data.get("next_focus_zh") or ""),
        "plan_adjustment_zh": str(data.get("plan_adjustment_zh") or ""),
        "ok": bool(data),
    }


def analyze_english(llm, answer: str, question: str, plan: dict) -> dict:
    """分析一句英文，回傳修正句、錯誤類型、分數與下一輪建議。

    LLM 失敗時回傳 ``ok=False`` 的空分析，讓對話可以繼續。
    """
    stage = plan["stages"][min(plan["current_round"], plan["total_rounds"]) - 1]
    prompt = REFLECTION_PROMPT.format(
        level_en=LEVELS[plan["level"]]["en"],
        scenario_en=SCENARIOS[plan["scenario"]]["en"],
        goal=stage["goal_zh"],
        question=question.replace('"', "'"),
        answer=answer.replace('"', "'"),
        past_errors=json.dumps(plan.get("error_counts", {})) or "none",
        error_types=", ".join(ERROR_TYPES),
    )
    try:
        data = chat_json(llm, [{"role": "user", "content": prompt}], temperature=0.2)
    except Exception:  # noqa: BLE001
        data = None
    result = normalize_analysis(data, answer)
    if not result["ok"]:
        result["feedback_zh"] = "（這一輪分析暫時失敗，已跳過，不影響後續練習。）"
    return result

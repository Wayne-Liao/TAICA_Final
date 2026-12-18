"""Planning Agent：制定練習計畫，並依 Reflection 的錯誤紀錄更新。"""
from __future__ import annotations

import copy
from collections import Counter

from .config import ERROR_TYPES, LEVELS, SCENARIOS
from .llm import chat_json

PLAN_PROMPT = """You are the Planning Agent of an English speaking coach for Taiwanese learners.
Design a {rounds}-round speaking practice plan.
Learner level: {level_en}
Scenario: {scenario_en} (the AI plays {role})

Each round is ONE question from the AI and ONE spoken answer from the learner,
so every round must have a single, small, concrete goal. Rounds should progress
naturally like a real conversation in this scenario, from easy to harder.
Suggested stages (you may refine them): {stages}

Return ONLY a JSON object:
{{"stages": [
  {{"round": 1,
    "goal_zh": "這一輪的練習目標（繁體中文，15字內）",
    "target_patterns": ["1-3 short English sentence patterns the learner should try"],
    "ai_task": "English instruction for the AI partner: what to say/ask in this round"}}
]}}
The list must contain exactly {rounds} items."""


def _template_stages(scenario: str, rounds: int) -> list[dict]:
    base = SCENARIOS[scenario]["stages"]
    stages = []
    for i in range(rounds):
        goal = base[i % len(base)]
        stages.append({
            "round": i + 1,
            "goal_zh": goal,
            "target_patterns": [],
            "ai_task": f"Continue the {SCENARIOS[scenario]['en']} conversation. "
                       f"Topic of this round: {goal}.",
        })
    return stages


def _clean_stages(raw, scenario: str, rounds: int) -> list[dict] | None:
    if not isinstance(raw, list) or not raw:
        return None
    fallback = _template_stages(scenario, rounds)
    stages = []
    for i in range(rounds):
        item = raw[i] if i < len(raw) and isinstance(raw[i], dict) else fallback[i]
        patterns = item.get("target_patterns") or []
        if not isinstance(patterns, list):
            patterns = [str(patterns)]
        stages.append({
            "round": i + 1,
            "goal_zh": str(item.get("goal_zh") or fallback[i]["goal_zh"]),
            "target_patterns": [str(p) for p in patterns][:3],
            "ai_task": str(item.get("ai_task") or fallback[i]["ai_task"]),
        })
    return stages


def _new_plan(llm, level: str, scenario: str, rounds: int) -> dict:
    stages, source = None, "llm"
    try:
        prompt = PLAN_PROMPT.format(
            rounds=rounds, level_en=LEVELS[level]["en"], scenario_en=SCENARIOS[scenario]["en"],
            role=SCENARIOS[scenario]["role"], stages="; ".join(SCENARIOS[scenario]["stages"]))
        data = chat_json(llm, [{"role": "user", "content": prompt}], temperature=0.5)
        stages = _clean_stages((data or {}).get("stages"), scenario, rounds)
    except Exception:  # noqa: BLE001 - 計畫失敗不能讓整個練習無法開始
        stages = None
    if stages is None:
        stages, source = _template_stages(scenario, rounds), "template"
    for s in stages:
        s["extra_focus"] = []
    return {
        "level": level,
        "scenario": scenario,
        "total_rounds": rounds,
        "current_round": 1,
        "stages": stages,
        "focus_areas": [],
        "error_counts": {},
        "adjustments": [],
        "source": source,
    }


def create_learning_plan(llm, level: str, scenario: str, rounds: int = 5,
                         plan: dict | None = None, analysis: dict | None = None) -> dict:
    """制定或更新練習計畫。

    - ``plan`` 為 None：由 Planning Agent（LLM）產生新計畫，失敗時用內建模板。
    - 傳入 ``plan`` 與 ``analysis``：依 Reflection 結果更新錯誤統計、
      調整下一輪的練習重點，回傳新的 plan（不修改原物件）。
    """
    if plan is None:
        return _new_plan(llm, level, scenario, rounds)

    plan = copy.deepcopy(plan)
    analysis = analysis or {}
    finished_round = plan["current_round"]

    # 1) 累計錯誤類型
    counts = Counter(plan.get("error_counts", {}))
    for err in analysis.get("errors", []):
        counts[err["type"]] += 1
    plan["error_counts"] = dict(counts)

    # 2) 找出最常犯的錯誤（出現 2 次以上，或本輪剛犯的）當作重點
    this_round = [e["type"] for e in analysis.get("errors", [])]
    ranked = [t for t, c in counts.most_common() if t != "other"]
    focus = [t for t in ranked if counts[t] >= 2] or [t for t in ranked if t in this_round]
    plan["focus_areas"] = focus[:3]

    # 3) 調整下一輪
    plan["current_round"] = finished_round + 1
    if plan["current_round"] <= plan["total_rounds"]:
        nxt = plan["stages"][plan["current_round"] - 1]
        extra = [f"多練習「{ERROR_TYPES.get(t, t)}」" for t in plan["focus_areas"]]
        if analysis.get("next_focus_zh"):
            extra.append(analysis["next_focus_zh"])
        if analysis.get("on_topic") is False:
            extra.append("上一輪答非所問：先用更簡單的方式重新問一次")
        nxt["extra_focus"] = extra
        if extra:
            plan["adjustments"].append({
                "after_round": finished_round,
                "reason_zh": analysis.get("plan_adjustment_zh")
                or ("本輪錯誤：" + "、".join(ERROR_TYPES.get(t, t) for t in this_round)
                    if this_round else "本輪表現良好"),
                "change_zh": "；".join(extra),
            })
    return plan


def current_stage(plan: dict) -> dict | None:
    idx = plan["current_round"] - 1
    return plan["stages"][idx] if 0 <= idx < len(plan["stages"]) else None

"""產生 AI 的英文回覆（依對話歷史與練習計畫）。"""
from __future__ import annotations

from .config import LEVELS, SCENARIOS
from .llm import chat_json, parse_json

DIALOGUE_SYSTEM = """You are an English speaking partner for a Taiwanese learner.
Role-play: you are {role}. Scenario: {scenario_en}.
Learner level: {level_en}. {style}

Rules:
- Stay in character and keep the conversation realistic.
- Reply in 1-3 short sentences, then ask exactly ONE question (unless told to close).
- If the learner made a mistake, naturally repeat the correct form in your reply
  (a "recast"), without lecturing; corrections are shown separately.
- Never use Chinese in "reply".
Return ONLY a JSON object:
{{"reply": "your English reply", "hint_zh": "給學習者的繁體中文提示：可以怎麼回答，附一個英文開頭範例"}}"""


def _round_instruction(plan: dict, closing: bool) -> str:
    if closing:
        return ("This is the end of the practice. React briefly to the learner's last answer, "
                "thank them warmly and close the conversation in character. Do NOT ask a question. "
                "Set hint_zh to an empty string.")
    r = plan["current_round"]
    stage = plan["stages"][r - 1]
    lines = [f"Now start round {r} of {plan['total_rounds']}.",
             f"Round goal (in Chinese): {stage['goal_zh']}",
             f"What you should do: {stage['ai_task']}"]
    if stage.get("target_patterns"):
        lines.append("Try to elicit these patterns: " + " | ".join(stage["target_patterns"]))
    if stage.get("extra_focus"):
        lines.append("Adjusted focus from the coach (Chinese), design your question so the learner "
                     "must practise it: " + "；".join(stage["extra_focus"]))
    if r == 1:
        lines.append("This is the first message: greet the learner in character, then ask.")
    return "\n".join(lines)


def generate_response(llm, plan: dict, history: list[dict], closing: bool = False) -> dict:
    """回傳 ``{"reply": 英文回覆, "hint_zh": 中文提示}``。"""
    level, scenario = plan["level"], plan["scenario"]
    system = DIALOGUE_SYSTEM.format(
        role=SCENARIOS[scenario]["role"], scenario_en=SCENARIOS[scenario]["en"],
        level_en=LEVELS[level]["en"], style=LEVELS[level]["style"])
    messages = [{"role": "system", "content": system}]
    messages += [{"role": m["role"], "content": m["content"]} for m in history[-12:]]
    messages.append({"role": "system", "content": _round_instruction(plan, closing)})

    data = None
    try:
        data = chat_json(llm, messages, temperature=0.7)
    except Exception:  # noqa: BLE001
        data = None
    reply = str((data or {}).get("reply") or "").strip()
    if not reply:
        # 退而求其次：一般文字模式
        try:
            text = llm.chat(messages[:-1] + [{"role": "system", "content":
                            _round_instruction(plan, closing) + "\nReply with plain English text only."}])
            parsed = parse_json(text)
            reply = str(parsed.get("reply")) if parsed and parsed.get("reply") else text.strip()
        except Exception:  # noqa: BLE001
            reply = ("Thank you for practising with me today. Goodbye!" if closing
                     else "Sorry, could you tell me a little more about that?")
    hint = "" if closing else str((data or {}).get("hint_zh") or "")
    return {"reply": reply, "hint_zh": hint}

"""speaking_agent：串接 STT → Reflection → 更新計畫 → LLM 回覆 → TTS。"""
from __future__ import annotations

import json
import os
import tempfile
import time
from datetime import datetime

from .config import DEFAULT_ROUNDS, LEVELS, SCENARIOS
from .dialogue import generate_response
from .planning import create_learning_plan
from .reflection import analyze_english
from .report import generate_learning_report
from .speech import SpeechError, speech_to_text, text_to_speech


class CoachTools:
    """把外部工具集中在一起，方便測試時替換成假的版本。"""

    def __init__(self, llm, stt_client=None, tts_func=text_to_speech, stt_func=speech_to_text):
        self.llm = llm
        self.stt_client = stt_client
        self.tts = tts_func
        self.stt = stt_func


def _timed(timings: dict, name: str, func, *args, **kwargs):
    t0 = time.perf_counter()
    try:
        return func(*args, **kwargs)
    finally:
        timings[name] = round(time.perf_counter() - t0, 2)


def start_session(tools: CoachTools, level: str, scenario: str,
                  rounds: int = DEFAULT_ROUNDS) -> dict:
    """建立練習：Planning Agent 制定計畫，AI 說出第一句話。"""
    if level not in LEVELS:
        raise ValueError(f"未知的程度：{level}")
    if scenario not in SCENARIOS:
        raise ValueError(f"未知的情境：{scenario}")
    timings: dict = {}
    plan = _timed(timings, "planning", create_learning_plan, tools.llm, level, scenario, int(rounds))
    first = _timed(timings, "llm_reply", generate_response, tools.llm, plan, [])
    audio = _timed(timings, "tts", tools.tts, first["reply"], level)
    return {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "scenario": scenario,
        "rounds": int(rounds),
        "plan": plan,
        "initial_plan": json.loads(json.dumps(plan)),
        "history": [{"role": "assistant", "content": first["reply"]}],
        "turns": [],
        "pending_question": first["reply"],
        "pending_hint": first["hint_zh"],
        "pending_audio": audio,
        "start_timings": timings,
        "finished": False,
        "report": None,
    }


def speaking_agent(tools: CoachTools, session: dict, audio_path: str | None = None,
                   text: str | None = None) -> dict:
    """處理一輪對話，回傳這一輪的紀錄（並更新 session）。

    執行順序：STT → Reflection → 更新計畫 → LLM 回覆 → TTS。
    輸入錯誤（沒錄到音等）會回傳 ``{"error": 訊息}``，不消耗回合。
    """
    if session.get("finished"):
        return {"error": "這次練習已經結束，請重新開始新的練習。"}
    timings: dict = {}

    # 1) STT（麥克風優先，文字輸入為備用）
    if audio_path:
        try:
            answer = _timed(timings, "stt", tools.stt, tools.stt_client, audio_path)
        except SpeechError as e:
            return {"error": str(e)}
        except Exception as e:  # noqa: BLE001 - API 錯誤
            return {"error": f"語音辨識失敗（{e}），請再試一次或改用文字輸入。"}
        mode = "voice"
    elif text and text.strip():
        answer, mode = text.strip(), "text"
    else:
        return {"error": "請先錄音或輸入文字再送出。"}

    plan = session["plan"]
    round_no = plan["current_round"]
    question = session["pending_question"]

    # 2) Reflection
    analysis = _timed(timings, "reflection", analyze_english, tools.llm, answer, question, plan)
    # 3) 更新計畫
    new_plan = _timed(timings, "plan_update", create_learning_plan, tools.llm,
                      plan["level"], plan["scenario"], plan["total_rounds"], plan=plan,
                      analysis=analysis)
    session["plan"] = new_plan
    session["history"].append({"role": "user", "content": answer})
    finished = new_plan["current_round"] > new_plan["total_rounds"]

    # 4) LLM 回覆
    resp = _timed(timings, "llm_reply", generate_response, tools.llm, new_plan,
                  session["history"], closing=finished)
    session["history"].append({"role": "assistant", "content": resp["reply"]})
    # 5) TTS
    audio = _timed(timings, "tts", tools.tts, resp["reply"], plan["level"])

    turn = {
        "round": round_no,
        "question": question,
        "input_mode": mode,
        "transcript": answer,
        "analysis": analysis,
        "plan_focus_after": new_plan["focus_areas"],
        "ai_reply": resp["reply"],
        "hint_zh": resp["hint_zh"],
        "ai_audio": audio,
        "timings": timings,
    }
    session["turns"].append(turn)
    session["pending_question"] = resp["reply"]
    session["pending_hint"] = resp["hint_zh"]
    session["pending_audio"] = audio
    if finished:
        finish_session(tools, session)
    return turn


def finish_session(tools: CoachTools, session: dict) -> dict:
    """結束練習（含提早結束），產生學習報告。"""
    session["finished"] = True
    if session.get("report") is None:
        session["report"] = generate_learning_report(tools.llm, session)
    return session["report"]


def save_session_json(session: dict, out_dir: str | None = None) -> str:
    """把整個練習紀錄存成 JSON，回傳檔案路徑。"""
    out_dir = out_dir or os.path.join(tempfile.gettempdir(), "speaking_coach_logs")
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(out_dir, f"speaking_session_{stamp}.json")
    data = {k: v for k, v in session.items() if k not in ("pending_audio",)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path

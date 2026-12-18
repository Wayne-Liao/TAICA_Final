"""離線測試：用假的 LLM / STT / TTS 跑完整流程（不需要 API key）。"""
import json
import os

import pytest

from speaking_coach import agent, render
from speaking_coach.agent import CoachTools
from speaking_coach.config import LEVELS, SCENARIOS
from speaking_coach.llm import parse_json
from speaking_coach.speech import SpeechError

PLAN = {"stages": [{"round": i + 1, "goal_zh": f"目標{i + 1}", "target_patterns": ["I'd like ..."],
                    "ai_task": "Ask something"} for i in range(8)]}
REFLECT_BAD = {"is_correct": False, "corrected_sentence": "I went there yesterday.",
               "errors": [{"type": "tense", "original": "go", "correction": "went",
                           "explanation_zh": "昨天要用過去式"},
                          {"type": "Weird-Type", "original": "x", "correction": "y"}],
               "on_topic": True, "scores": {"grammar": 2, "vocabulary": "4", "naturalness": 9},
               "feedback_zh": "不錯", "next_focus_zh": "練習過去式", "plan_adjustment_zh": "常錯時態"}
REPORT = {"summary_zh": "整體不錯", "strengths_zh": ["勇於開口"], "weaknesses_zh": ["時態"],
          "useful_expressions": ["I'd like a coffee."], "next_practice_zh": "再練一次"}


class FakeLLM:
    def __init__(self, broken=False):
        self.broken = broken
        self.calls = []

    def chat(self, messages, json_mode=False, temperature=0.6):
        text = " ".join(m["content"] for m in messages)
        self.calls.append(text[:60])
        if self.broken:
            return "sorry I cannot do JSON"
        if "Planning Agent" in text:
            return "```json\n" + json.dumps(PLAN) + "\n```"
        if "Reflection Agent" in text:
            return json.dumps(REFLECT_BAD)
        if "learning report" in text:
            return json.dumps(REPORT, ensure_ascii=False)
        return json.dumps({"reply": "Hi! What would you like to order?", "hint_zh": "可以說 I'd like ..."})


def fake_stt(client, path):
    if path == "silent.wav":
        raise SpeechError("沒有辨識到英文語音")
    return "I go there yesterday"


def make_tools(broken=False):
    return CoachTools(llm=FakeLLM(broken), stt_client=None,
                      tts_func=lambda text, level: "/tmp/fake.mp3", stt_func=fake_stt)


def test_parse_json_variants():
    assert parse_json('{"a": 1}') == {"a": 1}
    assert parse_json('Sure! ```json\n{"a": 1,}\n``` done') == {"a": 1}
    assert parse_json("blah {\"a\": [1,2,]} blah") == {"a": [1, 2]}
    assert parse_json("no json") is None


@pytest.mark.parametrize("level", list(LEVELS))
@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_full_session_all_levels_scenarios(level, scenario):
    tools = make_tools()
    s = agent.start_session(tools, level, scenario, 5)
    assert s["plan"]["source"] == "llm" and len(s["plan"]["stages"]) == 5
    for i in range(5):
        turn = agent.speaking_agent(tools, s, audio_path="a.wav" if i % 2 == 0 else None,
                                    text=None if i % 2 == 0 else "I go there yesterday")
        assert "error" not in turn
    assert s["finished"] and s["report"]["summary_zh"] == "整體不錯"
    stats = s["report"]["stats"]
    assert stats["rounds_completed"] == 5 and stats["voice_rounds"] == 3 and stats["text_rounds"] == 2
    assert stats["error_counts"]["tense"] == 5
    # 計畫依錯誤調整
    assert s["plan"]["focus_areas"][0] == "tense"
    assert any("時態" in x for x in s["plan"]["stages"][2]["extra_focus"])
    # 已結束不能再送
    assert "error" in agent.speaking_agent(tools, s, text="hello")
    # 介面渲染不出錯
    for fn in (render.chat_messages, render.corrections_md, render.plan_md, render.report_md):
        assert fn(s)


def test_normalization_of_bad_fields():
    tools = make_tools()
    s = agent.start_session(tools, "中級", "日常聊天", 3)
    turn = agent.speaking_agent(tools, s, text="I go there yesterday")
    a = turn["analysis"]
    assert [e["type"] for e in a["errors"]] == ["tense", "other"]
    assert a["scores"] == {"grammar": 2, "vocabulary": 4, "naturalness": 5, "relevance": 3}


def test_input_errors_do_not_consume_round():
    tools = make_tools()
    s = agent.start_session(tools, "初級", "餐廳點餐", 5)
    assert "error" in agent.speaking_agent(tools, s, audio_path="silent.wav")
    assert "error" in agent.speaking_agent(tools, s, text="   ")
    assert s["plan"]["current_round"] == 1 and not s["turns"]


def test_early_end_and_json_log(tmp_path):
    tools = make_tools()
    s = agent.start_session(tools, "高級", "英文面試", 5)
    agent.speaking_agent(tools, s, text="I have three year experience")
    agent.finish_session(tools, s)
    assert s["finished"] and s["report"]["stats"]["rounds_completed"] == 1
    path = agent.save_session_json(s, str(tmp_path))
    data = json.load(open(path, encoding="utf-8"))
    assert data["turns"][0]["transcript"] == "I have three year experience"


def test_early_end_without_answers():
    tools = make_tools()
    s = agent.start_session(tools, "初級", "出國旅遊", 5)
    report = agent.finish_session(tools, s)
    assert report["stats"]["rounds_completed"] == 0
    assert render.report_md(s)


def test_broken_llm_falls_back():
    """LLM 一直回傳非 JSON：計畫用模板、對話仍可進行。"""
    tools = make_tools(broken=True)
    s = agent.start_session(tools, "初級", "餐廳點餐", 3)
    assert s["plan"]["source"] == "template"
    assert s["pending_question"]
    turn = agent.speaking_agent(tools, s, text="I want a burger")
    assert turn["analysis"]["ok"] is False
    assert s["plan"]["current_round"] == 2


def test_gradio_app_builds():
    from speaking_coach.app import build_app
    assert build_app(make_tools()) is not None

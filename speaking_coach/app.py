"""Gradio 網頁介面。"""
from __future__ import annotations

import os

import gradio as gr

from . import render
from .agent import CoachTools, finish_session, save_session_json, speaking_agent, start_session
from .config import DEFAULT_ROUNDS, LEVELS, SCENARIOS
from .llm import GroqLLM

INTRO = """# 🗣️ 智慧英文口說教練
選擇程度與情境後按「開始練習」。聽 AI 的問題，用 **麥克風錄音** 回答（也可以打字），按「送出回答」。
每一輪會即時顯示文法／用字修正，練習計畫也會依你的錯誤調整；結束後產生學習總結。"""


def make_tools(api_key: str | None = None) -> CoachTools:
    from groq import Groq

    key = api_key or os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("找不到 GROQ_API_KEY，請先在 notebook 設定 API key。")
    client = Groq(api_key=key)
    return CoachTools(llm=GroqLLM(client), stt_client=client)


def _hint_md(session):
    if not session or session.get("finished") or not session.get("pending_hint"):
        return ""
    return f"💡 **提示**：{session['pending_hint']}"


def _status(session):
    if not session:
        return "尚未開始"
    p = session["plan"]
    if session.get("finished"):
        return f"✅ 練習結束，共完成 {len(session['turns'])} 輪，請看右邊「學習報告」。"
    return f"第 **{p['current_round']} / {p['total_rounds']}** 輪　｜　{p['level']}・{p['scenario']}"


def _outputs(session, audio=None, log_file=None):
    return (session, render.chat_messages(session), audio, _hint_md(session),
            render.corrections_md(session), render.plan_md(session), render.report_md(session),
            log_file, _status(session))


def build_app(tools: CoachTools) -> gr.Blocks:
    with gr.Blocks(title="智慧英文口說教練") as demo:
        state = gr.State(None)
        gr.Markdown(INTRO)
        with gr.Row():
            with gr.Column(scale=3):
                with gr.Row():
                    level = gr.Radio(list(LEVELS), value="初級", label="英文程度")
                    scenario = gr.Radio(list(SCENARIOS), value="餐廳點餐", label="練習情境")
                with gr.Row():
                    rounds = gr.Slider(3, 8, value=DEFAULT_ROUNDS, step=1, label="回合數")
                    start_btn = gr.Button("▶️ 開始練習", variant="primary")
                status = gr.Markdown("尚未開始")
                chatbot = gr.Chatbot(label="英文對話紀錄", height=380)
                ai_audio = gr.Audio(label="🔊 AI 語音回覆", autoplay=True, interactive=False,
                                    type="filepath")
                hint = gr.Markdown()
                mic = gr.Audio(sources=["microphone"], type="filepath", label="🎤 錄音回答（主要）")
                text = gr.Textbox(label="⌨️ 文字回答（備用：沒有麥克風或辨識不準時使用）",
                                  placeholder="Type your answer in English...")
                with gr.Row():
                    submit_btn = gr.Button("📨 送出回答", variant="primary")
                    end_btn = gr.Button("⏹️ 結束練習")
            with gr.Column(scale=2):
                with gr.Tab("✏️ 本輪修正"):
                    corrections = gr.Markdown(render.corrections_md(None))
                with gr.Tab("🗺️ 學習計畫"):
                    plan_view = gr.Markdown(render.plan_md(None))
                with gr.Tab("📊 學習報告"):
                    report_view = gr.Markdown(render.report_md(None))
                    log_file = gr.File(label="下載完整紀錄（JSON）")

        outputs = [state, chatbot, ai_audio, hint, corrections, plan_view, report_view,
                   log_file, status]

        def on_start(lv, sc, n):
            try:
                session = start_session(tools, lv, sc, int(n))
            except Exception as e:  # noqa: BLE001
                raise gr.Error(f"無法開始練習：{e}")
            return _outputs(session, session["pending_audio"])

        def on_submit(session, audio_path, txt):
            if not session:
                raise gr.Error("請先按「開始練習」。")
            if session.get("finished"):
                gr.Info("這次練習已結束，可以調整設定後重新開始。")
                return (*_outputs(session), None, "")
            result = speaking_agent(tools, session, audio_path=audio_path, text=txt)
            if "error" in result:
                gr.Warning(result["error"])
                return (*_outputs(session), audio_path, txt)
            log = save_session_json(session) if session.get("finished") else None
            return (*_outputs(session, result["ai_audio"], log), None, "")

        def on_end(session):
            if not session:
                raise gr.Error("還沒開始練習。")
            finish_session(tools, session)
            return _outputs(session, None, save_session_json(session))

        start_btn.click(on_start, [level, scenario, rounds], outputs)
        submit_btn.click(on_submit, [state, mic, text], outputs + [mic, text])
        text.submit(on_submit, [state, mic, text], outputs + [mic, text])
        end_btn.click(on_end, [state], outputs)
    return demo


def launch(api_key: str | None = None, share: bool = True, debug: bool = False, tools=None):
    tools = tools or make_tools(api_key)
    demo = build_app(tools)
    demo.launch(share=share, debug=debug, theme=gr.themes.Soft())
    return demo

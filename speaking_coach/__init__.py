"""智慧英文口說教練（Smart English Speaking Coach）。"""
from .agent import (CoachTools, finish_session, save_session_json, speaking_agent,
                    start_session)
from .dialogue import generate_response
from .planning import create_learning_plan
from .reflection import analyze_english
from .report import generate_learning_report
from .speech import speech_to_text, text_to_speech

__all__ = [
    "CoachTools", "start_session", "speaking_agent", "finish_session", "save_session_json",
    "create_learning_plan", "speech_to_text", "analyze_english", "generate_response",
    "text_to_speech", "generate_learning_report",
]

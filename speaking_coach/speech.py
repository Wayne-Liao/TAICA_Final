"""語音工具：STT（Groq Whisper）與 TTS（gTTS）。"""
from __future__ import annotations

import os
import tempfile
import uuid

from .config import LEVELS, STT_MODEL

MAX_AUDIO_BYTES = 24 * 1024 * 1024  # Groq 免費方案上限 25MB


class SpeechError(RuntimeError):
    pass


def speech_to_text(client, audio_path: str, model: str = STT_MODEL) -> str:
    """把錄音檔送到 Groq Whisper，回傳英文逐字稿。

    使用 ``language="en"`` 固定英文，避免把口音較重的英文辨識成中文。
    """
    if not audio_path or not os.path.exists(audio_path):
        raise SpeechError("找不到錄音檔，請重新錄音。")
    size = os.path.getsize(audio_path)
    if size < 1000:
        raise SpeechError("錄音太短，請重新錄音。")
    if size > MAX_AUDIO_BYTES:
        raise SpeechError("錄音檔太大（超過 25MB），請錄短一點。")
    with open(audio_path, "rb") as f:
        result = client.audio.transcriptions.create(
            file=(os.path.basename(audio_path), f.read()),
            model=model,
            language="en",
            temperature=0.0,
            # 提示 Whisper 保留學習者原本的說法，不要自動修正文法
            prompt="Transcribe exactly what the English learner says, including grammar mistakes.",
        )
    text = (getattr(result, "text", None) or "").strip()
    if not text:
        raise SpeechError("沒有辨識到英文語音，請靠近麥克風再說一次，或改用文字輸入。")
    return text


def text_to_speech(text: str, level: str = "中級", out_dir: str | None = None) -> str | None:
    """用 gTTS 把英文轉成 mp3，回傳檔案路徑；失敗回傳 None（不中斷對話）。"""
    if not text or not text.strip():
        return None
    try:
        from gtts import gTTS

        out_dir = out_dir or os.path.join(tempfile.gettempdir(), "speaking_coach_audio")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"ai_{uuid.uuid4().hex[:8]}.mp3")
        gTTS(text=text, lang="en", tld="com", slow=LEVELS.get(level, {}).get("tts_slow", False)).save(path)
        return path
    except Exception:  # noqa: BLE001 - 沒有語音仍可看文字
        return None

"""Groq LLM 呼叫封裝：重試、備用模型、穩健的 JSON 解析。"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from .config import LLM_MODELS


class LLMError(RuntimeError):
    """LLM 呼叫失敗（重試與備用模型都失敗）。"""


class GroqLLM:
    """包裝 Groq chat completions。

    測試時可以換成任何有 ``chat(messages, json_mode=False) -> str`` 方法的物件。
    """

    def __init__(self, client, models: list[str] | None = None, retries: int = 2):
        self.client = client
        self.models = models or list(LLM_MODELS)
        self.retries = retries
        self.last_model: str | None = None

    def _create(self, model: str, messages: list[dict], json_mode: bool, temperature: float):
        kwargs: dict[str, Any] = dict(model=model, messages=messages, temperature=temperature,
                                      max_completion_tokens=1500)
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if model.startswith("openai/gpt-oss"):
            # gpt-oss 是推理模型，設低推理量讓回應快一點
            kwargs["reasoning_effort"] = "low"
        return self.client.chat.completions.create(**kwargs)

    def chat(self, messages: list[dict], json_mode: bool = False, temperature: float = 0.6) -> str:
        last_err: Exception | None = None
        for model in self.models:
            for attempt in range(self.retries):
                try:
                    resp = self._create(model, messages, json_mode, temperature)
                    text = (resp.choices[0].message.content or "").strip()
                    if text:
                        self.last_model = model
                        return text
                    last_err = LLMError("模型回傳空白內容")
                except Exception as e:  # noqa: BLE001 - 任何 API 錯誤都重試
                    last_err = e
                    # JSON 模式驗證失敗時，改用一般模式再試（之後自己解析）
                    if json_mode and "json" in str(e).lower():
                        json_mode = False
                    time.sleep(1.5 * (attempt + 1))
        raise LLMError(f"LLM 呼叫失敗：{last_err}")


def parse_json(text: str) -> dict | None:
    """從模型輸出中盡量取出 JSON 物件，失敗回傳 None。"""
    if not text:
        return None
    s = text.strip()
    # 去掉 ```json ... ``` 外框
    fence = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    if fence:
        s = fence.group(1).strip()
    candidates = [s]
    start, end = s.find("{"), s.rfind("}")
    if start != -1 and end > start:
        candidates.append(s[start:end + 1])
    for c in candidates:
        for variant in (c, re.sub(r",\s*([}\]])", r"\1", c)):  # 修正多餘逗號
            try:
                data = json.loads(variant)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                continue
    return None


def chat_json(llm, messages: list[dict], temperature: float = 0.3) -> dict | None:
    """呼叫 LLM 並解析 JSON；解析失敗會再要求模型修正一次。"""
    text = llm.chat(messages, json_mode=True, temperature=temperature)
    data = parse_json(text)
    if data is not None:
        return data
    retry = messages + [
        {"role": "assistant", "content": text},
        {"role": "user", "content": "Your previous output was not valid JSON. "
                                    "Return ONLY the JSON object, nothing else."},
    ]
    return parse_json(llm.chat(retry, json_mode=True, temperature=0.0))

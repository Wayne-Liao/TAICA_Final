# 🗣️ 智慧英文口說教練（Smart English Speaking Coach）

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Wayne-Liao/TAICA_Final/blob/main/SpeakingCoach.ipynb)

嘉義大學 資工碩二 廖俊瑋（1140339）｜TAICA 期末專案

使用者選擇英文程度與練習情境，透過麥克風和 AI 進行英文情境對話。AI 會先規劃練習內容，
每一輪分析使用者的文法與用字、給出修正句與繁體中文說明，並依錯誤調整下一輪的練習重點，
最後產出學習總結。

## 如何執行（Google Colab）
1. 點上方 **Open in Colab**
2. 到 <https://console.groq.com/keys> 免費申請 Groq API Key，放進 Colab 左側 🔑 Secrets（名稱 `GROQ_API_KEY`），或執行時貼上
3. 依序執行 notebook 的 1 → 2 →（3）→ 4，點 `https://xxxx.gradio.live` 連結開始練習

## 功能
| 項目 | 內容 |
|---|---|
| 英文程度 | 初級、中級、高級（影響 AI 用字難度、句子長度、語音速度） |
| 練習情境 | 日常聊天、餐廳點餐、出國旅遊、英文面試 |
| 回答方式 | 麥克風錄音（主要）、文字輸入（備用） |
| 回合數 | 預設 5 輪（3–8 可調），可隨時「結束練習」 |
| 即時回饋 | 每輪的修正句、更自然的說法、錯誤類型表格、四項分數（文法/用字/自然度/切題） |
| 學習計畫 | 每輪目標與目標句型；依錯誤統計自動加上「依表現調整的重點」並記錄調整原因 |
| 學習報告 | 統計（平均分數、錯誤類型次數）＋ AI 總結、優缺點、推薦句子、下次練習建議 |
| 紀錄下載 | 整個練習的 JSON（對話、辨識結果、分析、計畫變化） |

## 系統流程
```
開始：Planning Agent 制定 N 輪計畫 → AI 開場問題 → TTS
每一輪：STT（Whisper）→ Reflection（分析＋建議）→ 更新計畫 → LLM 回覆 → TTS（gTTS）
結束：generate_learning_report() 產生學習總結
```

## 使用技術
| 用途 | 工具 |
|---|---|
| LLM（Planning / Reflection / 對話 / 報告） | Groq API：`openai/gpt-oss-120b`（失敗時自動改用 `openai/gpt-oss-20b`） |
| 語音辨識 STT | Groq API：`whisper-large-v3` |
| 語音合成 TTS | gTTS |
| 介面 | Gradio 6 |
| 紀錄 | Python dict / JSON |

## 程式結構
```
SpeakingCoach.ipynb          Colab 入口：下載程式、設定 key、工具測試、啟動網頁
speaking_coach/
  config.py                  程度、情境、錯誤類型、模型名稱
  llm.py                     Groq 呼叫（重試、備用模型）與穩健 JSON 解析
  planning.py                create_learning_plan()：制定計畫／依錯誤紀錄更新
  speech.py                  speech_to_text()、text_to_speech()
  reflection.py              analyze_english()：文法與用字分析，回傳修正與錯誤類型
  dialogue.py                generate_response()：依對話歷史與計畫產生英文回覆
  report.py                  generate_learning_report()：學習總結與改善建議
  agent.py                   speaking_agent()：串接每輪流程
  render.py / app.py         Gradio 介面
tests/test_coach.py          離線測試（假的 LLM/STT/TTS，不需 API key）
docs/test_checklist.md       實機測試清單（不同程度、情境、語音/文字）
```

## 設計取捨
- **Reflection 與計畫建議合併成一次 LLM 呼叫**：每輪 API 呼叫從 4 次降到 2 次（分析、回覆），等待時間較短，也比較不會碰到免費方案的速率限制。
- **錯誤類型使用固定清單**：模型只能從 11 種類型中選，才能統計次數，讓計畫調整有依據。
- **計畫更新由程式決定**：LLM 提供建議，但「哪些錯誤變成重點」用累計次數計算，結果穩定、可解釋。
- **所有 LLM 輸出都經過驗證與補值**：JSON 解析失敗會要求模型重寫，再失敗就用預設值，對話不會中斷。
- **用 Whisper API 而不是在 Colab 跑本機 Whisper**：不需要 GPU、速度快；但 Whisper 可能會自動「修正」學習者的文法錯誤，所以有在 prompt 要求逐字辨識，介面也提供文字輸入當備案。

## 離線測試
```bash
pip install -r requirements.txt pytest
python -m pytest -q tests
```

## 未來擴充
- RAG：以 FAISS 建立英文文法與常見錯誤知識庫，讓修正說明更有依據
- 發音評分、跨次練習的學習歷程

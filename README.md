# 🗣️ 智慧英文口說教練（Smart English Speaking Coach）

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Wayne-Liao/TAICA_Final/blob/main/speaking_coach.ipynb)

嘉義大學 資工碩二 廖俊瑋（1140339）｜TAICA 期末專案

使用者選擇英文程度與練習情境後，透過麥克風（或文字）和 AI 進行 5 輪英文情境對話。
Planning Agent 先排 5 輪場景大綱，Reflection Agent 每輪分析文法與用字並給分，Planning Agent 再依剛剛的對話與錯誤決定下一輪要練什麼，
結束後統一顯示每輪修正建議與學習總結。

所有程式碼都在 `speaking_coach.ipynb` 裡，可以在 Colab 獨立執行；這個 repo 只用來保存 notebook 並記錄每次修改的差異。

## 執行方式
1. 點上方 **Open in Colab**
2. 到 <https://console.groq.com/keys> 申請 Groq API Key，放進 Colab 左側 🔑 Secrets（名稱 `GROQ_API_KEY`）
3. 「執行階段 → 全部執行」，點最後一格的 `https://xxxx.gradio.live` 連結開始練習

## 流程
```
開始：Planning Agent 排好 5 輪場景大綱、決定第 1 輪 → AI 先開口（文字＋語音）
每輪：STT（Whisper）→ Reflection（分析＋給分）→ 更新計畫（看對話決定下一輪）→ LLM 回覆 → TTS（gTTS）
結束：每輪修正建議、學習總結、下載 JSON 紀錄與 Markdown 報告
```

## 功能
| 項目 | 內容 |
|---|---|
| 英文程度 | 初級、中級、高級 |
| 練習情境 | 日常聊天、餐廳點餐、出國旅遊、英文面試 |
| 回答方式 | 麥克風錄音（主要）、文字輸入（備用） |
| 練習中顯示 | 對話紀錄（含語音辨識結果）、AI 語音、練習計畫與本輪重點 |
| 每輪分數 | 文法 40＋用字 20＋自然度 20＋切題 20＝100 分 |
| 錯誤類型 | 時態、主謂一致、冠詞、介系詞、用字、句型、切題、其他 |
| 結束後顯示 | 每輪修正句、更自然的說法、錯誤說明（繁中）、分數、學習總結與下次練習建議 |
| 下載 | JSON 完整紀錄、Markdown 學習報告 |

## 使用技術
| 用途 | 工具 |
|---|---|
| LLM（對話、Planning、Reflection、總結） | Groq API `openai/gpt-oss-120b` |
| 語音辨識 STT | Groq API `whisper-large-v3` |
| 語音合成 TTS | gTTS（美式口音） |
| 介面 | Gradio |
| 紀錄 | Python dict / JSON |

## Notebook 結構
| 段落 | 內容 |
|---|---|
| 1. 安裝套件 | groq、gTTS、gradio |
| 2. 設定 | API Key、模型、程度、情境、錯誤類型、分數配分 |
| 3. 各函式 | `create_learning_plan()`、`speech_to_text()`、`text_to_speech()`、`analyze_english()`、`generate_response()`、`generate_learning_report()`、`speaking_agent()`、輸出與存檔 |
| 4. 離線測試 | 用假的 LLM/STT/TTS 跑 12 種程度×情境，不花 API 額度 |
| 5. 單獨測試各工具 | 實際呼叫 API，看每個 Agent 的輸出 |
| 6. Gradio 網頁 | 啟動練習介面 |

"""把 session 資料轉成介面上顯示的 Markdown。"""
from __future__ import annotations

from .config import ERROR_TYPES, SCORE_KEYS


def _stars(n: int) -> str:
    return "★" * n + "☆" * (5 - n)


def chat_messages(session: dict | None) -> list[dict]:
    if not session:
        return []
    msgs = []
    for t in session["turns"]:
        msgs.append({"role": "assistant", "content": t["question"]})
        icon = "🎤" if t["input_mode"] == "voice" else "⌨️"
        msgs.append({"role": "user", "content": f"{icon} {t['transcript']}"})
    msgs.append({"role": "assistant", "content": session["pending_question"]})
    return msgs


def analysis_md(turn: dict) -> str:
    a = turn["analysis"]
    mode = "語音辨識結果" if turn["input_mode"] == "voice" else "文字輸入"
    head = "✅ 很好！沒有明顯錯誤" if a["is_correct"] else f"✏️ 發現 {len(a['errors'])} 個可以改進的地方"
    lines = [f"### 第 {turn['round']} 輪　{head}",
             f"- **你說的（{mode}）**：{turn['transcript']}"]
    if not a["is_correct"]:
        lines.append(f"- **修正句**：{a['corrected_sentence']}")
    if a.get("better_expression"):
        lines.append(f"- **更自然的說法**：{a['better_expression']}")
    if a["errors"]:
        lines.append("")
        lines.append("| 類型 | 原本 | 修正 | 說明 |")
        lines.append("|---|---|---|---|")
        for e in a["errors"]:
            row = [e["type_zh"], e["original"], e["correction"], e["explanation_zh"]]
            lines.append("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in row) + " |")
    if a.get("ok"):
        lines.append("")
        lines.append("　".join(f"{SCORE_KEYS[k]} {_stars(v)}" for k, v in a["scores"].items()))
    if a.get("feedback_zh"):
        lines.append(f"\n💬 {a['feedback_zh']}")
    return "\n".join(lines)


def corrections_md(session: dict | None) -> str:
    if not session or not session["turns"]:
        return "_每一輪回答後，這裡會顯示文法與用字的修正建議。_"
    return "\n\n---\n\n".join(analysis_md(t) for t in reversed(session["turns"]))


def plan_md(session: dict | None) -> str:
    if not session:
        return "_按下「開始練習」後，Planning Agent 會在這裡產生練習計畫。_"
    p = session["plan"]
    src = "AI 規劃" if p.get("source") == "llm" else "內建模板（AI 規劃失敗時的備案）"
    lines = [f"**{p['level']}・{p['scenario']}**　共 {p['total_rounds']} 輪（計畫來源：{src}）", "",
             "| 輪 | 練習目標 | 目標句型 | 依表現調整的重點 |", "|---|---|---|---|"]
    for s in p["stages"]:
        r = s["round"]
        mark = "✅" if r < p["current_round"] else ("▶️" if r == p["current_round"] else "")
        pats = "<br>".join(s.get("target_patterns", [])) or "-"
        extra = "<br>".join(s.get("extra_focus", [])) or "-"
        lines.append(f"| {mark}{r} | {s['goal_zh']} | {pats} | {extra} |")
    if p["error_counts"]:
        lines += ["", "**累計錯誤**：" + "、".join(
            f"{ERROR_TYPES.get(k, k)} ×{v}" for k, v in sorted(p["error_counts"].items(),
                                                              key=lambda x: -x[1]))]
    if p["focus_areas"]:
        lines.append("**目前加強重點**：" + "、".join(ERROR_TYPES.get(k, k) for k in p["focus_areas"]))
    if p["adjustments"]:
        lines += ["", "**計畫調整紀錄**"]
        for adj in p["adjustments"]:
            lines.append(f"- 第 {adj['after_round']} 輪後：{adj['reason_zh']} → {adj['change_zh']}")
    return "\n".join(lines)


def report_md(session: dict | None) -> str:
    if not session or not session.get("report"):
        return "_完成所有回合或按「結束練習」後，這裡會顯示學習總結。_"
    r = session["report"]
    st = r["stats"]
    lines = ["## 📊 學習總結", "",
             f"完成 **{st['rounds_completed']}** 輪（語音 {st['voice_rounds']}、文字 {st['text_rounds']}），"
             f"完全正確 **{st['correct_rounds']}** 輪。", ""]
    if any(v is not None for v in st["avg_scores"].values()):
        lines.append("| 項目 | 平均分數 (1-5) |")
        lines.append("|---|---|")
        for k, v in st["avg_scores"].items():
            lines.append(f"| {SCORE_KEYS[k]} | {v if v is not None else '-'} |")
        lines.append("")
    if st["error_counts"]:
        lines.append("**錯誤類型統計**：" + "、".join(
            f"{ERROR_TYPES.get(k, k)} ×{v}" for k, v in st["error_counts"].items()))
        lines.append("")
    lines.append(r["summary_zh"])
    for title, key in (("👍 做得好的地方", "strengths_zh"), ("🔧 需要加強", "weaknesses_zh"),
                       ("📝 推薦記住的句子", "useful_expressions")):
        if r.get(key):
            lines += ["", f"### {title}"] + [f"- {x}" for x in r[key]]
    if r.get("next_practice_zh"):
        lines += ["", "### 🎯 下次練習建議", r["next_practice_zh"]]
    return "\n".join(lines)

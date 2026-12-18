"""全域設定：模型名稱、程度、情境、錯誤類型。"""

# ---- Groq 模型（免費方案可用） ----
# LLM：openai/gpt-oss-120b 為主，失敗時自動改用較小的 gpt-oss-20b
LLM_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
# STT：Groq 雲端的 Whisper large v3
STT_MODEL = "whisper-large-v3"

DEFAULT_ROUNDS = 5

# ---- 英文程度 ----
LEVELS = {
    "初級": {
        "en": "beginner (CEFR A1-A2)",
        "style": "Use very short, simple sentences (max 12 words each), common words, "
                 "present/past simple only. Speak slowly and clearly.",
        "tts_slow": True,
    },
    "中級": {
        "en": "intermediate (CEFR B1-B2)",
        "style": "Use natural everyday sentences of moderate length, some phrasal verbs "
                 "and common idioms.",
        "tts_slow": False,
    },
    "高級": {
        "en": "advanced (CEFR C1-C2)",
        "style": "Use natural, fluent, native-like English with richer vocabulary, "
                 "complex sentences and follow-up questions that require opinions.",
        "tts_slow": False,
    },
}

# ---- 練習情境 ----
# role：AI 扮演的角色；stages：計畫產生失敗時使用的預設練習階段
SCENARIOS = {
    "日常聊天": {
        "en": "casual daily conversation",
        "role": "a friendly new friend chatting with the learner",
        "stages": [
            "自我介紹與打招呼",
            "談論興趣與休閒活動",
            "描述昨天或上週末做的事（過去式）",
            "談論未來計畫（未來式）",
            "表達意見與感受",
        ],
    },
    "餐廳點餐": {
        "en": "ordering food at a restaurant",
        "role": "a waiter/waitress at a casual restaurant",
        "stages": [
            "入座與基本點餐句型（I'd like ...）",
            "回答店員問題（飲料、熟度、配餐）",
            "詢問推薦與餐點內容",
            "修改訂單或提出特殊需求",
            "詢問價格與結帳",
        ],
    },
    "出國旅遊": {
        "en": "travelling abroad (airport, hotel, asking directions)",
        "role": "a local staff member helping a traveller (airport, hotel, or street)",
        "stages": [
            "機場報到與回答入境問題",
            "飯店入住與詢問設施",
            "問路與交通工具",
            "購物與詢問價格",
            "處理突發狀況（遺失物品、改行程）",
        ],
    },
    "英文面試": {
        "en": "a job interview in English",
        "role": "a professional but friendly job interviewer",
        "stages": [
            "自我介紹（Tell me about yourself）",
            "說明學經歷與專案經驗",
            "優缺點與解決問題的例子",
            "為什麼想加入這家公司",
            "反問面試官問題",
        ],
    },
}

# ---- 固定的錯誤類型（Reflection 只能從這裡選，方便統計） ----
ERROR_TYPES = {
    "tense": "時態",
    "subject_verb_agreement": "主詞動詞一致",
    "article": "冠詞",
    "preposition": "介系詞",
    "plural": "單複數",
    "word_order": "詞序",
    "word_choice": "用字不當",
    "incomplete_sentence": "句子不完整",
    "unnatural": "表達不自然",
    "off_topic": "答非所問",
    "other": "其他",
}

SCORE_KEYS = {
    "grammar": "文法",
    "vocabulary": "用字",
    "naturalness": "自然度",
    "relevance": "切題",
}

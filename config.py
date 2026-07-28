"""
config.py — ไฟล์ตั้งค่าทั้งหมดของ Chatbot
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ==================== Gemini API ====================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# โมเดลที่ใช้: gemini-2.0-flash-lite (เร็ว ประหยัด เหมาะกับ chatbot)
GEMINI_MODEL = "gemini-3.5-flash-lite"

# ==================== Generation Config ====================
GENERATION_CONFIG = {
    "temperature": 0.3,        # ต่ำ = ตอบแม่น ไม่กุ (0=deterministic, 1=creative)
    "top_p": 0.85,
    "top_k": 40,
    "max_output_tokens": 1024,
}

# ==================== Cache Settings ====================
CACHE_TTL_SECONDS = 3600      # cache อยู่ 1 ชั่วโมง
CACHE_MAX_SIZE = 500          # เก็บ cache สูงสุด 500 entries

# ==================== Conversation Settings ====================
MAX_HISTORY_TURNS = 10        # จำบทสนทนาย้อนหลังกี่ turn
SESSION_TIMEOUT_SECONDS = 1800  # session หมดอายุใน 30 นาที ถ้าไม่มีการคุย

# ==================== Fuzzy Search Settings ====================
FUZZY_MATCH_THRESHOLD = 68    # similarity score ขั้นต่ำ (%) สำหรับ product match
                               # 68% ครอบคลุม typo ~30% ได้สบายๆ
FUZZY_MAX_RESULTS = 5         # ส่ง product ที่ match มากสุด 5 รายการเข้า prompt

# ==================== Product Catalog ====================
PRODUCT_CATALOG_PATH = "product_catalog.json"

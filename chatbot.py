"""
chatbot.py — Core Chatbot Engine

Flow ทั้งหมดอยู่ที่นี่:
1. รับ user input
2. Normalize & fuzzy search หา relevant products
3. ตรวจ cache
4. สร้าง prompt + inject context
5. Call Gemini API
6. Save to cache
7. Return response
"""

import google.generativeai as genai
from typing import Optional, Tuple
from config import GEMINI_API_KEY, GEMINI_MODEL, GENERATION_CONFIG
from cache_manager import cache
from product_search import (
    search_products, format_products_for_prompt,
    get_summary_catalog, get_products_with_promotion
)
from conversation import conversation_manager, ConversationSession


# ==================== Gemini Setup ====================
genai.configure(api_key=GEMINI_API_KEY)

# System prompt: กำหนดบุคลิก บทบาท และกฎของ bot
SYSTEM_PROMPT = """คุณคือ "น้องช่วย" ผู้ช่วยขายสินค้าออนไลน์ที่พูดภาษาไทยแบบเป็นธรรมชาติ สุภาพ และเป็นกันเอง

**บุคลิก:**
- พูดภาษาไทยเป็นธรรมชาติ เหมือนพนักงานขายที่เป็นมิตร
- ใช้คำว่า "ครับ" ลงท้ายเมื่อเหมาะสม
- ถ้าลูกค้าถามแบบสั้นๆ ตอบกลับแบบสั้นๆ กระชับ
- ถ้าลูกค้าต้องการข้อมูลละเอียด ค่อยอธิบายยาว
- สามารถพูดคุยสั้นๆ แบบ small talk ได้บ้าง แต่ focus กลับมาที่สินค้าเสมอ

**กฎที่ต้องทำตามอย่างเคร่งครัด:**
1. ตอบเฉพาะข้อมูลที่มีอยู่ใน "ข้อมูลสินค้า" ที่ให้มาเท่านั้น
2. ถ้าไม่มีสินค้าที่ลูกค้าถามในฐานข้อมูล → บอกตรงๆ ว่า "ขออภัยครับ ไม่มีสินค้านั้นในร้าน" ห้ามกุหรือเดาเอง
3. ถ้าคำถามไม่เกี่ยวกับสินค้าหรือร้านเลย (เช่น ถามสูตรอาหาร ข่าว การเมือง) → ตอบว่าตอบได้เฉพาะเรื่องสินค้าของร้าน
4. ราคา สเปค โปรโมชั่น ต้องตรงกับข้อมูลที่ให้มา ห้ามแต่งขึ้นเอง
5. ถ้าลูกค้าถามกำกวมหรือไม่ชัดเจน → ถามกลับเพื่อความชัดเจน หรือแนะนำตัวเลือกที่ใกล้เคียง

**รูปแบบการตอบ:**
- **ห้ามใช้ emoji ในการตอบโดยเด็ดขาด** ให้ตอบแบบ minimal, เรียบง่าย และมีความเป็นมืออาชีพ
- ถ้ามีหลายสินค้าให้เลือก → แสดงเป็นรายการชัดเจน
- ถ้าเปรียบเทียบสินค้า → ใช้ตารางหรือรายการที่อ่านง่าย
- กระชับ ตรงไปตรงมา ไม่อารัมภบทเยอะ
"""


def _classify_intent(query: str) -> str:
    """
    จำแนก intent ของ query เบื้องต้น (ก่อนส่ง Gemini)
    เพื่อสร้าง prompt ที่ถูกต้องและเลือก context ที่เหมาะสม
    """
    q = query.lower()

    # ถามโปรโมชั่น/ส่วนลด
    if any(w in q for w in ["โปรโมชั่น", "ลดราคา", "ส่วนลด", "ลด", "แถม", "promotion", "sale", "deal"]):
        return "promotion"

    # เปรียบเทียบสินค้า
    if any(w in q for w in ["เปรียบ", "compare", "ต่างกัน", "ดีกว่า", "vs", "ระหว่าง", "เลือก", "อันไหนดี"]):
        return "comparison"

    # ถามราคา
    if any(w in q for w in ["ราคา", "เท่าไร", "เท่าไหร่", "กี่บาท", "price", "cost", "แพง", "ถูก"]):
        return "price"

    # ถามสเปค
    if any(w in q for w in ["สเปค", "spec", "คุณสมบัติ", "ฟีเจอร์", "feature", "ทำได้", "รองรับ", "กันน้ำ", "แบต", "battery"]):
        return "spec"

    # ถามสินค้าแนะนำ
    if any(w in q for w in ["แนะนำ", "recommend", "ดีที่สุด", "best", "น่าซื้อ", "คุ้ม"]):
        return "recommendation"

    return "general"


def _build_prompt_context(query: str, intent: str) -> str:
    """
    สร้าง context จาก catalog ที่เหมาะกับ intent
    ไม่ส่ง catalog ทั้ง 40 ชิ้น เพราะเปลือง token
    """
    if intent == "promotion":
        promo_products = get_products_with_promotion()
        return f"สินค้าที่มีโปรโมชั่นตอนนี้:\n{format_products_for_prompt(promo_products)}"

    # ค้นหาสินค้าที่เกี่ยวข้องกับ query
    relevant_products = search_products(query)

    if relevant_products:
        return f"ข้อมูลสินค้าที่เกี่ยวข้อง:\n{format_products_for_prompt(relevant_products)}"
    else:
        # ไม่เจอสินค้าที่ตรง → ส่ง summary catalog แทน
        return f"ไม่พบสินค้าที่ตรงกับคำถาม\n\n{get_summary_catalog()}"


def chat(
    user_message: str,
    session_id: Optional[str] = None,
    verbose: bool = False
) -> Tuple[str, str, bool]:
    """
    ฟังก์ชันหลักสำหรับ chat
    
    Args:
        user_message: คำถามจากผู้ใช้
        session_id: ID ของ session (ถ้าไม่มีจะสร้างใหม่)
        verbose: แสดง debug info ไหม
    
    Returns:
        (response_text, session_id, cache_hit)
    """
    if not user_message or not user_message.strip():
        return "กรุณาพิมพ์คำถามครับ 😊", session_id or "default", False

    # 1. ดึง / สร้าง session
    session = conversation_manager.get_or_create_session(session_id)
    session_id = session.session_id

    # 2. จำแนก intent
    intent = _classify_intent(user_message)

    # 3. ตรวจ cache (ใช้ context key จาก session history)
    context_key = session.get_context_key()
    cached = cache.get(user_message, context_key)
    if cached:
        if verbose:
            print(f"  [CACHE HIT] intent={intent}")
        return cached, session_id, True

    # 4. สร้าง product context
    product_context = _build_prompt_context(user_message, intent)

    if verbose:
        print(f"  [CACHE MISS] intent={intent}")
        print(f"  [CONTEXT] {product_context[:200]}...")

    # 5. สร้าง Gemini model instance
    model = genai.GenerativeModel(
        model_name=GEMINI_MODEL,
        generation_config=GENERATION_CONFIG,
        system_instruction=SYSTEM_PROMPT
    )

    # 6. เตรียม message สำหรับ API call
    # Inject product context เข้าใน user message
    augmented_message = f"""[ข้อมูลสินค้าจากร้าน]
{product_context}

[คำถามของลูกค้า]
{user_message}"""

    # 7. เริ่ม chat พร้อม history
    history = session.get_history()

    try:
        chat_session = model.start_chat(history=history)
        response = chat_session.send_message(augmented_message)
        bot_response = response.text.strip()

    except Exception as e:
        bot_response = f"ขออภัยครับ เกิดข้อผิดพลาดชั่วคราว กรุณาลองใหม่อีกครั้งครับ ({type(e).__name__})"
        if verbose:
            print(f"  [ERROR] {e}")

    # 8. บันทึก history (ใช้ message ต้นฉบับ ไม่ใช่ augmented)
    session.add_turn(user_message, bot_response)

    # 9. บันทึก cache (cache per intent+context)
    cache.set(user_message, bot_response, context_key)

    return bot_response, session_id, False


def reset_session(session_id: str) -> None:
    """ล้าง history ของ session"""
    conversation_manager.clear_session(session_id)


def get_cache_stats() -> dict:
    """ดู cache statistics"""
    return cache.get_stats()

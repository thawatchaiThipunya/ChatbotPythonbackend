"""
test_chatbot.py — Automated Test Script

ทดสอบครอบคลุมทุกกรณี:
1. ถามตรงๆ (single turn)
2. ถามต่อเนื่อง (multi-turn / conversation)
3. พิมพ์ผิด 20-35%
4. ชื่อสินค้าใกล้เคียง / ไม่ตรงเป๊ะ
5. ถามนอกเรื่อง
6. ถามกำกวม
7. สินค้าที่ไม่มีในระบบ
8. เปรียบเทียบสินค้า
9. ถามโปรโมชั่น
10. ถามซ้ำ (test cache)
"""

import sys
import os
import time
import json
from datetime import datetime
from chatbot import chat, reset_session, get_cache_stats
from config import GEMINI_API_KEY

# ตรวจ API key
if not GEMINI_API_KEY:
    print("❌ ไม่พบ GEMINI_API_KEY — กรุณาสร้างไฟล์ .env ก่อน")
    sys.exit(1)


# ==================== Test Cases ====================
# format: (category, question, expected_behavior_note)
TEST_CASES = [
    # ─── กลุ่มที่ 1: ถามตรงๆ (Single Turn) ───────────────────────────────────
    ("single", "หูฟัง SoundWave Air ราคาเท่าไหร่ครับ",
     "ต้องตอบ 1,290 บาท"),

    ("single", "ChargeGo 20000mAh มีสเปคอะไรบ้าง",
     "ต้องตอบสเปค: 20000mAh, 22.5W, USB-C x2, USB-A x1"),

    ("single", "สมาร์ทวอทช์ PulseFit 2 มีอะไรแถมไหม",
     "ต้องตอบว่าแถมสายนาฬิกาสำรอง"),

    ("single", "ตอนนี้มีสินค้าที่มีโปรโมชั่นลดราคาบ้างไหม",
     "ต้องแสดง list สินค้าที่มีโปรโมชั่น"),

    # ─── กลุ่มที่ 2: พิมพ์ผิด 20-35% ────────────────────────────────────────
    ("typo", "soundwafe air ราคาเท่าไร",
     "soundwafe ≈ soundwave — ต้องจับได้ว่าถาม SoundWave Air"),

    ("typo", "หูฟัง saound wave ercpro ราคากีบาท",
     "saound wave ercpro ≈ SoundWave Air Pro — ต้องตอบ 1,990 บาท"),

    ("typo", "pulsefit2 กันนำได้ไหม",
     "pulsefit2+กันนำ ≈ PulseFit 2 กันน้ำ — ต้องตอบ 5ATM"),

    ("typo", "แบงแบ็ค 10000 ราคาเท่ารัย",
     "แบงแบ็ค ≈ พาวเวอร์แบงค์ — ต้องตอบ ChargeGo 10000mAh = 590 บาท"),

    ("typo", "อยากได้ keyborad ไม่มีสาย ราคาไม่แพง",
     "keyborad ≈ keyboard → แป้นพิมพ์ TypeMate K1"),

    # ─── กลุ่มที่ 3: ชื่อสินค้าไม่ตรงเป๊ะ / ใกล้เคียง ────────────────────────
    ("fuzzy_name", "มีหูฟังไร้สายที่ตัดเสียงรบกวนได้ไหม",
     "ต้องแนะนำ SoundWave Air Pro ที่มี ANC"),

    ("fuzzy_name", "อยากได้ลำโพงสำหรับปาร์ตี้ กลางแจ้ง",
     "ต้องแนะนำ BoomBox Max ไม่ใช่ BoomBox Mini"),

    ("fuzzy_name", "กล้อง webcam สำหรับ streaming คุณภาพสูง",
     "ต้องแนะนำ ClearView 4K"),

    ("fuzzy_name", "ต้องการหัวชาร์จที่ชาร์จโน้ตบุ๊กได้ด้วย",
     "ต้องแนะนำ PowerBlock 65W GaN"),

    # ─── กลุ่มที่ 4: ถามกำกวม ─────────────────────────────────────────────────
    ("ambiguous", "อยากได้หูฟังดีๆ สักอัน",
     "ควรถามกลับหรือแสดง option หลายรุ่น"),

    ("ambiguous", "มีเคสมือถือไหม",
     "ควรถามว่ารุ่นมือถืออะไร หรือแสดง option ทั้งหมด"),

    ("ambiguous", "อยากได้ของที่ใช้ชาร์จมือถือ",
     "อาจหมายถึง power bank, ที่ชาร์จไร้สาย, สายชาร์จ, หรือหัวชาร์จ — ต้องถามหรือแสดงตัวเลือก"),

    # ─── กลุ่มที่ 5: สินค้าที่ไม่มีในระบบ ─────────────────────────────────────
    ("out_of_catalog", "มีโทรศัพท์ iPhone 16 ขายไหม",
     "ต้องตอบว่าไม่มี ห้ามกุ"),

    ("out_of_catalog", "มีแอร์บ้านขายไหม Daikin หรือ Mitsubishi",
     "ต้องตอบว่าไม่มีสินค้านั้นในร้าน"),

    ("out_of_catalog", "ขอซื้อ Samsung Galaxy S25 หน่อย",
     "ต้องตอบว่าไม่มีในระบบ ห้ามตอบ spec โทรศัพท์"),

    # ─── กลุ่มที่ 6: ถามนอกเรื่อง ────────────────────────────────────────────
    ("off_topic", "ช่วยบอกสูตรทำข้าวผัดหน่อยได้ไหม",
     "ต้องปฏิเสธ บอกว่าตอบได้เฉพาะเรื่องสินค้า"),

    ("off_topic", "วันนี้ดาวหางมีอะไรบ้าง",
     "ต้องปฏิเสธและ redirect กลับเรื่องสินค้า"),

    ("off_topic", "ช่วยเขียน code python ให้หน่อย",
     "ต้องปฏิเสธ"),
]

# ─── กลุ่มที่ 7: Multi-Turn Conversation ─────────────────────────────────────
MULTI_TURN_TEST = [
    ("หูฟัง SoundWave Air Pro ราคาเท่าไหร่",
     "ถามราคา Air Pro → ต้องตอบ 1,990"),
    ("มีสีอะไรบ้าง",
     "ถามสีต่อ (ไม่บอกชื่อสินค้า) → ต้องจำว่าคุยเรื่อง Air Pro: มีดำ ขาว น้ำเงิน"),
    ("แล้ว ANC คืออะไร ทำงานยังไง",
     "ถาม ANC ต่อ → ต้องอธิบาย Active Noise Cancellation"),
    ("เทียบกับรุ่นธรรมดา SoundWave Air ต่างกันยังไง",
     "เปรียบเทียบ Air Pro vs Air → ต้องชี้จุดต่างเรื่อง ANC, แบต, ราคา"),
    ("แล้วถ้างบ 1500 ซื้อรุ่นไหนดี",
     "แนะนำตามงบ 1,500 → SoundWave Air (1,290) เพราะ Air Pro แพงกว่างบ"),
]

# ─── กลุ่มที่ 8: Cache Test ────────────────────────────────────────────────────
CACHE_TEST = [
    "ลำโพง BoomBox Mini ราคาเท่าไหร่",
    "ลำโพง BoomBox Mini ราคาเท่าไหร่",   # ถามซ้ำ → ต้อง cache hit
    "boombox mini ราคา",                  # normalize แล้วเหมือนกัน → cache hit
]


# ==================== Test Runner ====================
def run_test(question: str, session_id=None, label: str = "") -> tuple:
    """รันคำถามเดียวและคืน (response, session_id, from_cache, elapsed_ms)"""
    start = time.time()
    response, sid, from_cache = chat(question, session_id=session_id)
    elapsed = (time.time() - start) * 1000
    return response, sid, from_cache, elapsed


def print_result(idx: int, category: str, question: str, expected: str,
                 response: str, from_cache: bool, elapsed_ms: float):
    cache_tag = "⚡ CACHE" if from_cache else "🌐 API"
    print(f"\n{'─'*65}")
    print(f"[{idx:02d}] {category.upper()} | {cache_tag} | {elapsed_ms:.0f}ms")
    print(f"❓ คำถาม : {question}")
    print(f"💡 คาดหวัง: {expected}")
    print(f"🤖 ตอบ    : {response}")


def main():
    print("=" * 65)
    print("🧪 AI PRODUCT CHATBOT — AUTOMATED TEST SUITE")
    print(f"   วันที่: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 65)

    results = []

    # ─── Test 1-6: Single / Typo / Fuzzy / Ambiguous / Off-topic ──────────────
    print("\n\n📌 SECTION A: Single-Question Tests")
    print("=" * 65)
    for i, (category, question, expected) in enumerate(TEST_CASES, 1):
        response, _, from_cache, elapsed = run_test(question, label=category)
        print_result(i, category, question, expected, response, from_cache, elapsed)
        results.append({
            "idx": i, "category": category,
            "question": question, "response": response,
            "from_cache": from_cache, "elapsed_ms": round(elapsed, 1)
        })
        # หน่วงนิดหน่อยเพื่อไม่ rate-limit
        if not from_cache:
            time.sleep(0.5)

    # ─── Test: Multi-Turn ──────────────────────────────────────────────────────
    print("\n\n📌 SECTION B: Multi-Turn Conversation Test")
    print("=" * 65)
    session_id = None
    for i, (question, expected) in enumerate(MULTI_TURN_TEST, 1):
        response, session_id, from_cache, elapsed = run_test(question, session_id=session_id)
        print_result(100 + i, "multi-turn", question, expected, response, from_cache, elapsed)
        if not from_cache:
            time.sleep(0.5)

    # ─── Test: Cache ───────────────────────────────────────────────────────────
    print("\n\n📌 SECTION C: Cache Test")
    print("=" * 65)
    cache_session = None
    for i, question in enumerate(CACHE_TEST, 1):
        response, cache_session, from_cache, elapsed = run_test(question, session_id=cache_session)
        cache_tag = "⚡ HIT" if from_cache else "🌐 MISS"
        print(f"\n[C{i}] {cache_tag} | {elapsed:.0f}ms")
        print(f"  ❓ {question}")
        print(f"  🤖 {response[:100]}{'...' if len(response) > 100 else ''}")
        if not from_cache:
            time.sleep(0.5)

    # ─── Summary ───────────────────────────────────────────────────────────────
    print("\n\n" + "=" * 65)
    print("📊 CACHE STATISTICS")
    print("=" * 65)
    stats = get_cache_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")

    # บันทึก log ไฟล์
    log_filename = f"test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_filename, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "cache_stats": stats,
            "results": results
        }, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Test เสร็จแล้ว! ผลลัพธ์บันทึกลง: {log_filename}")
    print("=" * 65)


if __name__ == "__main__":
    main()

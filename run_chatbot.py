"""
run_chatbot.py — Interactive CLI สำหรับทดสอบ Chatbot

วิธีใช้: python run_chatbot.py
"""

import sys
import os
from chatbot import chat, reset_session, get_cache_stats
from config import GEMINI_API_KEY

def check_api_key():
    """ตรวจว่ามี API key ก่อนรัน"""
    if not GEMINI_API_KEY:
        print("❌ ไม่พบ GEMINI_API_KEY!")
        print("วิธีแก้:")
        print("  1. สร้างไฟล์ .env ในโฟลเดอร์นี้")
        print("  2. เพิ่มบรรทัด: GEMINI_API_KEY=your_api_key_here")
        print("  3. ได้ API key จาก: https://aistudio.google.com/apikey")
        sys.exit(1)


def print_banner():
    print("=" * 60)
    print("🤖 น้องช่วย — AI Product Chatbot")
    print("   พิมพ์คำถามเกี่ยวกับสินค้าได้เลยครับ")
    print("-" * 60)
    print("คำสั่งพิเศษ:")
    print("  /reset  — เริ่มการสนทนาใหม่ (ล้าง memory)")
    print("  /stats  — ดู cache statistics")
    print("  /quit   — ออกจากโปรแกรม")
    print("=" * 60)
    print()


def main():
    check_api_key()
    print_banner()

    session_id = None
    verbose = "--verbose" in sys.argv or "-v" in sys.argv

    while True:
        try:
            user_input = input("คุณ: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\n👋 ขอบคุณที่ใช้บริการครับ!")
            break

        if not user_input:
            continue

        # คำสั่งพิเศษ
        if user_input.lower() in ["/quit", "/exit", "quit", "exit", "ออก"]:
            print("👋 ขอบคุณที่ใช้บริการครับ!")
            break

        if user_input.lower() == "/reset":
            if session_id:
                reset_session(session_id)
            session_id = None
            print("✅ เริ่มการสนทนาใหม่แล้วครับ\n")
            continue

        if user_input.lower() == "/stats":
            stats = get_cache_stats()
            print(f"\n📊 Cache Statistics:")
            for k, v in stats.items():
                print(f"   {k}: {v}")
            print()
            continue

        # ส่งคำถามไปยัง chatbot
        response, session_id, from_cache = chat(
            user_input,
            session_id=session_id,
            verbose=verbose
        )

        cache_indicator = " [⚡ cache]" if from_cache else ""
        print(f"\nน้องช่วย{cache_indicator}: {response}\n")


if __name__ == "__main__":
    main()

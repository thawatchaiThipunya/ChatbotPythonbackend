"""
cache_manager.py — ระบบ Cache สำหรับ Chatbot

แนวคิด:
- เก็บ response ที่เคยตอบแล้วใน memory dict
- Key = SHA256 ของ normalized query (คำถามเดิมแต่พิมพ์ต่างกันเล็กน้อย → same key)
- TTL = 1 ชั่วโมง เพราะข้อมูลสินค้าไม่เปลี่ยนบ่อย
- Multi-turn: cache แยกตาม session (ถ้า context ต่างกัน key ต่างกัน)
"""

import hashlib
import time
import re
from typing import Optional
from config import CACHE_TTL_SECONDS, CACHE_MAX_SIZE


def normalize_query(text: str) -> str:
    """
    Normalize คำถามก่อน hash เพื่อให้ cache hit แม้พิมพ์ต่างกันนิดหน่อย
    เช่น "ราคา SoundWave AIR??" กับ "ราคา soundwave air" → same key
    """
    if not text:
        return ""
    # lowercase ทั้งหมด
    text = text.lower()
    # ลบ special characters ที่ไม่ส่งผลต่อความหมาย
    text = re.sub(r'[?!.,;:\'"()\[\]{}\-_]', ' ', text)
    # ย่อ whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text


class CacheManager:
    """
    In-memory Cache Manager
    
    ทำไมใช้ in-memory dict แทน Redis/SQLite:
    - Project นี้ scale เล็ก (ทดสอบในเครื่อง)
    - ไม่ต้องติดตั้งอะไรเพิ่ม
    - เร็วที่สุด (อยู่ใน RAM)
    ข้อจำกัด: cache หายเมื่อ restart process
    """

    def __init__(self):
        self._store: dict = {}           # key → {response, timestamp, hits}
        self._hit_count = 0
        self._miss_count = 0

    def _make_key(self, query: str, context_key: str = "") -> str:
        """สร้าง cache key จาก query + context"""
        normalized = normalize_query(query)
        raw = f"{normalized}|{context_key}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def get(self, query: str, context_key: str = "") -> Optional[str]:
        """
        ดึง response จาก cache
        Returns: response string ถ้า hit, None ถ้า miss หรือหมดอายุ
        """
        key = self._make_key(query, context_key)
        entry = self._store.get(key)

        if entry is None:
            self._miss_count += 1
            return None

        # ตรวจสอบ TTL
        if time.time() - entry["timestamp"] > CACHE_TTL_SECONDS:
            del self._store[key]
            self._miss_count += 1
            return None

        # Cache HIT!
        entry["hits"] += 1
        self._hit_count += 1
        return entry["response"]

    def set(self, query: str, response: str, context_key: str = "") -> None:
        """บันทึก response ลง cache"""
        # ถ้าเต็มให้ลบ entry เก่าสุด (FIFO eviction)
        if len(self._store) >= CACHE_MAX_SIZE:
            oldest_key = min(self._store, key=lambda k: self._store[k]["timestamp"])
            del self._store[oldest_key]

        key = self._make_key(query, context_key)
        self._store[key] = {
            "response": response,
            "timestamp": time.time(),
            "hits": 0,
            "original_query": query[:100]  # เก็บ query ต้นฉบับสำหรับ debug
        }

    def get_stats(self) -> dict:
        """ดู stats ของ cache"""
        total = self._hit_count + self._miss_count
        hit_rate = (self._hit_count / total * 100) if total > 0 else 0
        return {
            "total_entries": len(self._store),
            "hit_count": self._hit_count,
            "miss_count": self._miss_count,
            "hit_rate": f"{hit_rate:.1f}%",
        }

    def clear(self) -> None:
        """ล้าง cache ทั้งหมด"""
        self._store.clear()
        self._hit_count = 0
        self._miss_count = 0

    def invalidate_expired(self) -> int:
        """ลบ entries ที่หมดอายุแล้ว"""
        now = time.time()
        expired = [k for k, v in self._store.items()
                   if now - v["timestamp"] > CACHE_TTL_SECONDS]
        for k in expired:
            del self._store[k]
        return len(expired)


# Singleton instance (ใช้ร่วมกันทั้ง app)
cache = CacheManager()

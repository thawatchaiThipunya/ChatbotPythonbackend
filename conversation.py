"""
conversation.py — ระบบจัดการ Memory / Session ของ Chatbot

แนวคิด:
- แต่ละ session (ผู้ใช้) มี history แยกกัน
- เก็บสูงสุด MAX_HISTORY_TURNS (10) turns ล่าสุด เพื่อประหยัด token
- Session หมดอายุถ้าไม่มีการคุยนาน SESSION_TIMEOUT
- Format history เป็น Gemini API format (role: user / model)
"""

import time
import uuid
from typing import List, Dict, Any, Optional
from config import MAX_HISTORY_TURNS, SESSION_TIMEOUT_SECONDS


class ConversationSession:
    """เก็บ state ของการสนทนาแต่ละ session"""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.history: List[Dict[str, Any]] = []   # [{role, parts[text]}]
        self.created_at = time.time()
        self.last_active = time.time()
        self.turn_count = 0

    def add_turn(self, user_message: str, bot_response: str) -> None:
        """เพิ่ม turn ใหม่ใน history"""
        self.history.append({
            "role": "user",
            "parts": [{"text": user_message}]
        })
        self.history.append({
            "role": "model",
            "parts": [{"text": bot_response}]
        })
        self.last_active = time.time()
        self.turn_count += 1

        # ตัด history เกิน MAX_HISTORY_TURNS (เอาเฉพาะ turns ล่าสุด)
        # 1 turn = 2 entries (user + model)
        max_entries = MAX_HISTORY_TURNS * 2
        if len(self.history) > max_entries:
            self.history = self.history[-max_entries:]

    def get_history(self) -> List[Dict[str, Any]]:
        """คืน history สำหรับส่งเข้า Gemini API"""
        return self.history.copy()

    def get_context_key(self) -> str:
        """สร้าง key สำหรับ cache ที่แยกตาม session context"""
        # ใช้ last 2 turns เป็น context key ไม่ใช้ทั้ง history
        # เพื่อให้ cache ยังใช้ได้บางส่วนแม้ session ต่างกัน
        if not self.history:
            return ""
        recent = self.history[-4:]  # 2 turns ล่าสุด
        texts = [p["parts"][0]["text"][:50] for p in recent]
        return "|".join(texts)

    def is_expired(self) -> bool:
        return time.time() - self.last_active > SESSION_TIMEOUT_SECONDS

    def clear(self) -> None:
        self.history = []
        self.turn_count = 0


class ConversationManager:
    """
    จัดการ sessions ทั้งหมด
    ในระบบ production จริงควรใช้ Redis หรือ DB
    ที่นี่ใช้ in-memory dict เพราะเป็น local demo
    """

    def __init__(self):
        self._sessions: Dict[str, ConversationSession] = {}

    def get_or_create_session(self, session_id: Optional[str] = None) -> ConversationSession:
        """ดึง session เดิม หรือสร้างใหม่ถ้าไม่มีหรือหมดอายุ"""
        if session_id and session_id in self._sessions:
            session = self._sessions[session_id]
            if not session.is_expired():
                return session
            # session หมดอายุ → สร้างใหม่ด้วย id เดิม
            self._sessions[session_id] = ConversationSession(session_id)
            return self._sessions[session_id]

        # สร้าง session ใหม่
        new_id = session_id or str(uuid.uuid4())[:8]
        self._sessions[new_id] = ConversationSession(new_id)
        return self._sessions[new_id]

    def clear_session(self, session_id: str) -> None:
        """ล้าง history ของ session"""
        if session_id in self._sessions:
            self._sessions[session_id].clear()

    def cleanup_expired(self) -> int:
        """ลบ sessions ที่หมดอายุ"""
        expired = [sid for sid, s in self._sessions.items() if s.is_expired()]
        for sid in expired:
            del self._sessions[sid]
        return len(expired)

    def get_active_sessions(self) -> int:
        return len(self._sessions)


# Singleton instance
conversation_manager = ConversationManager()

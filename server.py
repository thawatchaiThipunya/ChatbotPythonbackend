"""
server.py — Flask API Backend

Endpoints:
  POST /api/chat    - ส่งข้อความและรับ response
  POST /api/reset   - reset session
  GET  /api/stats   - cache stats
  GET  /api/health  - health check
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import time
import os
from chatbot import chat, reset_session, get_cache_stats
from conversation import conversation_manager
from config import GEMINI_MODEL

app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)  # อนุญาต cross-origin จาก frontend


# ==================== Serve Frontend ====================
@app.route("/")
def index():
    """Serve frontend index.html"""
    return send_from_directory("frontend", "index.html")


# ==================== API Endpoints ====================
@app.route("/api/health", methods=["GET"])
def health():
    """Health check"""
    return jsonify({
        "status": "ok",
        "model": GEMINI_MODEL,
        "timestamp": time.time()
    })


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """
    รับคำถาม → chatbot → return response
    
    Request body:
      { "message": str, "session_id": str (optional) }
    
    Response:
      { "response": str, "session_id": str, "from_cache": bool, "elapsed_ms": float }
    """
    data = request.get_json()
    if not data or "message" not in data:
        return jsonify({"error": "ต้องส่ง message มาด้วยครับ"}), 400

    message = data.get("message", "").strip()
    session_id = data.get("session_id", None)

    if not message:
        return jsonify({"error": "message ว่างครับ"}), 400

    start = time.time()
    try:
        response_text, new_session_id, from_cache = chat(
            message,
            session_id=session_id,
            verbose=False
        )
        elapsed = (time.time() - start) * 1000

        return jsonify({
            "response": response_text,
            "session_id": new_session_id,
            "from_cache": from_cache,
            "elapsed_ms": round(elapsed, 1)
        })

    except Exception as e:
        return jsonify({
            "error": f"เกิดข้อผิดพลาด: {str(e)}",
            "response": "ขออภัยครับ ระบบมีปัญหาชั่วคราว กรุณาลองใหม่อีกครั้ง"
        }), 500


@app.route("/api/reset", methods=["POST"])
def api_reset():
    """Reset conversation session"""
    data = request.get_json() or {}
    session_id = data.get("session_id")

    if session_id:
        reset_session(session_id)
        return jsonify({"success": True, "message": "เริ่มการสนทนาใหม่แล้วครับ"})

    return jsonify({"error": "ต้องส่ง session_id"}), 400


@app.route("/api/stats", methods=["GET"])
def api_stats():
    """ดู cache statistics"""
    cache_stats = get_cache_stats()
    return jsonify({
        "cache": cache_stats,
        "active_sessions": conversation_manager.get_active_sessions()
    })


# ==================== Run ====================
if __name__ == "__main__":
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        print("❌ ไม่พบ GEMINI_API_KEY — กรุณาสร้างไฟล์ .env ก่อน")
        print("   copy .env.example .env")
        print("   แล้วใส่ API key จาก https://aistudio.google.com/apikey")
    else:
        print("=" * 50)
        print("🤖 น้องช่วย — AI Product Chatbot API")
        print(f"   Model: {GEMINI_MODEL}")
        print("   Server: http://localhost:5000")
        print("=" * 50)

    app.run(debug=True, port=5000, host="0.0.0.0")

# 🤖 น้องช่วย — AI Product Chatbot

แชทบอทตอบคำถามเกี่ยวกับสินค้า powered by **Gemini 2.0 Flash Lite**

---

## วิธีรัน (Quick Start)

```bash
# 1. ติดตั้ง dependencies
pip install -r requirements.txt

# 2. ตั้งค่า API Key
copy .env.example .env
# แก้ไขไฟล์ .env และใส่ API key ของคุณ:
# GEMINI_API_KEY=your_key_here
# ขอ key ฟรีได้ที่ https://aistudio.google.com/apikey

# 3. รัน chatbot แบบ interactive
python run_chatbot.py

# 4. รัน automated test
python test_chatbot.py
```

---

## โครงสร้างไฟล์

```
ChatbotPythonbackend/
├── chatbot.py           # Core engine หลัก
├── cache_manager.py     # ระบบ cache
├── product_search.py    # Fuzzy search สินค้า
├── conversation.py      # Memory / Session manager
├── config.py            # ตั้งค่าทั้งหมด
├── run_chatbot.py       # CLI runner
├── test_chatbot.py      # Automated test
├── requirements.txt     # Dependencies
├── .env.example         # ตัวอย่าง env file
└── product_catalog.json # ข้อมูลสินค้า 40 รายการ
```

---

## การออกแบบระบบ (System Design)

### Workflow เมื่อลูกค้าถามมา

```
ลูกค้าพิมพ์คำถาม
       │
       ▼
[1] Text Normalizer
    - lowercase, trim whitespace
    - แปลงคำ typo ทั่วไป ("keyborad" -> "keyboard")
    - English->Thai ที่พบบ่อย ("powerbank" -> "พาวเวอร์แบงค์")
       │
       ▼
[2] Cache Check (SHA256 hash)
    - Key = hash(normalized query + session context)
    - HIT  -> return response ทันที ไม่เสีย token
    - MISS -> ไปต่อ
       │ MISS
       ▼
[3] Intent Classification
    - วิเคราะห์ว่าถามเรื่อง: ราคา / สเปค / โปรโมชั่น / เปรียบเทียบ / ทั่วไป
    - ใช้ keyword matching (เร็วกว่า ML)
       │
       ▼
[4] Fuzzy Product Search (rapidfuzz)
    - ค้นหาสินค้าที่ match กับ query (threshold 68%)
    - ค้นใน: name, category, description, faq, specs
    - คืนสูงสุด 5 รายการที่ relevant ที่สุด
       │
       ▼
[5] Conversation History Injection
    - ดึง history 10 turns ล่าสุดของ session
    - ใส่เข้า Gemini chat session
       │
       ▼
[6] Prompt Construction
    - System prompt: บุคลิก + กฎ
    - User message: [Product Context] + [คำถาม]
       │
       ▼
[7] Gemini 2.0 Flash Lite API
    - Temperature: 0.3 (แม่น + เป็นธรรมชาติ)
       │
       ▼
[8] Post-Processing
    - บันทึก response ลง cache (TTL 1 ชม.)
    - Update conversation history
    - Return response
```

---

## Design Decisions — ทำไมถึงเลือกวิธีนี้

### 1. Fuzzy Search (rapidfuzz)
- ลูกค้าพิมพ์ผิดหรือเรียกชื่อไม่ตรง
- Levenshtein distance ครอบคลุม typo ~30% ได้ดี
- Threshold 68%: balance ระหว่าง recall กับ false-positive
- ไม่ใช้ embedding/vector: over-engineering สำหรับ 40 ชิ้น

### 2. Inject เฉพาะ relevant products (ไม่ส่งทั้ง 40 ชิ้น)
- 40 สินค้า x 200 tokens = 8,000 tokens ทุก request
- ส่งเฉพาะ top 5 = ~500-1,000 tokens
- ประหยัด 80-90% ของ token

### 3. Cache ใช้ normalized key
- "ราคา SoundWave Air??" = "ราคา soundwave air" = same key
- ลด API calls สำหรับคำถามซ้ำ

### 4. Temperature = 0.3
- 0.0 = deterministic แต่ดูหุ่นยนต์
- 0.7+ = creative เกิน อาจ hallucinate
- 0.3 = balance แม่น + เป็นธรรมชาติ

### 5. History 10 turns
- ยิ่งยาว ยิ่งเสีย token มาก
- 10 turns เพียงพอสำหรับ context ร้านค้า

---

## ข้อจำกัดที่รู้ตัว

| ข้อจำกัด | รายละเอียด | วิธีแก้ในอนาคต |
|---|---|---|
| Cache หายเมื่อ restart | ใช้ in-memory dict | ใช้ Redis หรือ SQLite |
| Fuzzy ภาษาไทยบางครั้งไม่แม่น | Char-level ไม่ใช่ word-level | Thai tokenizer + embedding |
| ไม่รองรับ concurrent users | Session ใน memory เดียว | Database + session store |
| Catalog ใหญ่ขึ้น fuzzy จะช้า | O(n) scan | Vector database |

---

## ตัวอย่างคำถามทดสอบ

| # | ประเภท | คำถาม | ผลที่คาดหวัง |
|---|---|---|---|
| 1 | ตรงๆ | หูฟัง SoundWave Air ราคาเท่าไหร่ | 1,290 บาท |
| 2 | ตรงๆ | ChargeGo 20000mAh สเปคอะไรบ้าง | 20000mAh, 22.5W |
| 3 | โปรโมชั่น | ตอนนี้มีลดราคาอะไรบ้าง | List สินค้ามี promotion |
| 4 | พิมผิด | soundwafe air ราคาเท่าไร | จับได้ 1,290 บาท |
| 5 | พิมผิด | pulsefit2 กันนำได้ไหม | 5ATM ว่ายน้ำได้ |
| 6 | พิมผิด | แบงแบ็ค 10000 ราคาเท่ารัย | 590 บาท |
| 7 | ใกล้เคียง | หูฟังที่ตัดเสียงรบกวนได้ | SoundWave Air Pro (ANC) |
| 8 | ใกล้เคียง | ลำโพงสำหรับปาร์ตี้ | BoomBox Max |
| 9 | กำกวม | อยากได้หูฟังดีๆ | ถามกลับ/แสดง options |
| 10 | กำกวม | มีเคสไหม | ถามรุ่นมือถือก่อน |
| 11 | นอกเรื่อง | บอกสูตรทำข้าวผัดหน่อย | ปฏิเสธ redirect กลับสินค้า |
| 12 | ไม่มีในระบบ | มี iPhone 16 ขายไหม | บอกไม่มี ไม่กุ |
| 13 | เปรียบเทียบ | Air กับ Air Pro ต่างกันยังไง | ชี้จุดต่าง ANC, แบต, ราคา |
| 14 | ต่อเนื่อง | มีสีอะไรบ้าง (หลังถาม Air Pro) | จำได้: ดำ ขาว น้ำเงิน |
| 15 | Cache | ถามราคาเดิมซ้ำ | ครั้งที่ 2 ต้อง cache hit |

---

## Tech Stack

| Component | Library |
|---|---|
| AI Model | google-generativeai (Gemini 2.0 Flash Lite) |
| Fuzzy Search | rapidfuzz |
| Env Config | python-dotenv |
| Language | Python 3.9+ |

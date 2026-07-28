"""
product_search.py — ระบบค้นหาสินค้าด้วย Fuzzy Matching

แนวคิด:
- ลูกค้าพิมพ์ผิดหรือเรียกชื่อไม่ตรง → ยังหาสินค้าที่เกี่ยวข้องได้
- ใช้ rapidfuzz คำนวณ similarity (Levenshtein Distance)
- ค้นหาใน name, category, description ของทุกสินค้า
- คืนเฉพาะสินค้าที่ relevant → ประหยัด token ไม่ต้องส่งทั้ง 40 ชิ้น
"""

import json
import re
from typing import List, Dict, Any, Optional
from rapidfuzz import fuzz, process
from config import FUZZY_MATCH_THRESHOLD, FUZZY_MAX_RESULTS, PRODUCT_CATALOG_PATH


def load_catalog(path: str = PRODUCT_CATALOG_PATH) -> List[Dict[str, Any]]:
    """โหลด product catalog จากไฟล์ JSON"""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# โหลด catalog ครั้งเดียวตอน import (ไม่โหลดซ้ำทุกครั้ง)
CATALOG: List[Dict[str, Any]] = load_catalog()


def _build_search_text(product: Dict[str, Any]) -> str:
    """
    รวม text ทุก field ที่ต้องการค้นหาเข้าด้วยกัน
    รวม: name, category, description, faq, specs, promotion
    """
    parts = [
        product.get("name", ""),
        product.get("category", ""),
        product.get("description", ""),
        product.get("faq", "") or "",
        product.get("promotion", "") or "",
    ]
    # flatten specs dict
    specs = product.get("specs", {})
    if isinstance(specs, dict):
        for v in specs.values():
            if isinstance(v, list):
                parts.extend([str(i) for i in v])
            else:
                parts.append(str(v))
    return " ".join(parts).lower()


# Pre-build search texts สำหรับทุกสินค้า (ทำครั้งเดียว)
SEARCH_TEXTS: List[str] = [_build_search_text(p) for p in CATALOG]


# ─── Keyword / Context Mapping ───────────────────────────────────────────────
# Maps: user intent words / typos / English → Thai catalog keywords
KEYWORD_MAP = {
    # Product name typos
    "saund": "sound",
    "sond": "sound",
    "soundwafe": "soundwave",
    "soundwave": "soundwave",
    "pulsefit": "pulsefit",
    "boombox": "boombox",
    "clearview": "clearview",
    "snapcharge": "snapcharge",
    "chargego": "chargego",
    "powerblock": "powerblock",
    "techcarry": "techcarry",
    "flexstand": "flexstand",
    "typemate": "typemate",
    "shieldglass": "shieldglass",
    "gripcase": "gripcase",
    "fastlink": "fastlink",
    "solarcharge": "solarcharge",

    # English → Thai product type
    "power bank": "พาวเวอร์แบงค์",
    "powerbank": "พาวเวอร์แบงค์",
    "power-bank": "พาวเวอร์แบงค์",
    "headphone": "หูฟัง",
    "earphone": "หูฟัง",
    "earbuds": "หูฟัง",
    "earbud": "หูฟัง",
    "tws": "หูฟัง true wireless",
    "keyboard": "แป้นพิมพ์",
    "keyborad": "แป้นพิมพ์",   # common typo
    "keybord": "แป้นพิมพ์",
    "keyboad": "แป้นพิมพ์",
    "mouse": "เมาส์",
    "webcam": "กล้องเว็บแคม",
    "web cam": "กล้องเว็บแคม",
    "camera": "กล้อง",
    "charger": "ที่ชาร์จ",
    "cable": "สายชาร์จ",
    "charging cable": "สายชาร์จ",
    "speaker": "ลำโพง",
    "speakers": "ลำโพง",
    "backpack": "กระเป๋าเป้",
    "bag": "กระเป๋า",
    "case": "เคส",
    "phone case": "เคสมือถือ",
    "screen protector": "ฟิล์มกระจก",
    "screen guard": "ฟิล์มกระจก",
    "smartwatch": "สมาร์ทวอทช์",
    "smart watch": "สมาร์ทวอทช์",
    "watch": "นาฬิกา",
    "adapter": "อะแดปเตอร์",
    "adaptor": "อะแดปเตอร์",
    "charger adapter": "อะแดปเตอร์ชาร์จ",
    "wireless charger": "ที่ชาร์จไร้สาย",
    "stand": "ขาตั้ง",
    "phone stand": "ขาตั้งมือถือ",
    "holder": "ขาตั้ง",
    "film": "ฟิล์ม",
    "tempered glass": "ฟิล์มกระจก",
    "privacy": "กันมอง",
    "anc": "ตัดเสียงรบกวน",
    "noise cancelling": "ตัดเสียงรบกวน",
    "noise canceling": "ตัดเสียงรบกวน",
    "waterproof": "กันน้ำ",
    "water proof": "กันน้ำ",
    "water resistant": "กันน้ำ",
    "fast charge": "ชาร์จเร็ว",
    "quick charge": "ชาร์จเร็ว",
    "bluetooth": "บลูทูธ",
    "wireless": "ไร้สาย",
    "solar": "โซลาร์",
    "gan": "แกน",
    "usb-c": "usbc",
    "usb c": "usbc",
    "lightning": "lightning",
    "streaming": "สตรีมมิ่ง",
    "stream": "สตรีม",
    "4k": "4k",
    "hd": "hd",
    "gps": "gps",
    "amoled": "amoled",
    "lcd": "lcd",
    "1080p": "1080p",

    # Thai slang / informal
    "แบงแบ็ค": "พาวเวอร์แบงค์",
    "แบ็คแบ็ง": "พาวเวอร์แบงค์",
    "เพาเวอร์แบงค์": "พาวเวอร์แบงค์",
    "สปีกเกอร์": "ลำโพง",
    "ลำโพง": "ลำโพง",
    "กันมอง": "กันมอง",
    "ตัดเสียง": "ตัดเสียงรบกวน",
    "ปาร์ตี้": "กลางแจ้ง",
    "ปิกนิก": "กลางแจ้ง",
    "แคมป์": "กลางแจ้ง",
    "เดินป่า": "กลางแจ้ง โซลาร์",
    "เดินทาง": "เดินทาง",
    "ทริป": "เดินทาง",
    "โน้ตบุ๊ก": "โน้ตบุ๊ก",
    "โน็ตบุ๊ค": "โน้ตบุ๊ก",
    "แท็บเล็ต": "แท็บเล็ต",
    "ประชุม": "ประชุม ไมโครโฟน",
    "ออนไลน์": "ออนไลน์",
    "สตรีม": "สตรีมมิ่ง",
    "ออกกำลังกาย": "ออกกำลังกาย",
    "วิ่ง": "gps ออกกำลังกาย",
}


def _preprocess_query(query: str) -> str:
    """ทำ query ให้สะอาดและแปลง keyword ก่อนค้นหา"""
    q = query.lower().strip()
    # apply keyword map (longest match first)
    for wrong, right in sorted(KEYWORD_MAP.items(), key=lambda x: -len(x[0])):
        if wrong in q:
            q = q.replace(wrong, right)
    return q


def search_products(query: str, top_k: int = FUZZY_MAX_RESULTS) -> List[Dict[str, Any]]:
    """
    ค้นหาสินค้าที่เกี่ยวข้องกับ query
    
    Strategy:
    1. Exact / substring match → score 100 (fastest)
    2. Token match per query word → ถ้า token เดียวตรง ก็ count
    3. Fuzzy multi-method scoring (token_set, partial, WRatio)
    4. ปรับ threshold ตาม query length: สั้น → ผ่อนปรนกว่า
    
    Returns: list ของ product dict ที่ relevant
    """
    processed_query = _preprocess_query(query)
    # ใช้ threshold ต่ำกว่าถ้า query สั้น (2-3 คำ)
    q_words = processed_query.split()
    threshold = FUZZY_MATCH_THRESHOLD if len(q_words) >= 3 else max(55, FUZZY_MATCH_THRESHOLD - 12)

    scored_products = []

    for product, search_text in zip(CATALOG, SEARCH_TEXTS):
        # --- Method 1: Direct substring match ---
        if processed_query in search_text:
            scored_products.append((product, 100))
            continue

        # --- Method 2: Per-token match (ดีมากสำหรับ short queries) ---
        # นับว่า token ของ query ตรงกับ search_text ได้กี่ token
        token_scores = []
        for word in q_words:
            if len(word) < 2:
                continue
            # substring of word in text
            if word in search_text:
                token_scores.append(100)
            else:
                ts = fuzz.partial_ratio(word, search_text)
                token_scores.append(ts)
        per_token_score = (sum(token_scores) / len(token_scores)) if token_scores else 0

        # --- Method 3: Full fuzzy methods ---
        score_token   = fuzz.token_set_ratio(processed_query, search_text)
        score_partial = fuzz.partial_ratio(processed_query, search_text)
        score_wratio  = fuzz.WRatio(processed_query, search_text)

        # weighted: per-token is very reliable for short queries
        final_score = max(
            score_token,
            score_partial,
            score_wratio,
            per_token_score * 0.95   # slight discount for token-only
        )

        if final_score >= threshold:
            scored_products.append((product, final_score))

    # Sort by score descending
    scored_products.sort(key=lambda x: x[1], reverse=True)
    return [p for p, _ in scored_products[:top_k]]


def format_products_for_prompt(products: List[Dict[str, Any]]) -> str:
    """
    แปลง product list เป็น text สำหรับใส่ใน prompt
    เขียนให้ Gemini อ่านง่ายและครบถ้วน
    """
    if not products:
        return "ไม่พบสินค้าที่เกี่ยวข้องในฐานข้อมูล"

    lines = []
    for p in products:
        lines.append(f"---")
        lines.append(f"ชื่อสินค้า: {p['name']} (ID: {p['id']})")
        lines.append(f"หมวดหมู่: {p['category']}")
        lines.append(f"ราคา: {p['price']:,} บาท")
        lines.append(f"สต็อก: {p['stock']} ชิ้น")

        if p.get("promotion"):
            lines.append(f"โปรโมชั่น: {p['promotion']}")
        else:
            lines.append(f"โปรโมชั่น: ไม่มีโปรโมชั่นขณะนี้")

        # specs
        specs = p.get("specs", {})
        if specs:
            spec_text = ", ".join(
                f"{k}: {v}" if not isinstance(v, list) else f"{k}: {'/'.join(str(i) for i in v)}"
                for k, v in specs.items()
            )
            lines.append(f"สเปค: {spec_text}")

        if p.get("faq"):
            lines.append(f"FAQ: {p['faq']}")

        if p.get("description"):
            lines.append(f"รายละเอียด: {p['description']}")

        lines.append("")

    return "\n".join(lines)


def get_all_categories() -> List[str]:
    """คืน list ของ category ทั้งหมด"""
    return list(set(p["category"] for p in CATALOG))


def get_products_with_promotion() -> List[Dict[str, Any]]:
    """คืนสินค้าที่มีโปรโมชั่น"""
    return [p for p in CATALOG if p.get("promotion")]


def get_summary_catalog() -> str:
    """
    สร้าง summary catalog สั้นๆ สำหรับกรณีที่ไม่รู้ว่า user ถามถึงสินค้าอะไร
    (ไม่ส่งทั้ง 40 ชิ้น เพราะเปลือง token)
    """
    categories = {}
    for p in CATALOG:
        cat = p["category"]
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(f"{p['name']} (฿{p['price']:,})")

    lines = ["สินค้าทั้งหมดในร้าน:"]
    for cat, items in categories.items():
        lines.append(f"\n📦 {cat}:")
        for item in items:
            lines.append(f"  - {item}")
    return "\n".join(lines)

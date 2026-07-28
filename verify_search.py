"""verify_search.py — ตรวจสอบ fuzzy search ทำงานได้ถูกต้อง"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from product_search import search_products

tests = [
    ("soundwafe air",         "SoundWave Air"),        # typo ~27%
    ("saound wave pro",       "SoundWave Air Pro"),     # typo ~30%
    ("pulsefit2",             "PulseFit 2"),            # no space
    ("แบงแบ็ค 10000",         "ChargeGo 10000mAh"),    # Thai slang
    ("keyborad",              "TypeMate K1"),           # keyboard typo
    ("หูฟัง ANC",              "SoundWave Air Pro"),    # feature-based
    ("ลำโพงปาร์ตี้",          "BoomBox Max"),           # context-based
    ("กล้อง streaming 4k",    "ClearView 4K"),          # English mix
    ("หัวชาร์จโน้ตบุ๊ก",      "PowerBlock 65W GaN"),   # feature desc
    ("ฟิล์มกันมอง",           "ShieldGlass Privacy"),  # short desc
]

print("=" * 60)
print("FUZZY SEARCH VERIFICATION")
print("=" * 60)
passed = 0
for query, expected_keyword in tests:
    results = search_products(query, top_k=3)
    names = [r['name'] for r in results]
    hit = any(expected_keyword.lower() in n.lower() for n in names)
    status = "PASS" if hit else "FAIL"
    if hit: passed += 1
    top = names[0] if names else "NO RESULT"
    print(f"[{status}] '{query}'")
    print(f"       → top: {top}")
    print()

print(f"Result: {passed}/{len(tests)} passed")
print("=" * 60)

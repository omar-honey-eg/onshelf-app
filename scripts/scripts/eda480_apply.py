#!/usr/bin/env python3
"""إضافة أصناف قرار هيئة الدواء ٤٨٠/٢٠٢٦ اللي مش متطابقة، وتطبيق أسعارها.

- بيضيف ٨ سجلات جديدة (عبوة ١٠ أقراص / تركيز 25/5) بدون ما يلمس أي سجل موجود.
- بيضيف الأسعار في prices-approved.json (سعر قديم + جديد + المصادر).
- ملاحظة: دواپيديا مفيهاش search.json؛ الفهرس كله في drugs.json.
- بعدها بينادي scripts/prices_apply.py اللي بيولّد prices.json + upd.js.

Standard library only. Idempotent: السجل الموجود بنفس الاسم مش بيتضاف تاني.
"""
import json
import re
import subprocess
import sys

# (اسم السجل الجديد، السجل اللي بننسخ منه خصائصه، الاسم العربي، الشركة أو None، التركيز، العبوة، القديم، الجديد)
NEW_ROWS = [
    ("GABIMEDRA 5 MG 10 F.C.TABS.", "GABIMEDRA 5 MG 20 F.C.TABS.", "جابيميدرا", None, "5 MG", "10", 132, 46),
    ("MIROXNORIC 5 MG 10 F.C. TABS.", "MIROXNORIC 5 MG 20 F.C. TABS.", "ميروكسنوريك", None, "5 MG", "10", 132, 46),
    ("RISPADEX 2 MG 10 F.C.TABS.", "RISPADEX 2 MG 20 F.C.TABS.", "ريسباديكس", None, "2 MG", "10", 38.5, 17),
    ("DOPAMINECT 1 MG 10 TABS.", "DOPAMINECT 1 MG 20 TABS.", "دوبامينكت", None, "1 MG", "10", 54, 27),
    ("FLOZIGLIPTIN 25/5 MG 30 F.C. TABS.", "FLOZIGLIPTIN 10/5 MG 30 F.C. TABS.", "فلوزيجليبتين 25/", None, "25/5 MG", "30", 474, 360),
    # Perolead = mirogabalin (TOLEAD) — مصدر المادة الفعالة مذكور في التقرير
    ("PEROLEAD 5 MG 10 F.C.TABS.", "GABIMEDRA 10 MG 10 F.C.TABS.", "بيروليد", "TOLEAD", "5 MG", "10", 132, 46),
    ("PEROLEAD 10 MG 10 F.C.TABS.", "GABIMEDRA 10 MG 10 F.C.TABS.", "بيروليد", "TOLEAD", "10 MG", "10", 182, 74),
    ("PEROLEAD 15 MG 10 F.C.TABS.", "GABIMEDRA 10 MG 10 F.C.TABS.", "بيروليد", "TOLEAD", "15 MG", "10", 220, 95),
]

SOURCES = [
    "قرار رئيس هيئة الدواء المصرية رقم 480 لسنة 2026 — https://www.edaegypt.gov.eg/media/rqeezbh5/480-2026-ar.pdf",
    "قائمة المستحضرات المخفّضة المنشورة ٢٤ ديسمبر ٢٠٢٦ (٣٧ مستحضرًا) — مطابقة في ٧ مصادر صحفية مصرية",
]


def slugify(name):
    s = name.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def dict_index(col, value, add=True):
    d = col["d"]
    if value in d:
        return d.index(value)
    if not add:
        return 0
    d.append(value)
    return len(d) - 1


def decode(cols, i):
    return [(col[i] if isinstance(col, list) else col["d"][col["i"][i]]) for col in cols]


def main():
    d = json.load(open("drugs.json", encoding="utf8"))
    cols = d["c"]
    names = cols[0]
    approved = json.load(open("prices-approved.json", encoding="utf8"))
    have = {a["name"] for a in approved["approved"]}
    added = []
    for new_name, template, ar, company, strength, pack, old, new in NEW_ROWS:
        if new_name in names:
            continue
        ti = names.index(template)
        row = decode(cols, ti)
        cols[0].append(new_name)
        cols[1].append(ar)
        # الأعمدة اللي هي قواميس: نضيف قيم جديدة للقاموس لو مش موجودة
        cols[2]["i"].append(cols[2]["i"][ti])
        cols[3]["i"].append(dict_index(cols[3], company if company else row[3]))
        cols[4]["i"].append(cols[4]["i"][ti])
        cols[5]["i"].append(dict_index(cols[5], strength))
        cols[6]["i"].append(dict_index(cols[6], pack))
        cols[7].append(float(new))
        cols[8]["i"].append(cols[8]["i"][ti])
        cols[9]["i"].append(cols[9]["i"][ti])
        cols[10]["i"].append(cols[10]["i"][ti])
        cols[11]["i"].append(cols[11]["i"][ti])
        if new_name not in have:
            approved["approved"].append({
                "name": new_name, "old": old, "new": new,
                "verified": "2026-12-24", "verified_label": "ديسمبر ٢٠٢٦",
                "sources": SOURCES + ["المادة الفعالة Perolead: Mirogabalin — taypharmacies / gmedicalx / dose drugs" if "PEROLEAD" in new_name else "سجل الصنف الموجود في نفس القاعدة"],
            })
            have.add(new_name)
        added.append(new_name)
    json.dump(d, open("drugs.json", "w", encoding="utf8"), ensure_ascii=False, separators=(", ", ": "))
    json.dump(approved, open("prices-approved.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print("added records:", len(added))
    for a in added:
        print("  +", a)
    subprocess.run([sys.executable, "scripts/prices_apply.py"], check=True)


if __name__ == "__main__":
    main()

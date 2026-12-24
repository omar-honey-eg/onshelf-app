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
"""قرار هيئة الدواء ٤٨٠/٢٠٢٦ — الأصناف اللي مش متطابقة مع فهرس دواپيديا.

اللي بيعمله (idempotent، وأمن يعاد تشغيله):
1. يشيل أي سجل مكرر بالغلط باسم Perolead بصيغة F.C.TABS. (الفهرس عنده الأصل بصيغة ORAL DIS. TABS.).
2. يضيف السجلات الناقصة: عبوات ١٠ أقراص (Gabimedra/Miroxnoric 5mg، Rispadex 2mg،
   Dopaminect 1mg، Perolead 5mg) وتركيز Flozigliptin 25/5 — من غير ما يلمس أي سجل موجود.
3. يضيف الأسعار (قديم + جديد) في prices-approved.json، وبعدها بينادي prices_apply.py
   اللي بيولّد prices.json + upd.js.

المادة الفعالة لـPerolead = Mirogabalin (مصادر في التقرير)، مأخوذة من سجل Perolead الموجود.
Standard library only.
"""
import json
import os
import re
import subprocess
import sys

DROP = [
    "PEROLEAD 5 MG 10 F.C.TABS.",
    "PEROLEAD 10 MG 10 F.C.TABS.",
    "PEROLEAD 15 MG 10 F.C.TABS.",
]

# (الاسم الجديد، السجل اللي بننسخ منه، الاسم العربي، الشركة أو None، التركيز، العبوة، القديم، الجديد)
NEW_ROWS = [
    ("GABIMEDRA 5 MG 10 F.C.TABS.", "GABIMEDRA 5 MG 20 F.C.TABS.", "جابيميدرا", None, "5 MG", "10", 132, 46),
    ("MIROXNORIC 5 MG 10 F.C. TABS.", "MIROXNORIC 5 MG 20 F.C. TABS.", "ميروكسنوريك", None, "5 MG", "10", 132, 46),
    ("RISPADEX 2 MG 10 F.C.TABS.", "RISPADEX 2 MG 20 F.C.TABS.", "ريسباديكس", None, "2 MG", "10", 38.5, 17),
    ("DOPAMINECT 1 MG 10 TABS.", "DOPAMINECT 1 MG 20 TABS.", "دوبامينكت", None, "1 MG", "10", 54, 27),
    ("FLOZIGLIPTIN 25/5 MG 30 F.C. TABS.", "FLOZIGLIPTIN 10/5 MG 30 F.C. TABS.", "فلوزيجليبتين 25/", None, "25/5 MG", "30", 474, 360),
    ("PEROLEAD 5 MG 10 ORAL DIS. TABS.", "PEROLEAD 5 MG 20 ORAL DIS. TABS.", "بيروليد", None, "5 MG", "10", 132, 46),
]

# أسعار على سجلات موجودة بالفعل (بدون إضافة سجل جديد)
PRICE_ONLY = [
    ("PEROLEAD 10 MG 10 ORAL DIS. TABS.", 182, 74),
    ("PEROLEAD 15 MG 10 ORAL DIS. TABS.", 220, 95),
]

SOURCES = [
    "قرار رئيس هيئة الدواء المصرية رقم 480 لسنة 2026 — https://www.edaegypt.gov.eg/media/rqeezbh5/480-2026-ar.pdf",
    "قائمة المستحضرات المخفّضة المنشورة ٢٤ ديسمبر ٢٠٢٦ (٣٧ مستحضرًا) — مطابقة في ٧ مصادر صحفية مصرية",
]
PEROLEAD_SOURCE = "المادة الفعالة Perolead = Mirogabalin — taypharmacies.com / gmedicalx.com / drugs.doseshq.com"


def dict_index(col, value):
    d = col["d"]
    if value in d:
        return d.index(value)
    d.append(value)
    return len(d) - 1


def decode(cols, i):
    return [(col[i] if isinstance(col, list) else col["d"][col["i"][i]]) for col in cols]


def drop_records(cols, names_to_drop):
    names = cols[0]
    idxs = [i for i, n in enumerate(names) if n in names_to_drop]
    for i in sorted(idxs, reverse=True):
        for col in cols:
            if isinstance(col, list):
                del col[i]
            else:
                del col["i"][i]
    return len(idxs)


def main():
    d = json.load(open("drugs.json", encoding="utf8"))
    cols = d["c"]
    names = cols[0]
    removed = drop_records(cols, set(DROP))
    added = []
    for new_name, template, ar, company, strength, pack, old, new in NEW_ROWS:
        if new_name in names:
            continue
        ti = names.index(template)
        row = decode(cols, ti)
        cols[0].append(new_name)
        cols[1].append(ar)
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
        names = cols[0]
        added.append(new_name)
    approved = json.load(open("prices-approved.json", encoding="utf8"))
    approved["approved"] = [a for a in approved["approved"] if a["name"] not in set(DROP)]
    have = {a["name"] for a in approved["approved"]}
    priced = [(n, o, v, ("PEROLEAD" in n)) for n, _t, _a, _c, _s, _p, o, v in NEW_ROWS] + \
             [(n, o, v, ("PEROLEAD" in n)) for n, o, v in PRICE_ONLY]
    for name, old, new, is_perolead in priced:
        if name in have:
            continue
        approved["approved"].append({
            "name": name, "old": old, "new": new,
            "verified": "2026-12-24", "verified_label": "ديسمبر ٢٠٢٦",
            "sources": SOURCES + ([PEROLEAD_SOURCE] if is_perolead else ["سجل الصنف الموجود في نفس القاعدة"]),
        })
        have.add(name)
    json.dump(d, open("drugs.json", "w", encoding="utf8"), ensure_ascii=False, separators=(", ", ": "))
    json.dump(approved, open("prices-approved.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    # تنظيف مجلد scripts/scripts الغلط لو موجود
    stray = os.path.join("scripts", "scripts")
    if os.path.isdir(stray):
        for f in os.listdir(stray):
            os.remove(os.path.join(stray, f))
        os.rmdir(stray)
    print("removed duplicates:", removed)
    print("added records:", len(added))
    for a in added:
        print("  +", a)
    subprocess.run([sys.executable, "scripts/prices_apply.py"], check=True)


if __name__ == "__main__":
    main()

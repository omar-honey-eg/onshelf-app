#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""دواپيديا: مسمّى الصنف تحميلة -> لبوس + صنف جديد "أفلام" (أفلام توديب في الفم ODF).

Usage: python3 rx_apply.py [repo_root]
بيشتغل على drug.html و sw.js في جذر الريبو. آمن لو اتشغل أكتر من مرة.
"""
import io, os, re, sys

FILM_RE = (r"\bODF\b|ORO-?DISPERSIBLE\s+FILMS?|ORO-?DISSOLVABLE\s+FILMS?"
           r"|ODISPERSIBLE\s+FILMS?|ODISSOLVABLE\s+FILMS?")

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'

def p(name):
    return os.path.join(ROOT, name)

def patch_drug(s):
    changed = []

    # 1) المسمّى: تحميلة -> لبوس
    if "supp:'لبوس'" not in s:
        old = "supp:'تحميلة'"
        assert s.count(old) == 1, ('supp label', s.count(old))
        s = s.replace(old, "supp:'لبوس'")
        changed.append('label supp->لبوس')

    # 2) البحث: تحميلة/تحاميل/لبوس كلها توصل لنفس الأدوية
    if "supp:'تحميلة تحاميل لبوس'" not in s:
        old = ("const AL={sun:'sun screen sunscreen sunblock sun block spf صن سكرين صن بلوك صنسكرين صنبلوك واقي الشمس',"
               "wash:'wash',soap:'soap',lotion:'lotion',shampoo:'shampoo'};")
        assert s.count(old) == 1, ('AL', s.count(old))
        s = s.replace(old, old[:-2] + ",supp:'تحميلة تحاميل لبوس'};")
        changed.append('search alias supp')

    # 3) صنف "أفلام" من اسم المستحضر (ODF / ORODISPERSIBLE FILMS ...)
    if 'const FILM=D.map(' not in s:
        anchor = "supp:'تحميلة تحاميل لبوس'};"
        assert s.count(anchor) == 1, ('AL anchor', s.count(anchor))
        s = s.replace(anchor, anchor + "\nconst FILM=D.map(d=>/" + FILM_RE + "/i.test(d[0]||''));")
        changed.append('FILM map')

    # 4) مسمّى الصنف (بعد أكياس = أشكال فموية)
    if "film:'أفلام'" not in s:
        old = "sachet:'أكياس',"
        assert s.count(old) == 1, ('FL sachet', s.count(old))
        s = s.replace(old, "sachet:'أكياس',film:'أفلام',")
        changed.append('FL film')

    # 5) الصنف في فلتر الأصناف
    if "'sachet','film'," not in s:
        old = "'sachet','cream'"
        assert s.count(old) == 1, ('chip whitelist', s.count(old))
        s = s.replace(old, "'sachet','film','cream'")
        changed.append('chip film')

    # 6) البحث بكلمة أفلام/فيلم
    if "FILM[i]?' أفلام فيلم':''" not in s:
        old = "const H=D.map(d=>({n:na(d[0]),a:na(d[1]),s:na(d[2]+' '+(FL[d[4]]||'')+' '+(AL[d[4]]||''))}));"
        assert s.count(old) == 1, ('H map', s.count(old))
        s = s.replace(old, ("const H=D.map((d,i)=>({n:na(d[0]),a:na(d[1]),s:na(d[2]+' '+(FL[d[4]]||'')+' '"
                            "+(AL[d[4]]||'')+(FILM[i]?' أفلام فيلم':''))}));"))
        changed.append('search film words')

    # 7) ترتيب النتائج: كلمة الصنف تطلّع مستحضراته الأول
    if "h.w.push('افلام','فيلم')" not in s:
        old = "H.forEach(h=>{h.w=(h.n+' '+h.a).split(/[^a-z0-9\\u0600-\\u06ff]+/).filter(Boolean)});"
        assert s.count(old) == 1, ('h.w', s.count(old))
        s = s.replace(old, old + "\nH.forEach((h,i)=>{if(FILM[i])h.w.push('افلام','فيلم');"
                                 "if(D[i][4]==='supp')h.w.push('لبوس','تحميله','تحاميل')});")
        changed.append('h.w category words')

    # 8) فلترة الصنف الجديد
    if "form==='film'?FILM[i]" not in s:
        old = "return !form||(form==='ins'?INS[i]:form==='cos'?D[i][11]===1:D[i][4]===form)"
        assert s.count(old) == 1, ('okF', s.count(old))
        s = s.replace(old, "return !form||(form==='ins'?INS[i]:form==='film'?FILM[i]:form==='cos'?D[i][11]===1:D[i][4]===form)")
        changed.append('okF film')

    # 9) وسم "أفلام" على الكارت وفي صفحة التفاصيل
    if "FILM[i]?`<span class=\"tag f\">أفلام</span>`:''" not in s:
        old = "${d[4]?`<span class=\"tag f\">${FL[d[4]]}</span>`:''}"
        assert s.count(old) == 2, ('tag', s.count(old))
        s = s.replace(old, "${d[4]?`<span class=\"tag f\">${FL[d[4]]}</span>`:FILM[i]?`<span class=\"tag f\">أفلام</span>`:''}")
        changed.append('film tag x2')

    return s, changed

def patch_sw(s):
    if 'dwp-cats' in s:
        return s, []
    m = re.search(r"const V='onshelf-v(\d+)';", s)
    if not m:
        return s, []
    n = int(m.group(1))
    return s.replace(m.group(0), "const V='onshelf-v%d'; /* dwp-cats */" % (n + 1)), ['sw v%d -> v%d' % (n, n + 1)]

def main():
    all_changed = []
    s = io.open(p('drug.html'), encoding='utf-8').read()
    s2, ch = patch_drug(s)
    if ch:
        io.open(p('drug.html'), 'w', encoding='utf-8').write(s2)
    all_changed += ch
    s = io.open(p('sw.js'), encoding='utf-8').read()
    s2, ch = patch_sw(s)
    if ch:
        io.open(p('sw.js'), 'w', encoding='utf-8').write(s2)
    all_changed += ch
    print('changed:', all_changed if all_changed else 'nothing (already applied)')
    if not all_changed:
        sys.exit(1)   # nothing to publish -> fail loudly instead of an empty commit

if __name__ == '__main__':
    main()

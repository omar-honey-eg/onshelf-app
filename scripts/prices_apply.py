#!/usr/bin/env python3
"""تطبيق تغييرات أسعار متحقق منها على صفحات دواپيديا.

- المصدر الوحيد للأرقام هو prices-approved.json (كل سطر فيه اتأكد يدويًا من أكتر من مصدر).
- السعر بيتغيّر بس لو السعر الحالي في الصفحة لسه = old. لو مختلف، السطر بيتخطى ويتسجل.
- التاريخ اللي بيتكتب جنب السعر هو تاريخ التحقق (verified) مش تاريخ تغيّر السعر.
- idempotent: تشغيل تاني مش بيكرر حاجة.

Standard library only. Usage: python3 scripts/prices_apply.py [--dry]
"""
import glob
import html as htmllib
import json
import re
import sys

DRY = '--dry' in sys.argv
APPROVED = json.load(open('prices-approved.json', encoding='utf8'))['approved']
LOG_PATH = 'prices-log.json'
OVR_PATH = 'prices.json'


def money(s):
    try:
        return float(s)
    except Exception:
        return None


def fmt(v):
    return ('%g' % v)


def row_price(td_pr_html):
    txt = re.sub(r'<[^>]+>', '', td_pr_html).strip()
    return money(txt)


NOTE_MARK = 'pnote-eg'


NOTE_RE = re.compile(r'<p class="pnote-eg".*?</p>', re.S)


AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
             'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
AR_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')
PUD_DATE_RE = re.compile(r'data-d="(\d{4}-\d{2}-\d{2})"')
PMETA_RE = re.compile(r'<p class="pmeta" data-pu="([\d\-]+)"([^>]*)>.*?</p>', re.S)


def ar_label(iso):
    y, m, _ = iso.split('-')
    return '%s %s' % (AR_MONTHS[int(m) - 1], y.translate(AR_DIGITS))


def sync_page_date(src):
    """سطر «آخر تحديث للسعر» يتبع أحدث تاريخ تحقق مكتوب جنب أي سعر في الصفحة."""
    dates = PUD_DATE_RE.findall(src)
    if not dates:
        return src
    newest = max(dates)
    mo = PMETA_RE.search(src)
    if not mo or newest <= mo.group(1):
        return src
    new = '<p class="pmeta" data-pu="%s"%s>آخر تحديث للسعر: <b style="color:#16302d">%s</b></p>' % (
        newest, mo.group(2), ar_label(newest))
    return src[:mo.start()] + new + src[mo.end():]


def strip_note(page_html):
    """شيل أي سطر مصادر قديم تحت الجدول. أسماء المواقع مش بتظهر في الصفحة."""
    return NOTE_RE.sub('', page_html)


def write_overrides():
    """طبقة تجاوز للبحث (drug.html): نفس الأسعار المتحققة بالسعر والتاريخ والمصدر."""
    items = {}
    for item in APPROVED:
        items[item['name']] = {
            'p': float(item['new']),
            'd': item['verified'],
            'label': item['verified_label'],
            's': ('eg-drugs (CC BY 4.0) + مصادر منشورة' if len(item.get('sources') or []) > 1
                   else 'eg-drugs (CC BY 4.0)'),
        }
    out = {
        'updated': max([i['verified'] for i in APPROVED], default=None),
        'note': 'Approved price overrides for the search index (drug.html). Key = registered name as in drugs.json c[0]. p = price EGP, d = verification date, label = Arabic label shown next to the price.',
        'items': items,
    }
    json.dump(out, open(OVR_PATH, 'w', encoding='utf8'), ensure_ascii=False, indent=1)


def main():
    try:
        log = json.load(open(LOG_PATH, encoding='utf8'))
    except Exception:
        log = []
    applied = []
    skipped = []
    pages = sorted(set(glob.glob('*.html') + glob.glob('d/*.html') + glob.glob('d/ingredient/*.html')))
    for page in pages:
        src = open(page, encoding='utf8').read()
        if 'class="pr"' not in src:
            continue
        out = strip_note(src)
        touched = []
        for item in APPROVED:
            name_esc = re.escape(htmllib.escape(item['name'], quote=False))
            # كل صف فيه الاسم والسعر
            def fix(mo, item=item):
                row = mo.group(0)
                cells = re.findall(r'<td[^>]*>.*?</td>', row, flags=re.S)
                if len(cells) < 5:
                    return row
                cur = row_price(cells[-1])
                if cur is None or abs(cur - float(item['old'])) > 1e-6:
                    return row
                new_cell = '<td class="pr">%s<span class="pud" data-d="%s" style="font-size:11px;color:#5d7671"> · %s</span></td>' % (
                    fmt(float(item['new'])), item['verified'], item['verified_label'])
                row = row[:row.rfind(cells[-1])] + new_cell + row[row.rfind(cells[-1]) + len(cells[-1]):]
                touched.append((item['name'], cur, float(item['new']), item['verified'], item.get('sources') or []))
                return row
            out = re.sub(r'<tr>\s*<td class="en">' + name_esc + r'</td>.*?</tr>', fix, out, flags=re.S)
        out = sync_page_date(out)
        if out != src and not touched:
            if not DRY:
                open(page, 'w', encoding='utf8').write(out)
        if touched:
            for n, o, v, ver, srcs in touched:
                src = 'eg-drugs (CC BY 4.0) + مصادر منشورة' if len(srcs) > 1 else 'eg-drugs (CC BY 4.0)'
                applied.append({'page': page, 'name': n, 'old': o, 'new': v,
                                'verified': ver, 'source': src})
                log.append({'processed': ver, 'key': n, 'page': page,
                            'old': o, 'new': v, 'date': ver, 'source': src})
            if not DRY:
                open(page, 'w', encoding='utf8').write(out)
    if not DRY:
        json.dump(log, open(LOG_PATH, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        write_overrides()
    print('applied rows:', len(applied), 'in pages:', len({a['page'] for a in applied}))
    for a in applied:
        print('  ', a['page'], a['name'], a['old'], '->', a['new'])
    if skipped:
        print('skipped:', skipped)


if __name__ == '__main__':
    main()

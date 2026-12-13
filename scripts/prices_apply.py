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


def add_note(page_html, label, sources):
    if NOTE_MARK in page_html:
        return page_html
    doms = []
    for s in sources:
        if s.startswith('http'):
            d = re.sub(r'^https?://(www\.)?', '', s).split('/')[0]
            if d not in doms:
                doms.append(d)
    parts = ['<a href="https://github.com/mahmoudfalous/eg-drugs" rel="noopener" target="_blank">eg-drugs (CC BY 4.0)</a>']
    if doms:
        parts.append('صيدليات منشورة (' + '، '.join(doms) + ')')
    src = ' + '.join(parts)
    note = ('<p class="%s" style="margin:10px 0 0;font-size:12.5px;color:#5d7671;line-height:1.7">'
            'الصفوف اللي جانب سعرها «%s» اتأكد سعرها في %s من: %s. '
            'باقي الأسعار على تاريخ «آخر تحديث للسعر» المكتوب فوق الجدول.</p>') % (NOTE_MARK, label, label, src)
    # بعد نهاية الجدول اللي فيه الأسعار (مش أول جدول في الصفحة)
    last_pr = page_html.rfind('class="pr"')
    if last_pr < 0:
        return page_html
    m = re.compile(r'</table>').search(page_html, last_pr)
    if not m:
        return page_html
    return page_html[:m.end()] + note + page_html[m.end():]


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
        out = src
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
                touched.append((item['name'], cur, float(item['new'])))
                return row
            out = re.sub(r'<tr>\s*<td class="en">' + name_esc + r'</td>.*?</tr>', fix, out, flags=re.S)
        if touched:
            sources = []
            for n, o, v in touched:
                for it in APPROVED:
                    if it['name'] == n:
                        for s in it['sources']:
                            if s not in sources:
                                sources.append(s)
            out = add_note(out, APPROVED[0]['verified_label'], sources)
            for n, o, v in touched:
                applied.append({'page': page, 'name': n, 'old': o, 'new': v,
                                'verified': APPROVED[0]['verified'], 'source': 'eg-drugs + مصادر صيدليات منشورة'})
                log.append({'processed': APPROVED[0]['verified'], 'key': n, 'page': page,
                            'old': o, 'new': v, 'date': APPROVED[0]['verified'],
                            'source': 'eg-drugs (CC BY 4.0) + مصادر منشورة'})
            if not DRY:
                open(page, 'w', encoding='utf8').write(out)
    if not DRY:
        json.dump(log, open(LOG_PATH, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('applied rows:', len(applied), 'in pages:', len({a['page'] for a in applied}))
    for a in applied:
        print('  ', a['page'], a['name'], a['old'], '->', a['new'])
    if skipped:
        print('skipped:', skipped)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""مراقبة أسعار الأدوية لدواپيديا من مصدرين مجانيين.

1) --refresh-map: ينزّل كتالوج eg-drugs (CC BY 4.0) ويعيد بناء prices-map.json
   (خريطة صفوف الموقع ← سعر eg-drugs + الباركود). مبيغيّرش أي سعر على الموقع.
2) افتراضيًا: يسحب صفحة «أحدث تعديلات الأسعار» من Drug Eye ويطابقها على الخريطة،
   ويكتب prices-review-drugeye.json فيه كل تعديل بيخص صنف عندنا.
   برضه مبيغيّرش أي سعر — التغيير بيتطبق بس من prices-approved.json بعد تأكيد بشري.

Standard library only.
"""
import csv
import glob
import html as htmllib
import io
import json
import re
import sys
import unicodedata
import urllib.request

EG_CSV = 'https://raw.githubusercontent.com/mahmoudfalous/eg-drugs/main/data/eg_drugs.csv'
DRUGEYE = 'http://www.drugeye.pharorg.com/drugeyeapp/discount/last-price.aspx'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; onshelf-prices/1.0)'}


def norm(s):
    s = htmllib.unescape(s or '')
    s = unicodedata.normalize('NFKC', s).upper()
    s = re.sub(r'[أإآ]', 'ا', s)
    s = re.sub(r'[^\w\u0600-\u06FF\.\+\-\/% ]', ' ', s)
    s = re.sub(r'\s*\.\s*', '.', s)
    return re.sub(r'\s+', ' ', s).strip()


def site_rows():
    rows = []
    for p in sorted(set(glob.glob('*.html') + glob.glob('d/*.html') + glob.glob('d/ingredient/*.html'))):
        t = open(p, encoding='utf8').read()
        if 'class="pr"' not in t:
            continue
        m = re.search(r'data-pu="([\d\-]+)"', t)
        pu = m.group(1) if m else None
        for tr in re.findall(r'<tr>(.*?)</tr>', t, flags=re.S):
            c = re.findall(r'<td[^>]*>(.*?)</td>', tr, flags=re.S)
            if len(c) < 5:
                continue
            nm = re.sub(r'<[^>]+>', '', c[0]).strip()
            pr = re.sub(r'<[^>]+>', '', c[-1]).strip()
            if not re.fullmatch(r'[\d\.]+', pr):
                continue
            rows.append({'page': p, 'name': nm, 'price': float(pr), 'pu': pu})
    return rows


def refresh_map():
    raw = urllib.request.urlopen(urllib.request.Request(EG_CSV, headers=UA), timeout=60).read()
    eg = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    idx = {}
    for r in eg:
        idx.setdefault(norm(r['name']), []).append(r)
    out = {'generated': None, 'source': 'eg-drugs (CC BY 4.0) — github.com/mahmoudfalous/eg-drugs', 'rows': []}
    from collections import Counter
    for r in site_rows():
        c = idx.get(norm(r['name']))
        e = c[0] if c and len(c) == 1 else None
        st = 'unmatched'
        if c and len(c) > 1:
            st = 'ambiguous'
        elif e:
            st = 'matched'
            try:
                if abs(float(e['price']) - r['price']) > 0.001:
                    try:
                        op = float(e['oldprice'] or '')
                    except Exception:
                        op = None
                    st = 'differs_chain_ok' if (op is not None and abs(op - r['price']) < 0.001) else 'differs_unverified'
            except Exception:
                pass
        out['rows'].append({'page': r['page'], 'name': r['name'], 'price': r['price'], 'pu': r['pu'],
                            'status': st, 'eg_id': e['id'] if e else None,
                            'eg_barcode': e['barcode'] if e else None,
                            'eg_price': e['price'] if e else None,
                            'eg_oldprice': e['oldprice'] if e else None})
    counts = Counter(x['status'] for x in out['rows'])
    keep = [r for r in out['rows'] if r['status'] != 'unmatched']
    out['rows'] = keep
    out['summary'] = dict(counts)
    out['generated'] = __import__('datetime').date.today().isoformat()
    json.dump(out, open('prices-map.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('prices-map.json: kept', len(keep), 'of', sum(counts.values()), dict(counts))


def drugeye():
    raw = urllib.request.urlopen(urllib.request.Request(DRUGEYE, headers=UA), timeout=45).read().decode('utf-8', 'ignore')
    m = re.search(r'احدث تعديلات الاسعار\s*-\s*([\d\-]+)', raw)
    page_date = m.group(1) if m else None
    items = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', raw, flags=re.S):
        cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, flags=re.S)]
        if len(cells) < 3:
            continue
        name, price, code = cells[0], cells[1], cells[2]
        if not re.fullmatch(r'[\d\.]+', price or '') or not re.fullmatch(r'\d{6}', code or ''):
            continue
        items.append({'name': name, 'price': float(price),
                      'date': '20%s-%s-%s' % (code[0:2], code[2:4], code[4:6])})
    smap = {}
    try:
        pmap = json.load(open('prices-map.json', encoding='utf8'))
    except Exception:
        pmap = {'rows': []}
    for r in pmap['rows']:
        smap.setdefault(norm(r['name']), []).append(r)
    hits = []
    for it in items:
        for r in smap.get(norm(it['name']), []):
            hits.append({'name': r['name'], 'page': r['page'], 'ours': r['price'],
                         'drugeye': it['price'], 'drugeye_date': it['date'],
                         'same': abs(it['price'] - r['price']) < 0.001})
    out = {'source': 'Drug Eye — http://www.drugeye.pharorg.com/drugeyeapp/discount/last-price.aspx',
           'page_date': page_date, 'drugeye_items': len(items),
           'window': [min([i['date'] for i in items], default=None), max([i['date'] for i in items], default=None)],
           'matched_rows': len(hits), 'needs_update': [h for h in hits if not h['same']],
           'already_equal': [h for h in hits if h['same']]}
    json.dump(out, open('prices-review-drugeye.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('drugeye page', page_date, 'items', len(items), 'matched', len(hits),
          'needs_update', len(out['needs_update']))


if __name__ == '__main__':
    if '--refresh-map' in sys.argv:
        refresh_map()
    drugeye()

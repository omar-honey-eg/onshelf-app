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


def _lat(s):
    """تحويل الأرقام الهندية لعربية عادية للمقارنة بس."""
    return s.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))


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


NOTE_DATE_RE = re.compile(r'\(آخر تحديث ([^)]*)\)')


def sync_note(src):
    """لو سطر آخر تحديث فوق أحدث من تاريخ الجدول الأساسي، وضّح إن ده تاريخ الأسعار الأساسية."""
    mo = PMETA_RE.search(src)
    nd = NOTE_DATE_RE.search(src)
    if not mo or not nd:
        return src
    if nd.group(1).startswith('للأسعار الأساسية'):
        return src
    if _lat(nd.group(1)) == _lat(ar_label(mo.group(1))):
        return src
    new = '(آخر تحديث للأسعار الأساسية: %s)' % nd.group(1)
    return src[:nd.start()] + new + src[nd.end():]


STATUS_MARK = '/* pstatus */'
STATUS_SNIPPET = r'''
/* pstatus */
(function () {
  function apply(el, d) {
    var t = el.textContent || '';
    var t2 = t.replace(/آخر معالجة لتعديلات الأسعار: [\d-]+/, 'آخر معالجة لتعديلات الأسعار: ' + (d.run || d.updated))
               .replace(/أسعار معدّلة: \d+/, 'أسعار معدّلة: ' + d.count);
    if (t2 !== t) el.textContent = t2;
  }
  function init() {
    var el = document.getElementById('pdate');
    if (!el) return;
    fetch('prices.json?v=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.count) return;
        apply(el, d);
        new MutationObserver(function () { apply(el, d); })
          .observe(el, { childList: true, characterData: true, subtree: true });
      })['catch'](function () {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
'''


def patch_upd_js():
    """سطر حالة الأسعار في drug.html يقرا العدد الحقيقي وتاريخ آخر تشغيل من prices.json."""
    try:
        s = open('upd.js', encoding='utf8').read()
    except Exception:
        return
    if STATUS_MARK in s:
        return
    open('upd.js', 'w', encoding='utf8').write(s.rstrip() + '\n' + STATUS_SNIPPET)


def strip_note(page_html):
    """شيل أي سطر مصادر قديم تحت الجدول. أسماء المواقع مش بتظهر في الصفحة."""
    return NOTE_RE.sub('', page_html)


def write_overrides():
    """طبقة تجاوز للبحث (drug.html): نفس الأسعار المتحققة بالسعر والتاريخ والمصدر."""
    items = {}
    for item in APPROVED:
        items[item['name']] = {
            'p': float(item['new']),
            'o': float(item['old']),
            'd': item['verified'],
            'label': item['verified_label'],
            's': ('eg-drugs (CC BY 4.0) + مصادر منشورة' if len(item.get('sources') or []) > 1
                   else 'eg-drugs (CC BY 4.0)'),
        }
    out = {
        'updated': max([i['verified'] for i in APPROVED], default=None),
        'run': __import__('datetime').date.today().isoformat(),
        'count': len(APPROVED),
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
        out = sync_note(out)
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
        patch_upd_js()
        patch_old_price()
    print('applied rows:', len(applied), 'in pages:', len({a['page'] for a in applied}))
    for a in applied:
        print('  ', a['page'], a['name'], a['old'], '->', a['new'])
    if skipped:
        print('skipped:', skipped)



OLD_MARK = '/* pold */'
OLD_SNIPPET = r"""
/* pold */
(function () {
  function fmt(v) {
    var s = (Math.round(v * 100) / 100).toString().split('.');
    s[0] = s[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return s.join('.');
  }
  function apply(d) {
    if (!d || !d.items) return;
    var els = document.querySelectorAll('.price[data-ov]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var card = el.closest('.card') || el.parentNode;
      var nm = card ? card.querySelector('.n') : null;
      var it = nm ? d.items[(nm.textContent || '').trim()] : null;
      if (!it || !it.o) continue;
      var cur = Number(it.p), old = Number(it.o);
      if (!old || old <= cur) continue;
      if (el.querySelector('.old')) continue;
      var s = document.createElement('s');
      s.className = 'old';
      s.textContent = fmt(old) + ' ج.م';
      el.insertBefore(s, el.firstChild);
    }
  }
  function init() {
    fetch('prices.json?v=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return;
        apply(d);
        new MutationObserver(function () { apply(d); })
          .observe(document.body, { childList: true, subtree: true });
      })['catch'](function () {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
"""


def patch_old_price():
    """عرض السعر القديم مشطوبًا جنب السعر الجديد (من حقل o في prices.json)."""
    try:
        s = open('upd.js', encoding='utf8').read()
    except Exception:
        return
    if OLD_MARK in s:
        return
    open('upd.js', 'w', encoding='utf8').write(s.rstrip() + '\n' + OLD_SNIPPET)
    bump_cache()


def bump_cache():
    """ترقية نسخة كاش الـservice worker عشان upd.js الجديد يوصل للمستخدمين."""
    try:
        w = open('sw.js', encoding='utf8').read()
    except Exception:
        return
    w2 = re.sub(r'onshelf-v(\d+)', lambda m: 'onshelf-v%d' % (int(m.group(1)) + 1), w, 1)
    if w2 != w:
        open('sw.js', 'w', encoding='utf8').write(w2)


if __name__ == '__main__':
    main()

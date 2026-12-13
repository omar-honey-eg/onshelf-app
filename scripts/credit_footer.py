#!/usr/bin/env python3
"""إضافة سطر إسناد قاعدة eg-drugs (CC BY 4.0) في فوتر صفحات دواپيديا.

سطر واحد صغير في الفوتر بس — مفيش أسماء مواقع تانية في الصفحة.
idempotent: بيستبدل السطر القديم بالنسخة الحالية بدل ما يكرره.
Usage: python3 scripts/credit_footer.py
"""
import glob
import re

CREDIT = ('<p class="credit-eg" style="font-size:12px;opacity:.85">بيانات الأسعار الأساسية: '
          '<a href="https://github.com/mahmoudfalous/eg-drugs" rel="noopener" target="_blank">'
          'Egyptian Drug Database (eg-drugs) by Mahmoud Mohamed</a> — رخصة CC BY 4.0.</p>')
MARK = 'credit-eg'
OLD_RE = re.compile(r'<p class="credit-eg".*?</p>', re.S)


def main():
    pages = sorted(set(glob.glob('*.html') + glob.glob('d/*.html') + glob.glob('d/ingredient/*.html')))
    added = 0
    refreshed = 0
    for p in pages:
        s = open(p, encoding='utf8').read()
        if MARK in s:
            if OLD_RE.search(s) and CREDIT not in s:
                s = OLD_RE.sub(CREDIT, s, count=1)
                open(p, 'w', encoding='utf8').write(s)
                refreshed += 1
            continue
        if 'class="pr"' not in s and p not in ('index.html', 'drug.html', 'd/index.html', 'privacy.html', 'otc.html'):
            continue
        if '</footer>' not in s:
            continue
        open(p, 'w', encoding='utf8').write(s.replace('</footer>', CREDIT + '\n</footer>', 1))
        added += 1
    print('credit added to', added, 'pages, refreshed', refreshed)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""إضافة سطر إسناد قاعدة eg-drugs (CC BY 4.0) في فوتر صفحات دواپيديا.

idempotent: لو السطر موجود، مش بيتكرر.
Usage: python3 scripts/credit_footer.py
"""
import glob
import re

CREDIT = ('<p class="credit-eg">بيانات الأسعار الأساسية: '
          '<a href="https://github.com/mahmoudfalous/eg-drugs" rel="noopener" target="_blank">'
          'Egyptian Drug Database (eg-drugs) by Mahmoud Mohamed</a> — رخصة CC BY 4.0.</p>')
MARK = 'credit-eg'


def main():
    pages = sorted(set(glob.glob('*.html') + glob.glob('d/*.html') + glob.glob('d/ingredient/*.html')))
    done = []
    for p in pages:
        s = open(p, encoding='utf8').read()
        if MARK in s:
            continue
        if 'class="pr"' not in s and p not in ('index.html', 'drug.html', 'd/index.html', 'privacy.html', 'otc.html'):
            continue
        if '</footer>' not in s:
            continue
        s2 = s.replace('</footer>', CREDIT + '\n</footer>', 1)
        open(p, 'w', encoding='utf8').write(s2)
        done.append(p)
    print('credit added to', len(done), 'pages')


if __name__ == '__main__':
    main()

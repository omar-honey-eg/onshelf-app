#!/usr/bin/env python3
"""يضيف شارة "للصيادلة والصيدليات بس" + تنبيه أول فتح لكل صفحات دواپيديا.
بيشتغل في جذر الريبو. آمن يتشغل أكتر من مرة (بيتخطى الملفات المضافة قبل كده)."""
import re, os, sys

CSS = """/* ===== شارة وتنبيه الصيادلة ===== */
.rxrow{display:flex;justify-content:center;margin-top:12px}
.rxbadge{display:inline-flex;align-items:center;gap:6px;border:1px solid rgba(255,255,255,.55);background:rgba(255,255,255,.14);color:#fff;border-radius:20px;padding:5px 11px;font-size:12px;font-weight:700;line-height:1.5;cursor:pointer;font-family:inherit;-webkit-tap-highlight-color:transparent}
.rxbadge svg{width:13px;height:13px;flex:0 0 auto}
.rxbadge:active{transform:scale(.97)}
.rxbadge.dark{border-color:#bcd8d3;background:#e9f5f2;color:#0b5c56}
#rxm{position:fixed;inset:0;z-index:9999;display:none;align-items:center;justify-content:center;padding:18px;background:rgba(9,32,29,.55)}
#rxm.open{display:flex}
#rxm .bx{background:#fff;color:#16302d;border-radius:20px;width:100%;max-width:380px;padding:20px 18px 16px;box-shadow:0 18px 50px rgba(0,0,0,.28);line-height:1.85;text-align:right;font-family:system-ui,-apple-system,"Segoe UI",Tahoma,"Noto Sans Arabic",Arial,sans-serif}
#rxm .ic{width:44px;height:44px;border-radius:13px;background:#e9f5f2;color:#0f766e;display:grid;place-items:center;margin-bottom:12px}
#rxm .ic svg{width:24px;height:24px}
#rxm h3{margin:0 0 8px;font-size:17px;font-weight:800;color:#0b3b36}
#rxm p{margin:0 0 14px;font-size:13.5px;color:#3d5551}
#rxm .ok{display:block;width:100%;background:#0f766e;color:#fff;border:0;border-radius:12px;padding:13px;font-size:16px;font-weight:700;font-family:inherit;cursor:pointer}
#rxm .ok:active{background:#0b5c56}
#rxm .fine{display:block;margin-top:9px;font-size:11.5px;color:#8aa19c;text-align:center}
.brand .rxb1{margin:7px 0 0;font-size:15px;font-weight:700;opacity:.96;line-height:1.4}
.brand .rxb2{margin:1px 0 0;font-size:12.5px;opacity:.82;line-height:1.45}
"""

SHIELD = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l7 3v6c0 4.4-3 7.6-7 9-4-1.4-7-4.6-7-9V6l7-3z"/><path d="M9.2 12h5.6M12 9.2v5.6"/></svg>'

def badge(dark=False):
    cls = 'rxbadge dark' if dark else 'rxbadge'
    return ('<button class="%s" type="button" onclick="rxOpen()" title="التطبيق للصيادلة والصيدليات">'
            '%s<span>للصيادلة والصيدليات</span></button>' % (cls, SHIELD))

MODAL = ('<div id="rxm" role="dialog" aria-modal="true" aria-labelledby="rxmt"><div class="bx">'
         '<div class="ic">%s</div>'
         '<h3 id="rxmt">للصيادلة والصيدليات</h3>'
         '<p>دواپيديا أداة شغل جوه الصيدلية: أسماء وأسعار وتصنيف قانوني. مش بديل عن تشخيص أو علاج. لو انت مش صيدلي، اسأل صيدلي أو دكتور قبل ما تاخد دواء.</p>'
         '<button class="ok" type="button" onclick="rxClose()">فاهم</button>'
         '<span class="fine">التنبيه بيظهر مرة واحدة. تقدر تفتحه تاني من الشارة اللي فوق.</span>'
         '</div></div>') % SHIELD

JS = """<script>
(function(){var K='rx-pharm-ack-v1',m=document.getElementById('rxm');
function set(){try{localStorage.setItem(K,'1')}catch(e){}}
window.rxOpen=function(){m.classList.add('open')};
window.rxClose=function(){m.classList.remove('open');set()};
m.addEventListener('click',function(e){if(e.target===m)window.rxClose()});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&m.classList.contains('open'))window.rxClose()});
var seen=false;try{seen=!!localStorage.getItem(K)}catch(e){}
if(!seen)setTimeout(window.rxOpen,400);
})();
</script>
"""

def once(html, old, new, label):
    n = html.count(old)
    if n != 1:
        raise SystemExit('anchor %s matched %d times in %s' % (label, n, label))
    return html.replace(old, new, 1)

def a_index(html, dark=False):
    html = once(html, '<p>أربع أدوات دوائية في مكان واحد</p>',
                '<p class="rxb1">لكل صيادلة مصر</p>\n          <p class="rxb2">أربع أدوات دوائية في مكان واحد</p>',
                'index subtitle')
    return once(html, '\n  </header>',
                '\n    <div class="wrap">\n      ' + badge() + '\n    </div>\n  </header>',
                'index header')

def a_drug(html):
    return once(html, '</header>', '<div class="rxrow">' + badge() + '</div></header>', 'drug.html')

def a_plain(html):
    return once(html, '</header>', '<div class="rxrow">' + badge() + '</div>\n</header>', 'plain')

def a_privacy(html):
    return once(html, '</header>', '<div style="margin-top:10px">' + badge() + '</div>\n</header>', 'privacy.html')

def a_eda(html):
    m = re.search(r'(<p class="sub">منشورات[^<]*</p>)', html)
    if not m:
        raise SystemExit('eda anchor not found')
    ins = m.group(1) + '\n  <div class="rxrow" style="justify-content:flex-start;margin:8px 0 0">' + badge(True) + '</div>'
    return html.replace(m.group(1), ins, 1)

PAGES = [('index.html', a_index), ('drug.html', a_drug), ('otc.html', a_plain),
         ('quiz.html', a_plain), ('privacy.html', a_privacy), ('eda.html', a_eda)]

def main(root='.'):
    changed = []
    for name, fn in PAGES:
        p = os.path.join(root, name)
        html = open(p, encoding='utf-8').read()
        if 'rx-pharm-ack-v1' in html:
            print('skip (already patched):', name)
            continue
        html = fn(html)
        i = html.rfind('</style>')
        html = html[:i] + CSS + html[i:]
        j = html.rfind('</body>')
        html = html[:j] + MODAL + '\n' + JS + html[j:]
        open(p, 'w', encoding='utf-8').write(html)
        changed.append(name)
        print('patched:', name)
    sw = os.path.join(root, 'sw.js')
    s = open(sw, encoding='utf-8').read()
    m = re.search(r"const V='onshelf-v(\d+)';", s)
    if m:
        nv = int(m.group(1)) + 1
        s = s.replace(m.group(0), "const V='onshelf-v%d';" % nv)
        open(sw, 'w', encoding='utf-8').write(s)
        print('sw cache ->', 'onshelf-v%d' % nv)
    print('done, changed:', changed)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')

import io, sys
def rep(s, old, new):
    n = s.count(old)
    if n != 1:
        sys.exit('anchor count %d for %r' % (n, old[:70]))
    return s.replace(old, new)

p = 'drug.html'
s = io.open(p, encoding='utf-8').read()
s = rep(s, '</button></span></div>\n<div class="pan bar" id="chips" hidden></div>',
        '</button></span><span class="grp" id="lgg"><button class="chip" id="lgb" type="button">\u0623\u0644\u0648\u0627\u0646 \u0627\u0644\u062c\u062f\u0627\u0648\u0644 \u25be</button></span></div>\n<div class="pan bar" id="chips" hidden></div>')
s = rep(s, '<div id="lg"><b>', '<div class="pan" id="lg" hidden><b>')
s = rep(s, "$('catb').onclick=()=>{chips.hidden=!chips.hidden;if(!chips.hidden)$('prp').hidden=true};",
        "$('catb').onclick=()=>{chips.hidden=!chips.hidden;if(!chips.hidden){$('prp').hidden=true;$('lg').hidden=true}};")
s = rep(s, "$('prb').onclick=()=>{$('prp').hidden=!$('prp').hidden;if(!$('prp').hidden)chips.hidden=true};",
        "$('prb').onclick=()=>{$('prp').hidden=!$('prp').hidden;if(!$('prp').hidden){chips.hidden=true;$('lg').hidden=true}};\n$('lgb').onclick=()=>{$('lg').hidden=!$('lg').hidden;if(!$('lg').hidden){chips.hidden=true;$('prp').hidden=true}};")
io.open(p, 'w', encoding='utf-8').write(s)

q = 'sw.js'
t = io.open(q, encoding='utf-8').read()
if t.count("const V='onshelf-v26';") != 1:
    sys.exit('sw anchor missing')
io.open(q, 'w', encoding='utf-8').write(t.replace("const V='onshelf-v26';", "const V='onshelf-v27';"))
print('ok')

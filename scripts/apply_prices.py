#!/usr/bin/env python3
"""Apply APPROVED price changes. Usage: apply_prices.py approved.json
approved.json = [{"key":"name|strength|form|pack","price":12.5,"date":"YYYY-MM-DD","source":"...","suggested_by":"form row N"}]
Only run after the owner's explicit approval. Updates prices.json (+ top-level 'updated'), appends prices-log.json, and bumps sw.js cache."""
import json,re,sys,datetime
a=json.load(open(sys.argv[1],encoding='utf8'))
P=json.load(open('prices.json',encoding='utf8'));L=json.load(open('prices-log.json',encoding='utf8'))
s=open('drug.html',encoding='utf8').read()
D=json.loads(re.search(r'const D=(\[\[.*?\]\]);\nconst FL',s,re.S).group(1))
keys={'|'.join([d[0],d[5] or '',d[4] or '',d[6] or '']):d for d in D}
today=datetime.date.today().isoformat()
for x in a:
    k=x['key']; assert k in keys,'unknown key '+k
    old=P['items'].get(k,{}).get('p',keys[k][7])
    base=keys[k][7]
    P['items'][k]={'o':P['items'].get(k,{}).get('o',base),'p':float(x['price']),'d':x['date'],'s':x.get('source','')}
    L.append({'processed':today,'key':k,'old':old,'new':float(x['price']),'date':x['date'],'source':x.get('source',''),'ref':x.get('suggested_by','')})
P['updated']=today
json.dump(P,open('prices.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
json.dump(L,open('prices-log.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
w=open('sw.js',encoding='utf8').read()
w=re.sub(r"onshelf-v(\d+)",lambda m:'onshelf-v%d'%(int(m.group(1))+1),w,1)
open('sw.js','w',encoding='utf8').write(w)
print('applied',len(a))

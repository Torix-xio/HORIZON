import json, urllib.request, urllib.parse, xml.etree.ElementTree as ET, datetime, concurrent.futures, pathlib, html, re
from html.parser import HTMLParser
class Images(HTMLParser):
 def __init__(self): super().__init__(); self.url=''
 def handle_starttag(self, tag, attrs):
  if tag=='img' and not self.url:
   u=dict(attrs).get('src','')
   if u.startswith('https://'): self.url=u

def image_for(x):
 for child in x.iter():
  if child.tag.split('}')[-1] in ('thumbnail','content','enclosure'):
   u=child.get('url',''); typ=child.get('type',''); medium=child.get('medium','')
   if u.startswith('https://') and (child.tag.endswith('thumbnail') or typ.startswith('image/') or medium=='image'): return u
 parser=Images(); parser.feed(x.findtext('description','')); return parser.url

queries=json.loads(pathlib.Path('queries.json').read_text()); path=pathlib.Path('news.json')
try: old=json.loads(path.read_text())['articles']
except (OSError,ValueError,KeyError): old=[]
def fetch(pair):
 name,q=pair; out=[]
 for lang,geo in [('fr','FR'),('en','US')]:
  try:
   url='https://news.google.com/rss/search?'+urllib.parse.urlencode({'q':q,'hl':lang,'gl':geo,'ceid':geo+':'+lang})
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Horizon RSS reader/1.3'}),timeout=25) as r: root=ET.fromstring(r.read(3000000))
   for x in root.findall('./channel/item'):
    link=x.findtext('link',''); title=x.findtext('title','')
    if link.startswith('https://') and title: out.append(dict(title=title,link=link,date=x.findtext('pubDate',''),source=x.findtext('source','Google Actualités'),desc='',lang=lang,topic=name,image=image_for(x)))
  except Exception as e: print(name,lang,str(e),flush=True)
 return out
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: fresh=[x for batch in pool.map(fetch,queries.items()) for x in batch]
if not fresh: raise SystemExit('Aucun flux récupéré : ancien catalogue conservé')
merged={(x['topic'],x['link']):x for x in old if x.get('topic') in queries}; merged.update({(x['topic'],x['link']):x for x in fresh})
from email.utils import parsedate_to_datetime
def stamp(x):
 try:return parsedate_to_datetime(x['date']).timestamp()
 except Exception:return 0
cutoff=datetime.datetime.now(datetime.timezone.utc).timestamp()-14*86400
articles=sorted((x for x in merged.values() if stamp(x)>=cutoff),key=stamp,reverse=True)[:2500]
# Free, unofficial translation endpoint; cache successful translations and bound requests.
translations={x['title']:x['title_fr'] for x in old if x.get('title_fr')}
def translate(title):
 try:
  url='https://translate.googleapis.com/translate_a/single?'+urllib.parse.urlencode({'client':'gtx','sl':'auto','tl':'fr','dt':'t','q':title})
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=8) as r: data=json.load(r)
  return ''.join(part[0] for part in data[0] if part and part[0])
 except Exception as e: print('Traduction indisponible:',str(e),flush=True); return ''
# Prioritize newest titles, including French-edition titles which may be foreign.
needed=list(dict.fromkeys(x['title'] for x in articles if x['title'] not in translations))[:100]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for title,result in zip(needed,pool.map(translate,needed)):
  if result: translations[title]=result
for x in articles:
 if x['title'] in translations: x['title_fr']=translations[x['title']]
path.write_text(json.dumps({'updated':datetime.datetime.now(datetime.timezone.utc).isoformat(),'articles':articles},ensure_ascii=False),encoding='utf-8')
print(len(fresh),'received;',len(articles),'stored')

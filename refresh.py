import ipaddress, socket, json, urllib.request, urllib.parse, xml.etree.ElementTree as ET, datetime, concurrent.futures, pathlib, html, re
from html.parser import HTMLParser
class PageImage(HTMLParser):
 def __init__(self): super().__init__(); self.url=''
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta' and (a.get('property') or a.get('name')) in ('og:image','og:image:secure_url','twitter:image') and not self.url: self.url=a.get('content','')
def public_url(url):
 u=urllib.parse.urlsplit(url)
 if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443): raise ValueError('URL non autorisée')
 if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)): raise ValueError('Adresse non publique')
 return url
class SafeRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  return super().redirect_request(req,fp,code,msg,headers,public_url(newurl))
def page_image(x):
 try:
  url=public_url(x.get('publisher_link') or x['link'])
  with urllib.request.build_opener(SafeRedirect()).open(urllib.request.Request(url,headers={'User-Agent':'Horizon RSS reader/1.4.1'}),timeout=7) as r:
   final=r.geturl()
   if urllib.parse.urlsplit(final).hostname in ('news.google.com','consent.google.com'): return ''
   if 'html' not in r.headers.get('Content-Type',''): return ''
   parser=PageImage(); parser.feed(r.read(400000).decode('utf-8','replace'))
   if parser.url: return public_url(urllib.parse.urljoin(final,parser.url))
 except Exception: pass
 return ''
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
 parser=Images()
 for child in x:
  if child.tag.split('}')[-1] in ('description','encoded','summary'): parser.feed(child.text or '')
 return parser.url

# Direct publisher feeds: candidate endpoints, failures isolated per feed.
DIRECT=[
 ('E-sport','Dot Esports','en','https://dotesports.com/feed'),
 ('E-sport','Esports Insider','en','https://esportsinsider.com/feed'),
 ('Monde','BBC','en','https://feeds.bbci.co.uk/news/world/rss.xml'),
 ('France','France 24','fr','https://www.france24.com/fr/france/rss'),
 ('Monde','France 24','fr','https://www.france24.com/fr/rss'),
 ('Espace','NASA','en','https://www.nasa.gov/news-release/feed/'),
 ('Espace','Space.com','en','https://www.space.com/feeds/all'),
 ('Espace','SpaceNews','en','https://spacenews.com/feed/'),
 ('Sciences','ScienceDaily','en','https://www.sciencedaily.com/rss/all.xml'),
 ('Technologie','Numerama','fr','https://www.numerama.com/feed/'),
 ('Technologie','Frandroid','fr','https://www.frandroid.com/feed'),
 ('Jeux vidéo','IGN','en','https://feeds.feedburner.com/ign/all'),
 ('Actus positives','Positive News','en','https://www.positive.news/feed/'),
 ('Actus positives','Good News Network','en','https://www.goodnewsnetwork.org/feed/')]
def direct_fetch(spec):
 topic,source,lang,url=spec; out=[]
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 Horizon RSS reader'}),timeout=20) as r: root=ET.fromstring(r.read(5000000))
  for x in root.findall('./channel/item')[:60]:
   link=x.findtext('link','').strip(); title=html.unescape(x.findtext('title','')).strip()
   if not link.startswith('https://') or not title: continue
   img=image_for(x)
   out.append(dict(title=title,link=link,date=x.findtext('pubDate',''),source=source,desc='',lang=lang,topic=topic,image=img,publisher_link=link,direct=True))
  print('Flux direct',source,len(out),'articles',sum(bool(x['image']) for x in out),'images RSS',flush=True)
 except Exception as e: print('Flux direct indisponible',source,str(e),flush=True)
 return out

queries=json.loads(pathlib.Path('queries.json').read_text()); path=pathlib.Path('news.json'); queries.setdefault('E-sport','esport OR esports OR "League of Legends Worlds" OR "Valorant Champions" OR "Counter-Strike tournament" OR "Call of Duty League"')
try: old=json.loads(path.read_text())['articles']
except (OSError,ValueError,KeyError): old=[]
def fetch(pair):
 name,q=pair; out=[]
 for lang,geo in [('fr','FR'),('en','US')]:
  try:
   url='https://news.google.com/rss/search?'+urllib.parse.urlencode({'q':q,'hl':lang,'gl':geo,'ceid':geo+':'+lang})
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Horizon RSS reader/1.3'}),timeout=25) as r: root=ET.fromstring(r.read(3000000))
   for x in root.findall('./channel/item')[:35]:
    link=x.findtext('link',''); title=x.findtext('title','')
    if link.startswith('https://') and title: out.append(dict(title=title,link=link,date=x.findtext('pubDate',''),source=x.findtext('source','Google Actualités'),desc='',lang=lang,topic=name,image=image_for(x),publisher_link=next((a.text for a in x if a.tag.split('}')[-1]=='origLink' and a.text),'')))
  except Exception as e: print(name,lang,str(e),flush=True)
 return out
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool: fresh=[x for batch in pool.map(fetch,queries.items()) for x in batch]
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool: fresh.extend(x for batch in pool.map(direct_fetch,DIRECT) for x in batch)
if not fresh: raise SystemExit('Aucun flux récupéré : ancien catalogue conservé')
merged={(x['topic'],x['link']):x for x in old if x.get('topic') in queries or x.get('direct')}; 
for x in fresh:
 key=(x['topic'],x['link']); prev=merged.get(key,{})
 for field in ('image','title_fr','image_checked'):
  if not x.get(field) and prev.get(field): x[field]=prev[field]
 merged[key]=x
from email.utils import parsedate_to_datetime
def stamp(x):
 try:return parsedate_to_datetime(x['date']).timestamp()
 except Exception:return 0
cutoff=datetime.datetime.now(datetime.timezone.utc).timestamp()-14*86400
articles=sorted((x for x in merged.values() if stamp(x)>=cutoff),key=lambda x:(bool(x.get('direct')),stamp(x)),reverse=True)[:2500]
articles.sort(key=stamp,reverse=True)
# Free, unofficial translation endpoint; cache successful translations and bound requests.
translations={x['title']:x['title_fr'] for x in old if x.get('title_fr')}
def translate(title):
 try:
  url='https://translate.googleapis.com/translate_a/single?'+urllib.parse.urlencode({'client':'gtx','sl':'auto','tl':'fr','dt':'t','q':title})
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=8) as r: data=json.load(r)
  return ''.join(part[0] for part in data[0] if part and part[0])
 except Exception as e:
  try:
   url='https://api.mymemory.translated.net/get?'+urllib.parse.urlencode({'q':title,'langpair':'en|fr'})
   with urllib.request.urlopen(url,timeout=6) as r: data=json.load(r)
   if int(data.get('responseStatus',0))==200: return data['responseData']['translatedText']
  except Exception: pass
  return ''
# Prioritize newest titles, including French-edition titles which may be foreign.
needed=list(dict.fromkeys(x['title'] for x in sorted(articles,key=lambda x:(not bool(x.get('image')),-stamp(x))) if x.get('lang')=='en' and x['title'] not in translations))[:150]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for title,result in zip(needed,pool.map(translate,needed)):
  if result: translations[title]=result
for x in articles:
 if x['title'] in translations: x['title_fr']=translations[x['title']]
# Rotate attempts across the catalogue; retry unsuccessful images after 48 hours.
now=datetime.datetime.now(datetime.timezone.utc).timestamp()
image_jobs=[x for x in articles if x.get('direct') and not x.get('image') and now-x.get('image_checked',0)>172800][:120]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for x,result in zip(image_jobs,pool.map(page_image,image_jobs)):
  x['image_checked']=now
  if result: x['image']=result
  else: print('Image absente:',x['source'],x['link'],flush=True)
print('Images disponibles:',sum(bool(x.get('image')) for x in articles),'Titres traités:',sum(bool(x.get('title_fr')) for x in articles))
from classify_horizon import classify
articles=classify(articles)
path.write_text(json.dumps({'updated':datetime.datetime.now(datetime.timezone.utc).isoformat(),'articles':articles},ensure_ascii=False),encoding='utf-8')
print(len(fresh),'received;',len(articles),'stored')

import re,unicodedata,hashlib
from difflib import SequenceMatcher

def norm(s):
 return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()))
RULES={'Films et séries':r'\b(avengers|cinema|film|movie|netflix|series|marvel|box office|trailer|acteur|actrice)\b','E-sport':r'\b(esports?|e sport|worlds|valorant champions)\b','Jeux vidéo':r'\b(gaming|video games?|jeux? video|playstation|xbox|nintendo|steam|gameplay)\b','Espace':r'\b(nasa|spacex|astronomie|astronomy|satellite|astronaut|telescope)\b','Santé':r'\b(sante|health|patient|scanner|cancer|hospital|hopital)\b','Intelligence artificielle':r'\b(chatgpt|artificial intelligence|intelligence artificielle|openai)\b','Cybersécurité':r'\b(cybersecurity|cybersecurite|ransomware|phishing)\b','Anime et manga':r'\b(anime|manga)\b'}
def classify(articles):
 out=[]; links=set(); buckets={}
 for a in articles:
  title=norm(a.get('title','')+' '+a.get('title_fr','')); topic=a.get('topic','Monde')
  a['positive']=bool(a.get('positive') or topic in ('Positif','Actus positives') and a.get('source') in ('Good News Network','Positive News'))
  for cat,pattern in RULES.items():
   if re.search(pattern,title): topic=cat;break
  else:
   if topic in ('Positif','Actus positives'): topic='Actus positives' if a['positive'] else 'Monde'
   if a.get('source')=='IGN' and topic=='Jeux vidéo': topic='Culture'
  a['topic']=topic
  link=a.get('link'); key=norm(a.get('title_fr') or a.get('title','')); suffix=norm(a.get('source',''))
  if suffix and key.endswith(' '+suffix):key=key[:-len(suffix)].strip()
  if not key or link in links:continue
  links.add(link); words=set(key.split()); candidates=buckets.setdefault(topic,[])
  match=next((sid for prev,pwords,sid in candidates if len(words&pwords)>=4 and len(words&pwords)/max(1,len(words|pwords))>=.75 and SequenceMatcher(None,key,prev).ratio()>=.85),None)
  sid=match or hashlib.sha256(key.encode()).hexdigest()[:20];a['story_id']=sid;candidates.append((key,words,sid));out.append(a)
 return out

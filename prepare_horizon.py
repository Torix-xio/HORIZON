"""Run after refresh.py, before publishing Pages. No external dependencies."""
import json, re
from pathlib import Path
from email.utils import parsedate_to_datetime
from datetime import datetime
from urllib.parse import urlsplit

def stamp(a):
    try: return parsedate_to_datetime(a['date']).timestamp()
    except Exception:
        try: return datetime.fromisoformat(a['date'].replace('Z','+00:00')).timestamp()
        except Exception: return 0

def main():
    p=Path('index.html'); html=p.read_text(encoding='utf-8')
    data=json.loads(Path('news.json').read_text(encoding='utf-8'))
    cats={'Monde','France','Espace','Sciences','Technologie','Jeux vidéo','E-sport','Positif'}
    articles=[a for a in data['articles'] if a.get('positive') or a.get('topic') in ('Positif','Actus positives')]
    articles.sort(key=lambda a:(bool(a.get('image')),stamp(a)),reverse=True)
    url=articles[0].get('image','') if articles else ''
    if urlsplit(url).scheme!='https': url=''
    encoded=json.dumps(url,ensure_ascii=True).replace('<','\\u003c')
    html,n=re.subn(r'/\*HORIZON_PRELOAD\*/.*?/\*END_HORIZON_PRELOAD\*/',lambda _: '/*HORIZON_PRELOAD*/'+encoded+'/*END_HORIZON_PRELOAD*/',html,count=1,flags=re.S)
    if n!=1: raise RuntimeError('Marqueur de préchargement absent')
    p.write_text(html,encoding='utf-8')
if __name__=='__main__': main()

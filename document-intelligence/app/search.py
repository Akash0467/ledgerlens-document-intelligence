"""Corpus LSI search locally; optional neural embeddings via OpenAI.
LSI is useful for a small local demo, not a replacement for a trained multilingual model.
"""
import json,re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
import httpx
from .db import connect
from . import config
CONCEPTS=[['invoice','bill','receipt','billing'],['medical','health','healthcare','hospital','care','nursing'],['computer','laptop','technology','hardware','electronics'],['transport','delivery','shipping','freight','courier'],['food','grocery','groceries','rice','flour'],['unpaid','due','outstanding','payable'],['tax','vat','taxation']]
def expand(text):
    words=set(re.findall(r'\b\w+\b',text.casefold()))
    return text+' '+' '.join('concept'+str(i) for i,terms in enumerate(CONCEPTS) if words.intersection(terms))

def embedding(text):
    r=httpx.post(config.OPENAI_BASE_URL+'/embeddings',headers={'Authorization':'Bearer '+config.OPENAI_API_KEY},
                 json={'model':'text-embedding-3-small','input':text[:25000]},timeout=60)
    r.raise_for_status()
    return r.json()['data'][0]['embedding']

def semantic(query,records):
    if not records: return [],'local_lsi'
    texts=[r['filename']+' '+r['text'] for r in records]
    if config.OPENAI_API_KEY and __import__('os').getenv('SEARCH_MODE')=='openai':
        provider='openai:text-embedding-3-small'
        vectors=[]
        with connect() as c:
            for r,text in zip(records,texts):
                cached=c.execute('SELECT embedding FROM vectors WHERE document_id=? AND provider=?',(r['id'],provider)).fetchone()
                v=json.loads(cached['embedding']) if cached else embedding(text)
                if not cached: c.execute('INSERT OR REPLACE INTO vectors VALUES(?,?,?)',(r['id'],provider,json.dumps(v)))
                vectors.append(v)
        scores=(normalize(np.array(vectors)) @ normalize(np.array([embedding(query)])).T).ravel()
    else:
        provider='local_lsi'
        corpus=[expand(t) for t in texts]
        vectorizer=TfidfVectorizer(sublinear_tf=True,ngram_range=(1,2),max_features=20000)
        try:
            matrix=vectorizer.fit_transform(corpus); q=vectorizer.transform([expand(query)])
            if min(matrix.shape)>3:
                svd=TruncatedSVD(n_components=min(64,min(matrix.shape)-1),random_state=7)
                docs=normalize(svd.fit_transform(matrix)); qv=normalize(svd.transform(q)); scores=(docs@qv.T).ravel()
            else: scores=(matrix@q.T).toarray().ravel()
        except ValueError: return [],provider
    hits=[{**r,'score':round(float(score),4)} for r,score in zip(records,scores) if score>0.02]
    hits.sort(key=lambda x:x['score'],reverse=True)
    return hits,provider

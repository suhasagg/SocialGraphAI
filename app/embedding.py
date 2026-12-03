import hashlib, math, os, re
from collections import Counter

STOP=set('the a an and or of to for in on is are was were it this that with from as be by at we you i our your about how what why which can has have had will not do does did'.split())
def tokens(s):
    return [t.lower() for t in re.findall(r'[\w]+',s) if len(t)>2 and t.lower() not in STOP]

def local_vector(s,dim=384):
    v=[0.0]*dim
    for t,n in Counter(tokens(s)).items():
        h=hashlib.blake2b(t.encode(),digest_size=8).digest()
        v[int.from_bytes(h,'big')%dim] += (1 if h[0]&1 else -1)*(1+math.log(n))
    norm=math.sqrt(sum(x*x for x in v)) or 1
    return [x/norm for x in v]

class Embedder:
    def __init__(self):
        self.mode=os.getenv('SOCIALGRAPH_EMBEDDINGS','local')
        self.model=os.getenv('OPENAI_EMBEDDING_MODEL','text-embedding-3-small')
        if self.mode not in {'local','openai'}: raise ValueError('invalid embedding mode')
        self.version='hash384-v1' if self.mode=='local' else self.model
    def many(self,texts):
        if self.mode=='local': return [local_vector(x) for x in texts]
        from openai import OpenAI
        with OpenAI(timeout=20,max_retries=1) as client:
            response=client.embeddings.create(model=self.model,input=texts)
        return [x.embedding for x in sorted(response.data,key=lambda x:x.index)]

def cosine(a,b):
    if len(a)!=len(b): return 0.0
    return sum(x*y for x,y in zip(a,b))/(math.sqrt(sum(x*x for x in a))*math.sqrt(sum(y*y for y in b)) or 1)

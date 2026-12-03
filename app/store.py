import sqlite3, json, hashlib, re
from contextlib import contextmanager
from collections import Counter, defaultdict
from .embedding import tokens, cosine

SCHEMA='''
CREATE TABLE IF NOT EXISTS posts(tenant TEXT NOT NULL,id TEXT NOT NULL,platform TEXT NOT NULL,external_id TEXT NOT NULL,body TEXT NOT NULL,url TEXT NOT NULL,published TEXT NOT NULL,engagement INTEGER NOT NULL,vector TEXT NOT NULL,embedding_version TEXT NOT NULL,PRIMARY KEY(tenant,id));
CREATE TABLE IF NOT EXISTS mentions(tenant TEXT NOT NULL,post_id TEXT NOT NULL,topic TEXT NOT NULL,PRIMARY KEY(tenant,post_id,topic),FOREIGN KEY(tenant,post_id) REFERENCES posts(tenant,id) ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS mention_topic ON mentions(tenant,topic,post_id);
CREATE INDEX IF NOT EXISTS post_time ON posts(tenant,published);
CREATE TABLE IF NOT EXISTS reports(tenant TEXT NOT NULL,id TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,content TEXT NOT NULL,PRIMARY KEY(tenant,id));
'''

def extract(post):
    explicit=[x.strip().lower() for x in post.topics]
    tags=[x.lower() for x in re.findall(r'#([\w]{2,80})',post.text)]
    return sorted(set(explicit+tags+ [t for t,_ in Counter(tokens(post.text)).most_common(6) if len(t)<=80]))[:30]

class Store:
    def __init__(self,path,embedder):
        self.path=path; self.embedder=embedder
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL'); db.executescript(SCHEMA)
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10); db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON'); db.execute('PRAGMA busy_timeout=10000')
        try:
            with db: yield db
        finally: db.close()
    def ingest(self,tenant,posts):
        vectors=self.embedder.many([p.text+' '+' '.join(p.topics) for p in posts])
        with self.connect() as db:
            for p,v in zip(posts,vectors,strict=True):
                pid=hashlib.sha256(f'{p.platform}:{p.external_id}'.encode()).hexdigest()[:32]
                db.execute('''INSERT INTO posts VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(tenant,id) DO UPDATE SET body=excluded.body,url=excluded.url,published=excluded.published,engagement=excluded.engagement,vector=excluded.vector,embedding_version=excluded.embedding_version''',(tenant,pid,p.platform,p.external_id,p.text,str(p.url),p.published_at.isoformat(),p.engagement,json.dumps(v),self.embedder.version))
                db.execute('DELETE FROM mentions WHERE tenant=? AND post_id=?',(tenant,pid))
                db.executemany('INSERT INTO mentions VALUES(?,?,?)',[(tenant,pid,t) for t in extract(p)])
        return len(posts)
    def retrieve(self,tenant,question,k):
        qv=self.embedder.many([question])[0]; qt=set(tokens(question));
        with self.connect() as db:
            rows=[dict(r) for r in db.execute('SELECT * FROM posts WHERE tenant=? AND embedding_version=? ORDER BY published DESC,id LIMIT 5000',(tenant,self.embedder.version))]
            if not rows: return [],[]
            scored=[]
            for r in rows:
                terms=set(tokens(r['body'])); lexical=len(qt&terms)/max(1,len(qt))
                score=.65*max(0,cosine(qv,json.loads(r['vector'])))+.35*lexical
                if score>0.05: scored.append((score,r['id']))
            scored.sort(reverse=True); seeds=scored[:max(2,k//2)]
            if not seeds: return [],[]
            ranks={pid:score for score,pid in seeds}; paths=[]; candidates={r['id']:r for r in rows}
            for score,pid in seeds:
                neighbors=db.execute('''SELECT b.post_id,a.topic,(SELECT COUNT(*) FROM mentions c WHERE c.tenant=a.tenant AND c.topic=a.topic) AS degree FROM mentions a JOIN mentions b ON a.tenant=b.tenant AND a.topic=b.topic WHERE a.tenant=? AND a.post_id=? AND b.post_id<>a.post_id ORDER BY degree,b.post_id LIMIT 100''',(tenant,pid))
                for n in neighbors:
                    if n['post_id'] not in candidates or n['degree']>100: continue
                    rank=score*.7/(1+.05*n['degree'])
                    ranks[n['post_id']]=max(rank,ranks.get(n['post_id'],0))
                    paths.append({'from':pid,'topic':n['topic'],'to':n['post_id']})
            ids=sorted(ranks,key=lambda i:(ranks[i],i),reverse=True)[:k]; keep=set(ids)
            sources=[]
            for pid in ids:
                r=candidates[pid]; topics=[x[0] for x in db.execute('SELECT topic FROM mentions WHERE tenant=? AND post_id=? ORDER BY topic',(tenant,pid))]
                sources.append({'id':pid,'platform':r['platform'],'text':r['body'],'url':r['url'],'published_at':r['published'],'engagement':r['engagement'],'topics':topics,'score':round(ranks[pid],4)})
            return sources,[p for p in paths if p['from'] in keep and p['to'] in keep][:100]
    def overview(self,tenant):
        with self.connect() as db:
            platforms=[dict(r) for r in db.execute('SELECT platform,COUNT(*) count,SUM(engagement) engagement FROM posts WHERE tenant=? GROUP BY platform',(tenant,))]
            topics=[dict(r) for r in db.execute('SELECT topic,COUNT(*) count FROM mentions WHERE tenant=? GROUP BY topic ORDER BY count DESC,topic LIMIT 20',(tenant,))]
            edges=[dict(r) for r in db.execute('''SELECT a.topic source,b.topic target,COUNT(*) weight FROM mentions a JOIN mentions b ON a.tenant=b.tenant AND a.post_id=b.post_id AND a.topic<b.topic WHERE a.tenant=? GROUP BY a.topic,b.topic ORDER BY weight DESC,source,target LIMIT 40''',(tenant,))]
        return {'posts':sum(p['count'] for p in platforms),'platforms':platforms,'topics':topics,'edges':edges}
    def save_report(self,tenant,id,report):
        with self.connect() as db: db.execute('INSERT INTO reports(tenant,id,content) VALUES(?,?,?)',(tenant,id,json.dumps(report)))
    def report(self,tenant,id):
        with self.connect() as db:
            r=db.execute('SELECT content FROM reports WHERE tenant=? AND id=?',(tenant,id)).fetchone()
        return json.loads(r[0]) if r else None
    def delete_post(self,tenant,id):
        with self.connect() as db:
            n=db.execute('DELETE FROM posts WHERE tenant=? AND id=?',(tenant,id)).rowcount
            if n: db.execute('DELETE FROM reports WHERE tenant=?',(tenant,)) # purge derived evidence
        return bool(n)

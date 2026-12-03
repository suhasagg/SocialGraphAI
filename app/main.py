import os, json, secrets, time, threading, uuid, logging
from collections import defaultdict,deque
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.security import APIKeyHeader
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .models import Ingest,Search,Collect
from .store import Store
from .embedding import Embedder
from .agents import Pipeline
from .connectors import collect,ConnectorError
from .demo import sample

log=logging.getLogger('socialgraph'); header=APIKeyHeader(name='X-API-Key',auto_error=False)

def create_app(db_path=None,keys=None,engine=None):
    keys=keys if keys is not None else json.loads(os.getenv('SOCIALGRAPH_KEYS','{}'))
    if not keys or not isinstance(keys,dict) or any(not isinstance(k,str) or len(k)<16 or not isinstance(v,str) or not v for k,v in keys.items()): raise RuntimeError('Configure SOCIALGRAPH_KEYS as JSON mapping long API keys to tenant IDs')
    db_path=db_path or os.getenv('SOCIALGRAPH_DB','./socialgraph.db'); engine=engine or os.getenv('SOCIALGRAPH_ENGINE','langgraph')
    rates=defaultdict(deque); lock=threading.Lock()
    @asynccontextmanager
    async def lifespan(app):
        app.state.store=Store(db_path,Embedder()); app.state.pipeline=Pipeline(app.state.store,engine); yield
    app=FastAPI(title='SocialGraph AI',version='1.0.0',lifespan=lifespan)
    static=Path(__file__).parent/'static'; app.mount('/static',StaticFiles(directory=static),name='static')
    def auth(key:str=Depends(header)):
        if not key: raise HTTPException(401,'API key required')
        tenant=None
        for k,v in keys.items():
            if secrets.compare_digest(k.encode(),key.encode()): tenant=v
        if tenant is None: raise HTTPException(401,'Invalid API key')
        with lock:
            q=rates[tenant]; now=time.monotonic()
            while q and now-q[0]>60: q.popleft()
            if len(q)>=60: raise HTTPException(429,'Rate limit exceeded',headers={'Retry-After':'60'})
            q.append(now)
        return tenant
    @app.middleware('http')
    async def security(request,call_next):
        if request.headers.get('content-length','').isdigit() and int(request.headers['content-length'])>2_000_000:
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail':'Request too large'},413)
        result=await call_next(request)
        result.headers['X-Content-Type-Options']='nosniff'; result.headers['Referrer-Policy']='no-referrer'; result.headers['X-Frame-Options']='DENY'; result.headers['Cache-Control']='no-store'
        if request.url.path=='/': result.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        return result
    @app.get('/')
    def index(): return FileResponse(static/'index.html')
    @app.get('/healthz')
    def health(): return {'status':'ok','engine':engine}
    @app.get('/readyz')
    def ready(request:Request):
        with request.app.state.store.connect() as db: db.execute('SELECT 1').fetchone()
        return {'status':'ready'}
    @app.post('/v1/posts')
    def ingest(body:Ingest,request:Request,tenant=Depends(auth)):
        return {'upserted':request.app.state.store.ingest(tenant,body.posts)}
    @app.post('/v1/demo')
    def demo(request:Request,tenant=Depends(auth)):
        return {'upserted':request.app.state.store.ingest(tenant,sample()),'synthetic':True}
    @app.post('/v1/collect')
    def collection(body:Collect,request:Request,tenant=Depends(auth)):
        try: posts=collect(body.platform,body.query,body.limit)
        except ConnectorError as e: raise HTTPException(502,str(e)) from None
        return {'upserted':request.app.state.store.ingest(tenant,posts) if posts else 0}
    @app.get('/v1/overview')
    def overview(request:Request,tenant=Depends(auth)): return request.app.state.store.overview(tenant)
    @app.post('/v1/analyze')
    def analyze(body:Search,request:Request,tenant=Depends(auth)):
        # Product scope: public aggregate/topic intelligence, not individual surveillance.
        result=request.app.state.pipeline.run(tenant,body.question,body.top_k); rid=str(uuid.uuid4()); result['report_id']=rid
        request.app.state.store.save_report(tenant,rid,result); log.info('analysis completed report=%s status=%s',rid,result['status']); return result
    @app.get('/v1/reports/{rid}')
    def report(rid:uuid.UUID,request:Request,tenant=Depends(auth)):
        r=request.app.state.store.report(tenant,str(rid))
        if r is None: raise HTTPException(404,'Report not found')
        return r
    @app.delete('/v1/posts/{pid}')
    def delete(pid:str,request:Request,tenant=Depends(auth)):
        if not request.app.state.store.delete_post(tenant,pid): raise HTTPException(404,'Post not found')
        return {'deleted':True,'derived_reports_purged':True}
    return app

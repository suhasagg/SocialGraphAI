import importlib.util
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.agents import evaluate,Pipeline
from app.demo import sample
from app.embedding import Embedder
from app.store import Store
A={'X-API-Key':'a'*24}; B={'X-API-Key':'b'*24}
@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False); monkeypatch.setenv('SOCIALGRAPH_EMBEDDINGS','local')
    with TestClient(create_app(str(tmp_path/'db.sqlite'),{'a'*24:'a','b'*24:'b'},'local')) as c: yield c

def test_auth(client):
    assert client.get('/v1/overview').status_code==401
    assert client.get('/healthz').status_code==200
    assert client.get('/readyz').status_code==200

def test_ingest_idempotency(client):
    for _ in range(2): assert client.post('/v1/demo',headers=A).json()['upserted']==10
    assert client.get('/v1/overview',headers=A).json()['posts']==10
    assert client.get('/v1/overview',headers=B).json()['posts']==0

def test_analysis(client):
    client.post('/v1/demo',headers=A)
    d=client.post('/v1/analyze',headers=A,json={'question':'Atlas AI battery','top_k':12}).json()
    assert d['valid'] and d['claims'] and d['paths']; ids={s['id'] for s in d['sources']}
    assert all(set(c['source_ids'])<=ids for c in d['claims'])
    assert client.get('/v1/reports/'+d['report_id'],headers=A).status_code==200
    assert client.get('/v1/reports/'+d['report_id'],headers=B).status_code==404
    assert client.delete('/v1/posts/'+next(iter(ids)),headers=B).status_code==404
    assert client.delete('/v1/posts/'+next(iter(ids)),headers=A).status_code==200
    assert client.get('/v1/reports/'+d['report_id'],headers=A).status_code==404

def test_no_evidence(client):
    d=client.post('/v1/analyze',headers=B,json={'question':'Atlas AI'}).json()
    assert d['valid'] and d['status']=='no_evidence' and not d['claims']

def test_invalid_payload(client):
    assert client.post('/v1/posts',headers=A,json={'posts':[]}).status_code==422

def test_fabricated_citation():
    assert not evaluate({'sources':[{'id':'known'}],'claims':[{'text':'claim','source_ids':['invented']}]})['valid']

def test_rate_limit(client):
    for _ in range(60): assert client.get('/v1/overview',headers=A).status_code==200
    assert client.get('/v1/overview',headers=A).status_code==429
    assert client.get('/v1/overview',headers=B).status_code==200

@pytest.mark.skipif(importlib.util.find_spec('langgraph') is None,reason='LangGraph dependency unavailable')
def test_native_graph(tmp_path,monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False); monkeypatch.setenv('SOCIALGRAPH_EMBEDDINGS','local')
    store=Store(str(tmp_path/'graph.db'),Embedder()); store.ingest('a',sample())
    d=Pipeline(store,'langgraph').run('a','Atlas AI',12)
    assert d['valid'] and d['claims'] and d['sentiment'] and d['trends'] and d['narratives']

def test_graph_expands_beyond_lexical(tmp_path,monkeypatch):
    from app.models import Post
    monkeypatch.setenv('SOCIALGRAPH_EMBEDDINGS','local')
    store=Store(str(tmp_path/'g.db'),Embedder())
    base={'platform':'other','url':'https://example.com','published_at':'2026-11-01T00:00:00Z','topics':['shared-topic']}
    store.ingest('a',[Post(**base,external_id='1',text='telescope optics'),Post(**base,external_id='2',text='submarine navigation')])
    sources,paths=store.retrieve('a','telescope',5)
    assert len(sources)==2 and any(p['topic']=='shared-topic' for p in paths)

def test_connector_mock(monkeypatch):
    import httpx
    from app import connectors
    monkeypatch.setenv('YOUTUBE_API_KEY','test-key')
    def handler(request):
        assert request.url.host=='www.googleapis.com'
        return httpx.Response(200,json={'items':[{'id':{'videoId':'abc'},'snippet':{'title':'Review','description':'Test content','publishedAt':'2026-11-01T00:00:00Z'}}]})
    original=httpx.Client
    monkeypatch.setattr(connectors.httpx,'Client',lambda **kw: original(transport=httpx.MockTransport(handler),**kw))
    posts=connectors.collect('youtube','test',10)
    assert len(posts)==1 and posts[0].external_id=='abc'

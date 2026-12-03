# SocialGraph AI

**GraphRAG-powered social media intelligence workspace**

SocialGraph AI connects authorized public social content through shared topics, retrieves evidence using hybrid vector/lexical search and graph traversal, and produces aggregate narrative, sentiment and activity reports. The repository contains working backend and browser UI code, a native LangGraph workflow, Docker deployment files, test suite, and an offline synthetic dataset. It is a production-oriented single-node baseline, not a certified enterprise production service.

## Quick start — Docker

Requirements: Docker with Compose v2. Copy the environment template and replace the API key mapping with a strong random key. The key maps to a tenant, not a user profile.

```bash
cp .env.example .env
# Edit .env and replace the example API key.
docker compose up --build
```

Open http://localhost:8000. Enter your configured key, click **Connect**, then **Load synthetic demo**. Submit the pre-filled research question. The demo contains ten fictional posts; links are illustrative and are not real social evidence. API docs: http://localhost:8000/docs.

## Local execution without Docker

Python 3.11 or 3.12 recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export SOCIALGRAPH_KEYS='{"local-development-key-change-me":"demo"}'
export SOCIALGRAPH_ENGINE=langgraph
uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

The graph uses LangGraph by default. For restricted/offline environments with FastAPI, httpx and uvicorn installed but no LangGraph, explicitly set `SOCIALGRAPH_ENGINE=local` to use the same nodes in sequential order. This mode does not simulate parallel execution or claim to be LangGraph. No API key for an LLM is needed in either engine. Without `OPENAI_API_KEY`, reports use deterministic topic counts. For semantic embeddings set `SOCIALGRAPH_EMBEDDINGS=openai` and `OPENAI_API_KEY`; changing embedding mode requires re-ingesting the source data. With the local mode the vectorizer is signed hashed token features, not a neural embedding model. OpenAI data transmission requires an appropriate data processing agreement and user authorization.

## Features

| Feature | Implementation |
|---|---|
| Social ingestion | X recent-search, YouTube video-search, authorized JSON import |
| Normalization | Pydantic, UTC timestamps, platform/external-ID idempotency |
| GraphRAG | Persistent bipartite post-topic graph; weighted two-edge traversal; paths returned |
| Hybrid search | Vector cosine + token overlap; high-degree topic penalty |
| Agent orchestration | Native StateGraph with three specialist subgraphs, parallel fan-out and explicit barrier |
| Sentiment | English lexicon baseline; not calibrated |
| Activity | Retrieved-post time buckets and platform counts; not market-share estimates |
| Narrative | Ranked topics, source IDs and co-occurrence relationships |
| Synthesis | Optional OpenAI JSON response; deterministic fallback on provider/validation failure |
| Evaluation | Claim schema and source-ID integrity, bounded retry and fail-closed node |
| Dashboard | Graph SVG, metrics, query, evidence links, connector/import forms |
| Persistence | SQLite WAL, tenant-scoped data and reports, deletion of derived reports |
| Security | Key-to-tenant mapping, per-process tenant rate limit, parameterized SQL, CSP, non-root container |

## Agent architecture

![SocialGraph AI system architecture](docs/graphics/architecture.svg)

```mermaid
flowchart TD
  A[Authorized APIs or JSON] --> B[Normalize and extract topics]
  B --> C[(Post-topic graph + vectors)]
  Q[Research question] --> R[GraphRAG retriever]
  C --> R
  R --> S[Sentiment subgraph]
  R --> T[Trend subgraph]
  R --> N[Narrative subgraph]
  S --> J[Explicit join / synthesizer]
  T --> J
  N --> J
  J --> E[Evaluator]
  E -->|valid| F[Persist report and source evidence]
  E -->|invalid, first attempt| J
  E -->|invalid, retry exhausted| X[Fail closed]
```

The join is `add_edge(["sentiment_agent", "trend_agent", "narrative_agent"], "synthesizer")`, which waits for all three predecessor branches. Each wrapper publishes only its own output key, preventing concurrent state collisions. The evaluator only verifies citation IDs, not whether a source semantically entails a claim. See `docs/ARCHITECTURE.md` for the retrieval formula and limitations.

## GraphRAG knowledge graph

![Illustrative post-topic knowledge graph](docs/graphics/graphrag-example.svg)

Fictional example: related posts are connected through shared topics. The diagram illustrates graph expansion, not a verified real-world social network.

## Technology stack

![Technology stack](docs/graphics/technology-stack.svg)

## Product potential

![Subjective product concept scorecard](docs/graphics/product-scorecard.svg)

These are illustrative concept ratings, not measured market benchmarks or a production-readiness certification.

## API examples

```bash
export KEY=local-development-key-change-me
curl -X POST http://localhost:8000/v1/demo -H "X-API-Key: $KEY"
curl -X POST http://localhost:8000/v1/analyze \
  -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"question":"Atlas AI battery and subscription narratives","top_k":12}'
```

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /healthz, /readyz | Liveness/readiness |
| GET | /v1/overview | Tenant counts and graph edges |
| POST | /v1/demo | Seed synthetic data |
| POST | /v1/posts | Import up to 100 posts |
| POST | /v1/collect | One authorized API search page |
| POST | /v1/analyze | Run agent graph and persist report |
| GET | /v1/reports/{rid} | Read tenant-owned report |
| DELETE | /v1/posts/{pid} | Remove post and purge tenant reports |

JSON import format (array inside the API's `posts` field, bare array in UI):

```json
{"posts":[{"platform":"other","external_id":"sample-1","text":"A fictional product review mentions battery life.","url":"https://example.com/sample-1","published_at":"2026-11-01T00:00:00Z","engagement":5,"topics":["battery life"]}]}
```

## Social data access

Set `X_BEARER_TOKEN` or `YOUTUBE_API_KEY` to use the corresponding official endpoint. Access, retention, redistribution and allowed uses depend on your platform agreement. YouTube connector imports video title and description, not comments or transcripts, and reports engagement as zero (unknown). X imports recent results only and sums available public interaction counts. Other platform names are accepted for authorized imports, not live connectors. Do not infer reach or compare engagement across providers without normalizing their metrics. No private scraping, author identity graph, deanonymization, automated targeting or publishing is implemented.

## Tests and deployment status

![Recorded local test results](docs/graphics/test-results.svg)

```bash
python -m pytest -q
```

Local run: **9 passed, 1 skipped**. The native LangGraph test was skipped because the dependency was unavailable in the build environment; package installation failed. CI installs it and runs that test. JavaScript syntax and Python compilation checked. Live social APIs, OpenAI, browser rendering, Docker build, load tests and security review were not executed. No secrets are bundled. Before internet-facing use, follow `docs/OPERATIONS.md`.

## Repository map

- `app/main.py` — API, authentication, rate limit, application lifecycle
- `app/models.py` — input validation and canonical social post schema
- `app/store.py` — durable graph adjacency, vector retrieval, provenance
- `app/embedding.py` — local vectorization or OpenAI embeddings
- `app/agents.py` — StateGraph, specialists, synthesis and evaluation
- `app/connectors.py` — official API adapters
- `app/demo.py` — explicitly fictional sample
- `app/static/` — responsive dashboard
- `tests/` — runnable regression tests
- `docs/` — architecture and operational readiness
- `Dockerfile`, `compose.yaml`, `.github/workflows/ci.yml` — deployment and CI

References: [LangGraph StateGraph](https://reference.langchain.com/python/langgraph/graph/state/StateGraph), [X developer docs](https://docs.x.com/), [YouTube Data API](https://developers.google.com/youtube/v3/docs/search/list).

## Google Ads engineering — repository-specific visual design gallery

Contextual trend evidence for advertising research. Existing authorized public content graph, hybrid retrieval, topic and sentiment analysis, bounded native workflow. Ads use is aggregate contextual research, not personal profiling. These ten diagrams describe independent conceptual proposals; they do not claim live Google integration, production deployment, measured results or affiliation.

### 01. Topic evidence graph

![SocialGraphAI: Topic evidence graph](docs/graphics/google-ads/01-system-architecture.svg)

**Concept and architecture.** Connect public topic evidence to candidate search themes; never infer individual targeting characteristics.

**How to read it.** Nodes are domain components and arrows identify proposed dependencies or associations. Components: Public topic; Authorized post; Related topic; Search theme; Evidence source; Aggregate report.

### 02. Hybrid retrieval fusion

![SocialGraphAI: Hybrid retrieval fusion](docs/graphics/google-ads/02-knowledge-graph.svg)

**Concept and architecture.** Merge relevance signals and preserve provenance; separate quoted evidence from model interpretation.

**How to read it.** Branches show independent inputs or analyses that converge for a checked result. Components: Research question; Lexical ranking; Vector ranking; Bounded graph expansion; Evidence synthesis.

### 03. Narrative evolution

![SocialGraphAI: Narrative evolution](docs/graphics/google-ads/03-agent-workflow.svg)

**Concept and architecture.** Track aggregate changes over time; do not claim actual market demand from social activity alone.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Topic observed; Aggregate activity; Narrative shift; Evidence refresh; Review theme.

### 04. Sentiment uncertainty

![SocialGraphAI: Sentiment uncertainty](docs/graphics/google-ads/04-data-pipeline.svg)

**Concept and architecture.** Sentiment summaries are uncertain and context-dependent; inspect source coverage rather than label individuals.

**How to read it.** Compare separate criteria; cells are not measurements. Components: Positive evidence; Negative evidence; Mixed context; Sarcasm uncertainty; Source coverage; Review threshold.

### 05. Contextual keyword research

![SocialGraphAI: Contextual keyword research](docs/graphics/google-ads/05-governance.svg)

**Concept and architecture.** Candidate keywords are hypotheses; no automatic audience creation or ad bidding.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Public theme; Retrieve related topics; Compare allowed search aggregates; Propose keyword hypotheses; Human review.

### 06. Google data isolation

![SocialGraphAI: Google data isolation](docs/graphics/google-ads/06-evaluation.svg)

**Concept and architecture.** No cross-source person-level join, account identity inference or private social data access.

**How to read it.** Sources are separated from mapping and analysis outputs. Components: Authorized public content; Ads aggregate keyword reports; BigQuery topic summaries; Explicit topic mapping; Evidence graph; Aggregate research.

### 07. Source provenance map

![SocialGraphAI: Source provenance map](docs/graphics/google-ads/07-use-case.svg)

**Concept and architecture.** Record source provenance and time windows; abstain on conflicting or inadequate evidence.

**How to read it.** Nodes are domain components and arrows identify proposed dependencies or associations. Components: Trend claim; Public source A; Public source B; Timestamp; Topic edge; Audit record.

### 08. Privacy and policy gate

![SocialGraphAI: Privacy and policy gate](docs/graphics/google-ads/08-cloud-deployment.svg)

**Concept and architecture.** Restrict use to contextual research and lawful data; do not expose raw personal profiles.

**How to read it.** Read the ordered stages from left to right; preserve evidence and state. Components: Authorized source; Aggregate only; Remove personal profiling; Check usage rights; Release research summary.

### 09. Advertising research scenario

![SocialGraphAI: Advertising research scenario](docs/graphics/google-ads/09-domain-controls.svg)

**Concept and architecture.** Illustrative topic exploration may inform a brief, not demonstrate observed conversion or ROAS improvement.

**How to read it.** Branches show independent inputs or analyses that converge for a checked result. Components: Seasonal product theme; Topic activity evidence; Related search theme; Cited research brief.

### 10. Trend evaluation plan

![SocialGraphAI: Trend evaluation plan](docs/graphics/google-ads/10-domain-validation.svg)

**Concept and architecture.** Use synthetic public-content fixtures and labeled relevance, not unverified benchmark claims.

**How to read it.** Compare separate criteria; cells are not measurements. Components: Topic retrieval recall; Evidence citation; Temporal relevance; Privacy refusal; Sentiment calibration; Unsupported claim checks.

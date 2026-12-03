# Technical architecture

## Graph model

A tenant owns posts and derived reports. A post is identified by SHA-256(platform + external ID), scoped by tenant. Topics are normalized provided labels, hashtags and frequent tokens. A `mentions` row is an edge from a post to a topic. The co-occurrence graph used by the dashboard projects these edges into weighted topic-topic relationships. The retriever traverses Post → Topic → Post rather than merely showing a graph after vector search.

## Retrieval

For query q and document d, seed score = 0.65 × max(0, cosine(vq, vd)) + 0.35 × token_overlap(q,d). The token overlap is the fraction of distinct query terms present in the post. At most half the requested evidence count (minimum two) is used as seed set. Neighbors receive seed score × 0.7 / (1 + 0.05 × topic degree). Maximum path score wins. The final evidence set includes up to top_k posts and up to 100 retained paths. High-degree topics above 100 posts are excluded; each seed expands at most 100 rows. The scan considers the newest 5,000 posts per tenant with the current embedding version. This is bounded local search, not ANN or global graph-community summarization.

## Execution

Each query retrieves evidence once. The sentiment, trend and narrative branches write distinct state keys. The join waits for all three. Synthesis optionally calls OpenAI with the question and truncated evidence text as data. There are no LLM-driven tool calls or arbitrary URL fetching. The evaluator verifies structure and references. An invalid result triggers a second synthesis using deterministic counts, then fails closed if validation still fails. Missing evidence yields an empty report. Each report is persisted with the evidence used. There is no persistent LangGraph checkpoint or conversational memory; saved reports are durable artifacts, not chat history.

## Scale-out design (not implemented)

Replace the store behind its interface with Neo4j or another graph service plus tenant-aware ANN search, PostgreSQL for metadata, queue-backed ingestion, checkpointing and job cancellation. Preserve tenant filtering at every hop and test against cross-tenant retrieval. For community summaries, run time-windowed clustering and persist versioned source membership. Add benchmark datasets for retrieval precision/recall, graph contribution, source entailment and sentiment calibration. Current local graph is intentionally dependency-light rather than an untested Neo4j adapter.

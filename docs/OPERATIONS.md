# Operational checklist and known limits

This is a single-node production-oriented baseline. Before external deployment:

1. Terminate TLS at a reverse proxy; configure streaming request-size limits (the application only checks Content-Length). Use managed identity/OIDC, role-based access, secret rotation, and a secret manager. Existing keys provide tenant isolation but no intra-tenant roles.
2. Use a single Uvicorn worker for current per-process rate limiting. Move throttling and usage accounting to Redis or an API gateway before scaling. Add tenant ingestion/storage quotas, concurrency budgets, per-provider spend caps, pagination and queue-driven backoff. Current search calls are synchronous and bounded to one API page.
3. Obtain each platform's permission for analytics and storage. Define retention, data classification, deletion propagation and upstream compliance. Deletion purges all existing tenant reports, but concurrent report generation may race with deletion; coordinate with transactions/versioning before using deletion guarantees externally. Backups require separate retention and deletion procedures.
4. Run SQLite online backup, restore drills, disk monitoring, encryption at rest, health checks and structured error monitoring. Add metrics, tracing and alerts; only basic report logging and health checks are supplied.
5. Validate native LangGraph, Docker and live provider integration in CI/staging. Lock tested dependency versions, scan image/dependencies, and run penetration/load tests. Check provider terms before transmitting social content to an external LLM.
6. Citation integrity is not factual verification. Add semantic entailment tests, multilingual calibrated sentiment and human review for consequential decisions. Prompt instructions are not a complete security boundary. Keep product use scoped to aggregate public topics; add hardened policy enforcement and abuse monitoring before public access. Source text may contain personal data even when published publicly.
7. The included UI is functional code, not browser-tested in this environment. Test accessibility and rendering across supported browsers.

Operational choices: SQLite rather than requiring Neo4j; browser-native HTML/CSS/JS rather than a Node build; no automatic scraping or publishing; synthetic fixture data clearly labeled. No SLA, certification or enterprise-scale throughput claims are made.

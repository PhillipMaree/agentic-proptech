# agentic-proptech

A domain-specific agentic AI app for PropTech and smart-building use cases — the
**agentic-apps layer** for [agentic-platform](../agentic-platform) (which also hosts
ML apps, not included here).

A user asks a building question in the frontend; an **orchestrator** agent delegates
over A2A to a **building-discovery** agent, which uses two tools from a
**proptech-mcp** server backed by a **tenant-scoped FalkorDB graph** — and can ask
clarifying follow-up questions. Every LLM call is PII-masked and token-metered by the
platform; every A2A/MCP hop is secured with audience-bound Keycloak tokens and OPA.

## Architecture

```mermaid
flowchart TB
  browser[Browser]
  subgraph app [agentic-proptech]
    fe[frontend - Next.js / Auth.js]
    orch[orchestrator agent - A2A]
    disc[discovery agent - A2A + LangGraph]
    mcp[proptech-mcp - FastMCP]
    opa[(OPA)]
  end
  subgraph platform [agentic-platform]
    kc[Keycloak - agentic-dev]
    llm[LiteLLM 4000 - Presidio PII + token metering]
    otel[OTel Collector]
    graf[Grafana / Tempo / Loki / Prometheus]
    redis[(Redis)]
    falkor[(FalkorDB)]
    obot[Obot MCP gateway]
  end

  browser -->|PKCE login| kc
  browser -->|chat| fe
  fe -->|Bearer user token aud=orchestrator| orch
  orch -->|exchange → aud=discovery| disc
  disc -->|exchange → aud=mcp-proptech| mcp
  orch -. authz .-> opa
  disc -. authz .-> opa
  mcp  -. authz .-> opa
  disc -->|chat completions| llm
  mcp  -->|tenant graph| falkor
  disc -->|checkpoints| redis
  orch -.->|OTLP| otel
  disc -.->|OTLP| otel
  otel --> graf
  mcp -. registered with .-> obot
```

### PII dataplane

Agents **never call a model provider directly** and hold **no provider API key**.
The discovery agent's model is bound (`src/utils/agent.py::with_model`) to the
platform LiteLLM proxy (`http://platform-litellm:4000/v1`) using the LiteLLM master
key. LiteLLM runs a **pre-call Presidio guardrail** that redacts PII before the
prompt leaves the cluster, and records token counts + spend (Prometheus + Postgres).
So routing through LiteLLM gives PII masking and metering for free.

> Two leak paths we deliberately bound: (1) the Redis checkpointer stores the *raw*
> conversation (masking is at the LiteLLM boundary, not in agent memory) — it uses a
> dedicated Redis DB index and is dev-only; (2) OTLP spans carry latency/flow only,
> never prompt bodies (`src/utils/telemetry.py`).

### Token / spend monitoring

LiteLLM exposes token + spend metrics to Prometheus and the admin UI (`:4000/ui`).
We ship a Grafana dashboard (`deploy/grafana/litellm-tokens-dashboard.json`) as a
labelled ConfigMap the platform Grafana sidecar auto-loads. Agent traces flow via
OTLP to the collector and are visible in Tempo; the A2A/MCP **authz audit lines**
(`src/utils/audit.py`) land in Loki.

### MCP gateway relationship

`proptech-mcp` is a FastMCP server. **Obot** (`platform-obot:8080`) is the platform's
MCP federation gateway/registry — register a server once and reach it (and every
other) through a single Obot endpoint. We register proptech-mcp with Obot
(`deploy/register-mcp.sh`) and smoke-test the federated path. For the POC the
discovery agent calls proptech-mcp **directly** (one fewer hop); Obot is the
forward-looking single-endpoint story for when many MCP servers exist.

### AuthN / AuthZ (the security spine)

Closes the reference designs' header-trust gap (`x-tenant-id` was spoofable). Every
A2A and MCP hop requires a valid, **audience-bound** Keycloak JWT; **tenant comes
from the verified `tenant` claim** and drives which FalkorDB graph is read. OPA makes
the contextual allow/deny decision. *Authorize the action, not the agent.*

Full delegation chain (each hop gets a narrowed, audience-bound token; the raw user
token never travels past the orchestrator):

```mermaid
sequenceDiagram
    autonumber
    actor U as Browser alice acme
    participant KC as Keycloak
    participant FE as frontend
    participant OR as orchestrator
    participant DI as discovery
    participant MC as proptech-mcp
    participant OPA as OPA
    participant FK as FalkorDB

    U->>KC: PKCE login
    KC-->>U: user token (aud=agent-orchestrator, tenant=acme)
    U->>FE: ask "office buildings in Berlin?"
    FE->>OR: A2A message/stream + Bearer(user token)
    OR->>OR: validate aud=agent-orchestrator
    OR->>OPA: may invoke discovery? (tenant, scopes)
    OPA-->>OR: allow
    OR->>KC: token exchange → aud=agent-discovery
    KC-->>OR: discovery token
    OR->>DI: A2A + Bearer(aud=agent-discovery)
    DI->>OPA: may use tool?
    OPA-->>DI: allow
    DI->>KC: token exchange → aud=mcp-proptech, scope=building:read
    KC-->>DI: mcp token
    DI->>MC: call search_buildings + Bearer(aud=mcp-proptech)
    MC->>MC: validate aud + scope building:read
    MC->>OPA: may call tool for tenant?
    OPA-->>MC: allow
    MC->>FK: select_graph("tenant:acme") + parameterised Cypher
    FK-->>MC: buildings
    MC-->>DI: results
    DI-->>OR: completed (answer + buildings)
    OR-->>FE: SSE completed
    FE-->>U: render answer
```

The same path also carries the **clarifying-question loop**: when discovery returns
`input_required`, the orchestrator relays it up as an A2A `input-required` state; the
user's reply resumes the same `thread_id` from the Redis checkpoint.

Key code: `src/utils/auth.py` (JWKS → `Principal`), `tokens.py` (token exchange),
`authz.py` (OPA client, `deploy/opa/{a2a,mcp}.rego`), `agent.py::Executor` (inbound
auth + OPA per A2A request), `servers/proptech/main.py` (auth + OPA per MCP tool),
`tenancy.py` (tenant strictly from the verified claim).

### Trust boundary

Only `proptech-frontend` egresses (cloud-provider-kind LoadBalancer / Ingress) — and
Keycloak, for browser login. Orchestrator, discovery, proptech-mcp and OPA stay
ClusterIP. The browser talks to the Next.js **server-side** route; `ORCHESTRATOR_URL`
never reaches the client.

```mermaid
flowchart TB
    browser[Browser]
    subgraph edge [Egress - reachable from host]
        fe[proptech-frontend]
        kc[platform-keycloak]
    end
    subgraph internal [ClusterIP - in-namespace only]
        or[orchestrator]
        di[discovery]
        mc[proptech-mcp]
        opa[OPA]
        fk[(FalkorDB)]
        llm[LiteLLM]
    end
    browser -->|login| kc
    browser -->|chat| fe
    fe -->|server-side only| or
    or --> di --> mc --> fk
    di --> llm
    or -.-> opa
    di -.-> opa
    mc -.-> opa
```

**Out of scope (dev POC):** per-tenant LiteLLM virtual keys; Vault/secret rotation
(k8s Secrets used); mTLS/service mesh; delegation beyond depth 2; a full per-tool
role catalog.

## Components

| Component | Path | Role |
|---|---|---|
| frontend | [frontend/](frontend/) | Next.js + Auth.js (Keycloak PKCE); chat with follow-up loop |
| orchestrator | [src/remote/orchestrator/](src/remote/orchestrator/) | A2A entry agent; delegates to discovery |
| discovery | [src/remote/discovery/](src/remote/discovery/) | A2A + LangGraph agent; two MCP tools |
| proptech-mcp | [src/servers/proptech/](src/servers/proptech/) | FastMCP server; tenant-scoped FalkorDB |
| OPA | [deploy/opa/](deploy/opa/) | A2A + MCP authorization policy |

## Run locally (Docker Compose)

Prereqs: the **agentic-platform** compose stack is up (it now includes a `keycloak`
service + the `agentic-dev` realm), and `127.0.0.1 keycloak` is in your `/etc/hosts`
(so the browser and containers resolve the same issuer hostname).

```bash
# 1. Platform up (in the agentic-platform repo)
docker compose up -d            # includes keycloak on :8080

# 2. This app
cp .env.example .env
uv lock
docker compose up --build       # frontend on http://localhost:8000

# 3. Seed the per-tenant building graphs (once)
docker compose exec mcp-proptech python -m src.servers.proptech.seed_graph
```

Open <http://localhost:8000>, sign in (**alice**/`password` = tenant `acme`, or
**bob**/`password` = tenant `globex`), and ask e.g. *"how many office buildings in
Berlin?"* Ambiguous questions trigger a clarifying follow-up.

## Deploy into the cluster (Helm)

Prereqs: platform up via its `deploy.sh --up` (incl. `platform-keycloak`,
`platform-falkordb`, `platform-litellm-secrets`), and `cloud-provider-kind` running
on the host for the frontend LoadBalancer.

```bash
deploy/deploy.sh                # build → kind load → helm install → seed → register MCP
kubectl -n agentic-platform get svc proptech-frontend   # external IP
```

## Develop

```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy src
```

## Step through the code (bypass the frontend)

Every A2A/MCP hop enforces a Keycloak token + OPA, so for local stepping set
`PROPTECH_DEV_NOAUTH=1` — it swaps in a synthetic `Principal` (tenant from
`PROPTECH_DEV_TENANT`, default `acme`) and skips JWT validation, token exchange and
OPA. **Dev only**; it logs a loud warning. Drive the agents from the terminal with
the CLI instead of the browser:

```bash
# Stack up in Compose with auth bypassed
PROPTECH_DEV_NOAUTH=1 docker compose up --build
docker compose exec mcp-proptech python -m src.servers.proptech.seed_graph

# Drive the orchestrator (or --target discovery) from the host
uv run python -m src.cli.client "how many office buildings in Berlin?"
uv run python -m src.cli.client --target discovery "tell me about ACM-001"
```

To **step with a debugger**, run one agent on the host (against Compose-published
ports) while the rest stay in Compose. Point it at the localhost config and set a
breakpoint (`breakpoint()` or your IDE):

```bash
PROPTECH_CONFIG=config/config.local.yaml PROPTECH_DEV_NOAUTH=1 \
  uv run python -m src.remote.discovery.main      # now serving on :10001
# in another shell:
uv run python -m src.cli.client --target discovery "which logistics assets do we have?"
```

The CLI handles the `input-required` follow-up loop interactively. With real auth,
omit `PROPTECH_DEV_NOAUTH` and pass `PROPTECH_TOKEN=<access_token>` to the CLI.

# ProcureGuard
## Evidence-backed procurement specialists for construction

ProcureGuard links procurement risk indicators to original records, reconciles invoices against delivery evidence, and compares bids on common scope. It exposes four tools through the official MCP Python SDK and HTTP APIs. The polished browser dashboard includes a data-driven overview, purchase activity chart, risk breakdown, investigation queue, four-step guided demo and editable JSON workbench for new inputs.

**Status:** runnable local prototype; tested API and MCP interfaces. No real-world fraud accuracy claim. Event identity, team eligibility, repository publication and final submission remain to be confirmed. See `submission/COMPLIANCE.md`.

## Quick start — Python 3.12

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 3000
```

Windows activation: `.venv\Scripts\activate`. Open http://localhost:3000 on the same computer. API docs: http://localhost:3000/docs. Use **Agent workspace** to load a sample, edit values or import JSON, run a specialist and download its structured output. No API key required. Installation requires package access; inference uses no network.

Container alternative (provided; container build not tested here):

```sh
docker build -t procureguard .
docker run --rm -p 127.0.0.1:3000:3000 procureguard
```

Container review history is ephemeral unless storage is mounted. Local Python review history persists in `audit.db`.

## Connect an MCP host

Run `python mcp_server.py` for stdio transport. Example client configuration; replace both absolute paths for your machine:

```json
{
  "mcpServers": {
    "procureguard": {
      "command": "/absolute/path/ProcureGuard/.venv/bin/python",
      "args": ["/absolute/path/ProcureGuard/mcp_server.py"]
    }
  }
}
```

Tools:

| Tool | Input | Output |
|---|---|---|
| `procurement_integrity` | `dataset` | Purchase, invoice, vendor and bid indicators |
| `delivery_reconciliation` | `dataset` | Receipt discrepancies, overbilling, missing-evidence handoffs |
| `bid_leveling` | `request` | Scope comparison, exclusions, lowest comparable quote or abstention |
| `investigate_procurement` | `dataset` | Composed integrity and reconciliation result with execution trace |

A generic MCP client is tested. Production Amber connectivity is not claimed. MCP tools are stateless, read-only computations; each response includes confidence, citations and a human-review handoff. Dashboard review actions are separate and persist locally.

## Run on new data

```sh
curl http://localhost:3000/api/agents/investigate \
  -H 'Content-Type: application/json' \
  --data-binary @examples/procurement.json
curl http://localhost:3000/api/agents/bid-leveling \
  -H 'Content-Type: application/json' \
  --data-binary @examples/bid-leveling.json
```

Schemas are in `examples/*.schema.json` and OpenAPI. Every source record needs a document and 1-based row; optional page numbers are supported. IDs must be globally unique. Data must use one currency and internally consistent net amounts. The caller must normalize tax/freight and currencies before ingestion. Inputs with orphan references, negative amounts, unknown fields or inconsistent PO totals are rejected.

No PDF/OCR ingestion is implemented: the input contract is structured JSON with source references. Provenance describes what the caller supplied; the server does not verify the real-world authenticity of a document or company. Only use synthetic or appropriately authorized nonconfidential data in this unauthenticated local demo.

## Detection design

- Exact normalized bank matching ignores empty values.
- Configurable purchase splitting groups vendor, project, category and unit within a bounded date window.
- Duplicate invoices use vendor, normalized reference and amount; payable duplication still needs verification.
- Final-receipt reconciliation aggregates unique invoices and receipt quantities; missing/partial evidence produces explicit warnings.
- Overbilling checks aggregate billed quantities against the PO.
- Price anomalies compare earlier category/unit peers, citing all peers. Specifications, taxes, freight, market movement and quantity breaks still need human validation.
- Bid rotation requires repeated winning order within the same co-bidder cohort. This is an indicator, not proof of collusion.
- Isolation Forest generates an exploratory watchlist from quantity, unit price and total amount. It is fitted per dataset with 80 trees, fixed seed 42, contamination 0.05; disabled below 20 POs. It is not a trained fraud classifier.
- Bid leveling abstains on missing/extra scope, excluded scope, mismatched units/quantities, commercial exclusions and mixed currencies. It never invents replacement prices or awards a contract.

Confidence is an explicit heuristic for indicator/evidence strength: .98 exact matching, .80 split pattern, .65 price/rotation, .90 final receipt mismatch, .95 ordered-quantity mismatch and complete bid scope. It is **not calibrated probability of fraud**. All findings and recommendations require human review. An empty result means no configured indicator was detected, not that the data is fraud-free.

## Verification and performance

```sh
python test_app.py
python test_mcp.py
python demo_capture.py
```

`submission/evaluation.json` records checks and locally measured latency. The synthetic tests include new randomized values/identifiers, controls and abstentions. They do not establish real-world accuracy or held-out ML performance. `test_mcp.py` launches a real MCP subprocess and checks initialization, tool discovery, structured responses and validation failure.

Models: scikit-learn 1.8.0 IsolationForest. Other specialists and the evidence assistant are deterministic; no LLM or open-weight language model is connected. External API cost per run: USD 0. Local CPU, electricity and hosting are not priced. Runtime is measured on each request and depends on data and hardware. Dependency versions are pinned. CI configuration is included but remote CI has not run until the repository is published.

## Architecture

```
JSON + source refs → Pydantic validation → shared Dataset v1.0
    ├─ integrity rules + IsolationForest
    ├─ invoice / receipt reconciliation
    └─ bid scope comparison (shared Source v1.0)
          ↓
structured findings + confidence + evidence + human handoff
          ↓
MCP stdio / FastAPI / browser workbench
```

Local case actions use SQLite and a SHA-256 hash chain. There is no external anchor or blockchain consensus: edits to retained events are detectable, but full rewrites and tail deletion are not. No email, chat, payment or contract-award operation occurs. “Escalate · demo” only records a local action. There is no authenticated reviewer identity, RBAC, production ERP integration or multi-tenant protection.

## Data and provenance

`app.py:seed` generates fictional construction procurement records with random seed 42 and explicit planted scenarios. Every input/sample and presentation labels these as synthetic; no fictional supplier is presented as a discovered real company. `examples/bid-leveling.json` is a constructed scope-comparison exercise. Source coordinates refer to the bundled `synthetic/` input artifacts; row is the 1-based record index in each JSON array, not a physical text line. Ground truth is expressed separately in tests and is not supplied to detectors.

The attached ProcureGuard dossier informed the concept. The Shutter Sprint PDFs are unrelated. This implementation was created with AI coding assistance during this conversation; the team should review all code and disclose tool use if the organizers require it. The team's eligibility and ownership declarations cannot be inferred from generated code.

## Submission package

- `submission/ProcureGuard-pitch.pptx` and PDF: editable 10-slide pitch and portable copy.
- `submission/ProcureGuard-demo.mp4`: captioned API demonstration using captured execution results; not a screen recording of the dashboard.
- `submission/DEMO_SCRIPT.md`: optional spoken walkthrough.
- `submission/COMPLIANCE.md`: verified requirements and unresolved submission gates.
- `submission/DEVPOST_DRAFT.md`: editable submission text, with pending team/repository fields.
- `submission/evaluation.json`: reproducible synthetic checks and local measurements.

The deck's team slide must be completed by the team. Review, publish the repo and video, verify links without your login, and submit through the official portal before its deadline. Do not claim first place, production readiness, measured fraud savings or real-world accuracy.

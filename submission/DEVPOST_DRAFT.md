# ProcureGuard — Evidence before approval

Track: 03 / Vertical Agents. Specialty: construction procurement integrity, receipt reconciliation and bid scope comparison.
Division: PENDING TEAM CONFIRMATION.
Team names and affiliations: PENDING.
Repository URL: PENDING.
Demo video URL: PENDING.

## Inspiration
A construction procurement decision spans vendors, bids, purchase orders, invoices and receipts. A low bid may exclude commissioning; a billed quantity may exceed the final receipt; apparently separate orders may cross an approval threshold in aggregate. We built an evidence layer that lets a reviewer investigate these discrepancies without losing the original context.

## What it does
ProcureGuard exposes an interoperable specialist suite through MCP and HTTP. It takes source-referenced structured records, validates their consistency, finds indicators, and returns JSON with citations, confidence, alternatives and human review actions. A bid-leveling specialist compares like-for-like scope and declines to rank incomplete or incompatible quotes. A browser workbench lets judges change inputs and rerun the same engine.

## How we built it
Python, FastAPI, Pydantic, the official MCP Python SDK, scikit-learn IsolationForest, SQLite and a dependency-free HTML/JavaScript interface. The core rules are deterministic and auditable; ML supplies an additional exploratory outlier watchlist. Case actions create a local hash-linked review history.

## Evidence and results
See evaluation.json for reproducible synthetic regression checks and measured latency. We test randomized unseen purchase cases, benign controls, partial and missing delivery evidence, malformed inputs, source resolution, bid scope and currency mismatches, and the real MCP protocol. These checks are not a claim of production accuracy. No paid inference API is used; local hosting/compute costs are excluded.

## Challenges and limitations
Real-world entity resolution, fraud labels, confidence calibration and heterogeneous documents require further work. We explicitly label synthetic examples, avoid treating an anomaly as proof of fraud, and require human review. The assistant is deterministic, not an LLM; local audit hashes are not an immutable blockchain. Desktop browser checks passed for the main workflows. Mobile rendering and the container build remain unverified.

## What is next
Validate against authorized domain examples, add document ingestion with precise citations, authenticated reviewer workflows, broader procurement-system adapters and externally anchored audit records. Benchmark a grounded language model only where it improves extraction or investigation quality.

## Disclosure
This project was developed with AI coding assistance. Team members must review the implementation and confirm eligibility, originality, rights and event-specific declarations before submitting. No live production integration or real-world cost savings are claimed.

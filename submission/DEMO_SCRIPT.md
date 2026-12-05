# Demo walkthrough — target 2–4 minutes

The included captioned video uses actual outputs from `demo_capture.py`. It is an API walkthrough, not a dashboard screen recording. For a narrated recording, read/adapt this script while running the app or MCP client.

1. “ProcureGuard is an evidence-backed specialist suite for construction procurement. All records shown are synthetic. Amber or another MCP host can call its four tools.”
2. “We supply 217 records with source document and row references. The engine validates their IDs, amounts and relationships before analysis.”
3. “Three orders total ₹146,500 within the configured seven-day window. Each is below ₹50,000. This is a review indicator, not a fraud conclusion. The output includes the contributing records and a legitimate alternative explanation.”
4. “A duplicate invoice is matched by vendor, reference and amount. We then reconcile unique invoices against final receipts so duplicate ingestion does not double-count the delivery discrepancy.”
5. “Now we change the input: a new project and different amounts. The agent recalculates the result; moving an order outside the date window removes the split-purchase finding.”
6. “For bid comparison, the lowest headline price excludes commissioning. ProcureGuard withholds that quote from the comparable set and identifies the lowest complete scope. If all bids are incomplete, it abstains.”
7. “Each result contains JSON, source locations, numeric heuristic confidence, runtime and human handoff. There are no paid API calls; infrastructure costs are excluded.”
8. “Tests cover seeded findings, unseen values, negative controls and the MCP handshake. Our next step is domain validation on authorized examples. We do not claim these synthetic checks establish real-world accuracy.”

Before publishing: supply team details, confirm event identity, review all video captions, verify duration, and test the published link without organizer-specific credentials.

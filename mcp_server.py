"""Official SDK stdio MCP server. Run: python mcp_server.py"""
from typing import Any
from mcp.server.fastmcp import FastMCP
from engine import Dataset, LevelRequest, investigate, level_bids
mcp=FastMCP('ProcureGuard procurement specialists')

@mcp.tool()
def procurement_integrity(dataset:Dataset)->dict[str, Any]:
    """Inspect supplied vendor, purchase and bidding records; return cited risk indicators, confidence and human handoff. No external action."""
    return investigate(dataset,'integrity')

@mcp.tool()
def delivery_reconciliation(dataset:Dataset)->dict[str, Any]:
    """Reconcile unique invoices against POs and final receipts; abstain on missing or partial evidence."""
    return investigate(dataset,'reconciliation')

@mcp.tool()
def bid_leveling(request:LevelRequest)->dict[str, Any]:
    """Compare quoted scope without inventing missing prices or converting currencies. Requires human award approval."""
    return level_bids(request)

@mcp.tool()
def investigate_procurement(dataset:Dataset)->dict[str, Any]:
    """Compose integrity and delivery specialists using one dataset. Returns shared evidence, trace, runtime and cost."""
    return investigate(dataset)

if __name__=='__main__': mcp.run(transport='stdio')

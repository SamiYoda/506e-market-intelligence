# 506E Market Intelligence
Read-only MCP for the six EVE Tycoon public market endpoints. No EVE login required.

Python 3.11+:
```
python -m pip install -r requirements.txt
python server.py
```
Default transport is stdio. For a compatible HTTP host set MCP_TRANSPORT=streamable-http and PORT=8000 (or the host's port). Endpoint /mcp. Restrict network access if deploying privately. No authentication is implemented by this source.

API cache honors Expires; fallback five minutes, history one day. Order listings are paginated by side. Buy order range, minimum quantity and station access must be checked before interpreting arbitrage. Historical days returns latest available daily entries, not necessarily consecutive calendar days. No refining/manufacturing calculator included; those require separate material data and fees.

API docs: https://evetycoon.com/docs

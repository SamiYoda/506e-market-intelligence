import os
import time
from email.utils import parsedate_to_datetime
from threading import Lock

import httpx
from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

mcp = FastMCP(
    '506E Market Intelligence',
    host='0.0.0.0',
    port=int(os.getenv('PORT', '8000')),
    stateless_http=True,
    json_response=True,
    streamable_http_path='/mcp',
)
BASE = 'https://evetycoon.com/api'
cache = {}
lock = Lock()


@mcp.custom_route('/health', methods=['GET'])
async def health(request: Request) -> JSONResponse:
    return JSONResponse({'status': 'ok', 'service': '506E Market Intelligence'})


def fetch(path, params=None):
    params = {k:v for k,v in (params or {}).items() if v is not None}
    key = (path, tuple(sorted(params.items())))
    with lock:
        now = time.time()
        if key in cache and cache[key][0] > now:
            return cache[key][1]
        with httpx.Client(timeout=40, headers={'User-Agent':'506E-Market-Intelligence/1.0'}) as client:
            r = client.get(BASE + path, params=params)
            r.raise_for_status()
            data = r.json()
        fallback = 86400 if '/history/' in path else 300
        try:
            expiry = parsedate_to_datetime(r.headers['Expires']).timestamp()
        except (KeyError, ValueError, TypeError, OverflowError):
            expiry = time.time() + fallback
        if len(cache) >= 256:
            cache.pop(next(iter(cache)))
        cache[key] = (expiry, data)
        return data


@mcp.tool()
def market_orders(type_id: int, region_id: int | None = None, system_id: int | None = None, location_id: int | None = None, side: str = 'all', limit: int = 50, offset: int = 0) -> dict:
    """List market orders with location names, sorted by best price per side. Use filters to narrow region/system/station. Paginate each side with offset and limit (max 500)."""
    if side not in ('all','buy','sell') or not 1 <= limit <= 500 or offset < 0:
        raise ValueError('Invalid side, limit or offset')
    d = fetch(f'/v1/market/orders/{type_id}', {'regionId':region_id,'systemId':system_id,'locationId':location_id})
    orders = d['orders']
    out = {'itemType':d.get('itemType'), 'offset':offset,'limit_per_side':limit}
    for s in ('buy','sell'):
        if side not in ('all',s): continue
        rows = sorted((o for o in orders if o['isBuyOrder'] == (s=='buy')), key=lambda o:o['price'], reverse=s=='buy')
        page = []
        for o in rows[offset:offset+limit]:
            loc,sys = str(o['locationId']),str(o['systemId'])
            page.append({**o,'locationName':d.get('stationNames',{}).get(loc) or d.get('structureNames',{}).get(loc),'system':d.get('systems',{}).get(sys)})
        out[s] = {'total':len(rows),'orders':page}
    return out


@mcp.tool()
def market_stats(region_id:int,type_id:int,system_id:int|None=None,location_id:int|None=None):
    """Get filtered market statistics, top/bottom five percent volume-weighted prices and outlier counts."""
    return fetch(f'/v1/market/stats/{region_id}/{type_id}',{'systemId':system_id,'locationId':location_id})


@mcp.tool()
def market_history(region_id:int,type_id:int,days:int=30):
    """Get daily regional price and volume history; dates are milliseconds since epoch."""
    if not 1 <= days <= 500: raise ValueError('days must be 1–500')
    rows=fetch(f'/v1/market/history/{region_id}/{type_id}')
    return sorted(rows,key=lambda x:x['date'])[-days:]


@mcp.tool()
def market_regions():
    """List market region IDs and names."""
    return fetch('/v1/market/regions')


@mcp.tool()
def market_groups():
    """List all market groups and their hierarchy."""
    return fetch('/v1/market/groups')


@mcp.tool()
def market_group_types(group_id:int):
    """List item types in a market group."""
    return fetch(f'/v1/market/groups/{group_id}/types')


if __name__ == '__main__':
    mcp.run(transport=os.getenv('MCP_TRANSPORT', 'streamable-http'))

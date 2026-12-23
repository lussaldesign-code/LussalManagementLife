import os, math
import httpx
from fastapi import FastAPI, Header, HTTPException
from secrets import compare_digest
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
@app.get('/health')
def health(): return {'service':'wicraft-cloud-probe','version':'11.0.5'}
@app.get('/status')
async def status(authorization: str = Header(default='')):
    token=os.getenv('PROBE_TOKEN','').strip()
    if not token or not compare_digest(authorization.encode(),('Bearer '+token).encode()): raise HTTPException(401,'Unauthorized')
    key=os.getenv('ALSTORE_API_KEY','').strip()
    url=os.getenv('ALSTORE_RESOURCES_URL','').strip()
    if not key or not key.isascii() or not key.isprintable() or not url.startswith('https://'): raise HTTPException(503,'Configuration invalid')
    try:
        async with httpx.AsyncClient(timeout=10,trust_env=False,follow_redirects=False) as client:
            r=await client.get(url,headers={'Authorization':'Bearer '+key,'Accept':'application/json'})
    except httpx.HTTPError: raise HTTPException(502,'Upstream connection failed') from None
    if r.status_code!=200: raise HTTPException(502,{'upstream_status':r.status_code,'content_type':r.headers.get('content-type','').split(';')[0],'cf_ray':r.headers.get('cf-ray')})
    try:
        a=r.json()['attributes']; v=a['resources']; nums=[float(v[k]) for k in ('cpu_absolute','memory_bytes','disk_bytes','uptime')]
        state=a['current_state']
        if not all(math.isfinite(n) and n>=0 for n in nums) or state not in ('running','starting','stopping','offline'): raise ValueError()
    except (ValueError,TypeError,KeyError): raise HTTPException(502,'Invalid upstream response') from None
    return {'connected':True,'source':'live','state':state,'cpu_percent':nums[0],'memory_mb':round(nums[1]/1048576,2),'disk_mb':round(nums[2]/1048576,2),'uptime_ms':nums[3]}

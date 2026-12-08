import os

from fastapi import APIRouter, HTTPException, Request

from .upstream import forward

SHARDS = int(os.getenv('SHARDS', '1'))
router = APIRouter()


@router.api_route('/{path:path}', methods=['GET','POST'])
async def gateway(path: str, request: Request):
    first = path.split('/')[0]
    service = {'users':'profiles','sessions':'tracking','debug':'tracking','reports':'reporting'}.get(first)
    if not service:
        raise HTTPException(404,'Route not found')
    if first == 'reports' and SHARDS > 1:
        try:
            service = f'reporting{int(path.split("/")[1]) % SHARDS}'
        except (ValueError,IndexError) as exc:
            raise HTTPException(422,'Numeric user ID required') from exc
    return await forward(request,service,'/'+path)

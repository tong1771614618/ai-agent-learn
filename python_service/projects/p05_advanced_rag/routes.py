"""项目 5: 高级 RAG + Agentic Search — FastAPI 路由"""

from fastapi import APIRouter, HTTPException
from .schemas import AgenticSearchRequest
from . import ai_service

router = APIRouter(prefix="/p05", tags=["项目5: 高级RAG+Agentic Search"])

@router.post("/search")
async def search(request: AgenticSearchRequest):
    try:
        return ai_service.agentic_search(request.message, request.session_id)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Agentic RAG 搜索失败: {str(e)}")

"""项目 5: 高级 RAG + Agentic Search — 数据模型"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class AgenticSearchRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class SearchStep(BaseModel):
    """一次搜索步骤的记录"""
    query: str
    method: str = "hybrid"     # hybrid / vector / keyword
    results_count: int = 0
    top_score: float = 0.0

"""
==========================================================================
  AI 知识点: FastAPI Router（路由注册）
==========================================================================

  【概念: APIRouter 的作用】

  FastAPI 的路由系统和 Laravel 类似：
  - Laravel: Route::post('/chat', [Controller::class, 'method'])
  - FastAPI: @router.post("/chat") + async def chat()

  区别在于 FastAPI 使用 APIRouter 实现模块化：
  - 每个项目有自己的 router（如 /p09）
  - main.py 里 include_router() 把所有路由注册到一起

  对比 Laravel 的路由分组：
    // Laravel
    Route::prefix('v9')->group(function () {
        Route::post('/chat', [Controller::class, 'chat']);
    });

    # FastAPI
    router = APIRouter(prefix="/p09")
    @router.post("/chat")
    async def chat(request: ChatRequest): ...

  【概念: 异常处理（HTTPException）】

  FastAPI 用 raise HTTPException 返回错误响应：
  - 等价于 Laravel 的 abort(500, 'message')
  - 自动转为 JSON 格式的 {"detail": "message"}

  为什么要 try/except？
  因为 Python 的未捕获异常会返回 500 + HTML 错误页（FastAPI 默认行为），
  而我们希望返回统一的 JSON 错误信息给前端。

  上游：main.py 的 include_router() 注册此 router
  下游：调用 ai_service.chat() 执行 Multi-Agent 编排
==========================================================================
"""

from fastapi import APIRouter, HTTPException
from .schemas import ChatRequest
from . import ai_service

router = APIRouter(
    prefix="/p09",
    tags=["项目9: Multi-Agent平台"],
)


@router.post("/chat")
async def chat(request: ChatRequest):
    """
    Multi-Agent 聊天接口

    与 P02/P04 的 chat 接口格式一致，
    但内部实现更复杂（Orchestrator → 子 Agent → 合并结果）。
    """
    try:
        return ai_service.chat(request.message, request.session_id)
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Multi-Agent 处理失败: {str(e)}")

"""
==========================================================================
  AI 知识点: FastAPI 统一入口（微服务网关模式）
==========================================================================

  启动方式：
    cd /Users/tong/ai-work/ai-agent-learn
    python3 -m uvicorn python_service.main:app --host 127.0.0.1 --port 8001 --reload

  【概念 1: PHP + Python 双服务架构】

  为什么不让 PHP 直接调 LLM？
  ┌──────────────────────────────────────────────────────────────────┐
  │ PHP (Laravel)              │ Python (FastAPI)                    │
  ├────────────────────────────┼─────────────────────────────────────┤
  │ 擅长: Web 框架、路由、     │ 擅长: AI/ML 生态、异步、           │
  │ 数据库、前端渲染           │ 流式输出、向量计算                 │
  │                            │                                     │
  │ PHP 的 AI 生态很弱:        │ Python 的 AI 生态极强:              │
  │ - 没有 OpenAI 官方 SDK     │ - OpenAI / ChromaDB / torch         │
  │ - 没有向量数据库库         │ - sentence-transformers             │
  │ - 异步支持差               │ - StreamingResponse                 │
  └────────────────────────────┴─────────────────────────────────────┘

  所以采用"PHP 做 Web 层 + Python 做 AI 层"的双服务架构：
    浏览器 → PHP（路由/鉴权/页面渲染）
              ↓ HTTP POST
            Python（AI 逻辑/LLM 调用/向量搜索）
              ↓ 返回 JSON
            PHP → 浏览器

  这是企业中非常常见的模式（Java + Python / Go + Python 等）。

  【概念 2: uvicorn --reload 的工作原理】

  --reload 参数让 uvicorn 监听文件变化，自动重启服务：
  - 你修改了 ai_service.py → 保存 → uvicorn 自动重启 → 新代码生效
  - 不需要手动 Ctrl+C → 再启动

  原理：uvicorn 使用 watchdog 库监听文件系统事件，
  检测到 .py 文件变化后 fork 一个新的 worker 进程。

  注意：--reload 只用于开发环境，生产环境不要用（性能差）。

  【概念 3: include_router（路由模块化）】

  FastAPI 的 include_router 类似 Laravel 的 Route::group：
  - 每个项目有自己的 APIRouter（定义在 routes.py）
  - main.py 负责"注册"所有 router
  - 新增项目只需要加两行代码

  对比 Laravel：
    // Laravel: routes/api.php
    Route::prefix('v2')->group(function () {
        Route::post('/chat', [Controller::class, 'chat']);
    });

    # FastAPI: main.py
    from projects.p02.routes import router
    app.include_router(router)  # prefix 在 router 内部定义

  【概念 4: 为什么 import 写在函数外面？（懒加载 vs 预加载）】

  本文件在底部直接 import 所有 router（预加载模式）：
  - 服务启动时一次性加载所有项目模块
  - 好处：启动时就能发现 import 错误
  - 坏处：启动稍慢（但本地开发无所谓）

  如果项目很多（>50个），可以改为懒加载：
  @app.on_event("startup")
  async def load_routers():
      from projects.p01.routes import router
      app.include_router(router)

  上游：uvicorn 启动时加载本文件
  下游：各项目的 routes.py → ai_service.py → LLM
==========================================================================
"""

from fastapi import FastAPI

app = FastAPI(
    title="AI Agent Learn - AI Service",
    description="AI Agent 学习项目统一 AI 服务（9 个子项目）",
    version="0.7.0",
)


# ─── 健康检查（所有项目共用）──────────────────────────────────
@app.get("/health")
async def health():
    """健康检查 — 用于确认 Python AI 服务是否正常运行"""
    return {"status": "ok", "service": "ai-service", "version": "0.7.0"}


# ─── 注册各项目路由 ───────────────────────────────────────────
# 每个项目有独立的 APIRouter，定义在自己的 routes.py 中
# prefix 在 routes.py 内部定义（如 /p01），这里不需要再加

from python_service.projects.p01_product_search.routes import router as p01_router
app.include_router(p01_router)

from python_service.projects.p02_agent.routes import router as p02_router
app.include_router(p02_router)

from python_service.projects.p03_rag_search.routes import router as p03_router
app.include_router(p03_router)

from python_service.projects.p04_hitl_agent.routes import router as p04_router
app.include_router(p04_router)

from python_service.projects.p05_advanced_rag.routes import router as p05_router
app.include_router(p05_router)

from python_service.projects.p07_code_analyzer.routes import router as p07_router
app.include_router(p07_router)

from python_service.projects.p08_mcp_sre.routes import router as p08_router
app.include_router(p08_router)

from python_service.projects.p09_multi_agent.routes import router as p09_router
app.include_router(p09_router)

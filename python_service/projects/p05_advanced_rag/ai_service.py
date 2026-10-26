"""
==========================================================================
  AI 知识点: Agentic RAG（智能体驱动的检索增强生成）
==========================================================================

  【概念: Agentic RAG — 让 Agent 自主决定怎么搜】

  P03 的 RAG 是固定流程：搜一次 → 用结果回答 → 结束
  P05 的 Agentic RAG 是 Agent 驱动：

    用户问题 → Agent 思考
      ├── "这个问题需要搜索" → 调用 search_knowledge
      ├── "结果不够，换个角度搜" → 改写 query → 再搜一次
      ├── "信息充足了" → 调用 answer_user 生成最终回答
      └── Agent Loop 最多 5 轮

  与 P02 的 Agent Loop 对比：
  ┌────────────────┬─────────────────────────────────────────┐
  │ P02 Agent      │ 工具: search_products, get_price        │
  │ P05 Agentic RAG│ 工具: search_knowledge, rewrite_query   │
  ├────────────────┼─────────────────────────────────────────┤
  │ 共同点         │ 都是 Agent Loop: LLM→工具→结果→继续/回答│
  │ 区别           │ P05 的工具是 RAG 检索操作               │
  └────────────────┴─────────────────────────────────────────┘

  三大升级一览：
  ┌───────────────────┬──────────────────┬───────────────────────────┐
  │ 升级              │ P03 (基础 RAG)   │ P05 (Agentic RAG)         │
  ├───────────────────┼──────────────────┼───────────────────────────┤
  │ 检索方式          │ 纯向量检索       │ 混合检索 (向量+关键词)     │
  │ 结果排序          │ 按向量距离       │ Re-ranking (LLM 重排序)   │
  │ 搜索轮数          │ 固定搜 1 次      │ Agent 自主决定搜几次       │
  │ 查询处理          │ 原样搜索         │ Query Rewriting (改写扩展) │
  └───────────────────┴──────────────────┴───────────────────────────┘

  上游：routes.py 调用 agentic_search()
  下游：Agent Loop 调用 hybrid_search + reranker，返回综合回答
==========================================================================
"""

import json
import time
import uuid
from typing import Optional
from python_service.shared.llm_client import client
from python_service.shared.logger import agent_log
from python_service.config import settings
from .prompts import SYSTEM_PROMPT, QUERY_REWRITE_PROMPT
from .hybrid_search import hybrid_search
from .reranker import rerank

log = agent_log("P05")


# ─── Agentic RAG 的工具定义 ──────────────────────────────────
#
# Agent 通过 Tool Calling 来控制搜索行为：
# - search_knowledge: 搜索知识库（混合检索 + Re-ranking）
# - rewrite_query: 改写查询（让 Agent 可以主动优化搜索）

AGENTIC_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "在知识库中搜索相关信息。使用混合检索（向量+关键词+重排序），返回最相关的知识片段。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词或问题",
                    },
                    "top_k": {
                        "type": "number",
                        "description": "返回结果数量，默认3",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rewrite_query",
            "description": "将用户问题改写为更精确的搜索关键词。适用于口语化或模糊的问题。",
            "parameters": {
                "type": "object",
                "properties": {
                    "original_query": {
                        "type": "string",
                        "description": "用户的原始问题",
                    },
                },
                "required": ["original_query"],
            },
        },
    },
]


def agentic_search(user_message: str, session_id: Optional[str] = None) -> dict:
    """
    Agentic RAG 搜索 — 项目 5 的核心函数

    与 P03 search() 的区别：
    1. 使用 Agent Loop（可能多轮搜索）
    2. 混合检索（向量 + 关键词）
    3. Re-ranking（LLM 重排序）
    4. Agent 可以自主改写查询

    返回值包含完整的搜索步骤记录（前端可展示搜索过程）
    """
    if session_id is None:
        session_id = str(uuid.uuid4())[:8]

    log.request(user_message)
    t0 = time.time()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    steps = []
    all_sources = []  # 累积所有搜索到的知识来源

    for round_num in range(5):  # 最多 5 轮 Agent Loop
        response = client.chat.completions.create(
            model=settings.QWEN_MODEL,
            messages=messages,
            tools=AGENTIC_TOOLS,
            tool_choice="auto",
            temperature=0.3,
        )

        message = response.choices[0].message

        if message.tool_calls:
            log.llm(round=round_num + 1, model=settings.QWEN_MODEL, temp=0.3,
                    usage=response.usage, decision="tool")

            msg_dict = {
                "role": "assistant", "content": message.content,
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in message.tool_calls
                ],
            }
            messages.append(msg_dict)

            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                tool_args = json.loads(tool_call.function.arguments)
                log.tool_decision(tool_name, tool_args)
                steps.append({"type": "tool_call", "tool": tool_name, "args": tool_args})

                if tool_name == "search_knowledge":
                    result_data = _execute_search(tool_args, all_sources, steps)
                elif tool_name == "rewrite_query":
                    result_data = _execute_rewrite(tool_args)
                else:
                    result_data = {"error": f"未知工具: {tool_name}"}

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result_data, ensure_ascii=False),
                })

        else:
            # Agent 给出最终回答
            log.answer(round=round_num + 1, usage=response.usage, preview=message.content)
            steps.append({"type": "answer", "content": message.content})
            log.complete(rounds=round_num + 1, time_s=time.time() - t0)

            return {
                "answer": message.content,
                "sources": all_sources,
                "steps": steps,
                "session_id": session_id,
                "rounds": round_num + 1,
            }

    # 超过最大轮数
    log.complete(rounds=5, time_s=time.time() - t0)
    return {
        "answer": "搜索轮次过多，请简化问题重试。",
        "sources": all_sources,
        "steps": steps,
        "session_id": session_id,
        "rounds": 5,
    }


def _execute_search(args: dict, all_sources: list, steps: list) -> dict:
    """执行知识库搜索（混合检索 + Re-ranking）"""
    query = args.get("query", "")
    top_k = min(args.get("top_k", 3), 5)

    t_search = time.time()

    # Step 1: 混合检索
    raw_results = hybrid_search(query, top_k=top_k * 2)
    search_ms = (time.time() - t_search) * 1000

    steps.append({
        "type": "search",
        "method": "hybrid",
        "query": query,
        "raw_count": len(raw_results),
        "duration_ms": round(search_ms, 1),
    })

    if not raw_results:
        return {"results": [], "message": "未找到相关内容"}

    # Step 2: Re-ranking
    t_rerank = time.time()
    reranked = rerank(query, raw_results, top_k=top_k)
    rerank_ms = (time.time() - t_rerank) * 1000

    steps.append({
        "type": "rerank",
        "duration_ms": round(rerank_ms, 1),
        "final_count": len(reranked),
    })

    # 累积来源（去重）
    existing_texts = {s.get("text", "")[:50] for s in all_sources}
    for r in reranked:
        if r["text"][:50] not in existing_texts:
            all_sources.append(r)

    return {
        "results": [
            {"text": r["text"], "source": r["source"],
             "category": r["category"], "score": r["score"]}
            for r in reranked
        ],
        "search_method": "hybrid + rerank",
        "total_found": len(reranked),
    }


def _execute_rewrite(args: dict) -> dict:
    """执行查询改写"""
    original = args.get("original_query", "")

    try:
        response = client.chat.completions.create(
            model=settings.QWEN_MODEL,
            messages=[{"role": "user", "content": QUERY_REWRITE_PROMPT.format(query=original)}],
            temperature=0.3,
            max_tokens=200,
        )
        rewritten = response.choices[0].message.content.strip()
        queries = [q.strip() for q in rewritten.split("\n") if q.strip()]

        return {
            "original": original,
            "rewritten_queries": queries[:3],
            "suggestion": f"建议依次搜索: {', '.join(queries[:3])}",
        }
    except Exception:
        return {
            "original": original,
            "rewritten_queries": [original],
            "suggestion": "改写失败，使用原始查询",
        }

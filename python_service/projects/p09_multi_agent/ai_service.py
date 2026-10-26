"""
==========================================================================
  AI 知识点: Multi-Agent 编排实现
==========================================================================

  【概念 1: 编排器 + 专业 Agent 的交互流程】

  1. 用户发消息 → Orchestrator
  2. Orchestrator 分析意图 → 调用 delegate_task(agent, task)
  3. delegate_task 创建子 Agent → 子 Agent 用自己的工具执行任务
  4. 子 Agent 返回结果 → Orchestrator 收到
  5. Orchestrator 可能继续委派其他 Agent
  6. Orchestrator 综合所有结果 → 给用户最终回答

  【概念 2: Agent 间的上下文隔离】

  每个子 Agent 有独立的:
  - System Prompt（只包含自己领域的知识）
  - 工具集（只包含自己需要的工具）
  - messages 数组（独立对话上下文）

  这样避免了 P02 单 Agent 的"Prompt 膨胀"问题。

  【概念 3: Multi-Agent 拓扑模式（进阶）】

  本项目用的是 Orchestrator-Workers 模式，但还有其他模式：

  ┌────────────────────┬──────────────────────────────────────────┐
  │ 拓扑模式           │ 适用场景                                 │
  ├────────────────────┼──────────────────────────────────────────┤
  │ Orchestrator-Workers│ 通用场景，一个主控+多个专家（本项目） ← │
  │ Sequential Pipeline │ 流水线：分析→生成→审核（如内容生产）   │
  │ Hierarchical       │ 多层级：总监→经理→执行者（复杂组织）     │
  │ Debate / Voting    │ 多 Agent 辩论投票（提高准确性）           │
  │ Peer-to-Peer       │ 无中心，Agent 间直接通信（研究前沿）     │
  └────────────────────┴──────────────────────────────────────────┘

  选择哪种？
  - 业务场景明确 → Orchestrator-Workers（本项目）
  - 流程固定（A→B→C）→ Sequential Pipeline
  - 需要高可靠性 → Debate / Voting
  - 超复杂系统 → Hierarchical

  【概念 4: Agent Registry 模式（注册表）】

  AGENT_REGISTRY 用字典存储所有 Agent 的配置，好处是：
  - 新增 Agent 只需往字典里加一条记录
  - 运行时动态查找（Orchestrator 通过 agent_name 找到配置）
  - 配置和逻辑分离（Prompt、工具、执行函数都集中管理）

  这和 Laravel 的 Service Container 思想类似：
  注册时绑定（bind），使用时解析（resolve）。

  上游：routes.py 调用 chat()
  下游：Orchestrator Agent Loop → delegate_task → 子 Agent → 合并结果
==========================================================================
"""

import json
import time
import uuid
from typing import Optional
from python_service.shared.llm_client import client
from python_service.shared.logger import agent_log
from python_service.config import settings
from .prompts import (
    ORCHESTRATOR_PROMPT,
    PRODUCT_AGENT_PROMPT,
    SERVICE_AGENT_PROMPT,
    ORDER_AGENT_PROMPT,
)

log = agent_log("P09")

# ─── 专业 Agent 注册表（Agent Registry）────────────────────────
#
# 每个 Agent 的定义包含：
# - prompt: 该 Agent 的 System Prompt
# - tools: 该 Agent 可用的工具定义
# - executor: 工具执行函数

AGENT_REGISTRY = {}


def _init_registry():
    """
    延迟初始化注册表（避免循环导入）

    【AI 知识点: 循环导入（Circular Import）】

    如果用普通 import（文件顶部），会出现：
      p09/ai_service.py → import p02/tools.py
      p02/tools.py → import shared/llm_client.py
      shared/llm_client.py → import config.py
      如果 config.py 又 import p09/ai_service.py → 💥 循环！

    Python 的 import 是"执行"模块代码，不是简单的文件复制。
    循环导入时，模块还没加载完就被引用 → AttributeError 或 ImportError。

    解决方案：把 import 放进函数里（延迟到第一次调用时才执行）。
    此时所有模块都已加载完毕，不会循环。

    这和 PHP 的 autoload 机制不同：
    PHP 是按需加载（用到类时才 require），不存在循环导入问题。
    Python 是预加载（import 时执行整个模块），需要注意顺序。
    """
    if AGENT_REGISTRY:
        return

    from python_service.projects.p02_agent.tools import TOOLS as P02_TOOLS, execute_tool as p02_exec
    from python_service.projects.p05_advanced_rag.ai_service import agentic_search
    from python_service.projects.p04_hitl_agent.tools import TOOLS as P04_TOOLS, execute_tool as p04_exec

    AGENT_REGISTRY["product_agent"] = {
        "prompt": PRODUCT_AGENT_PROMPT,
        "tools": P02_TOOLS,
        "execute": p02_exec,
    }
    AGENT_REGISTRY["service_agent"] = {
        "prompt": SERVICE_AGENT_PROMPT,
        "tools": [{
            "type": "function",
            "function": {
                "name": "search_knowledge",
                "description": "在知识库中搜索答案",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        }],
        "execute": lambda name, args: _service_agent_exec(args.get("query", "")),
    }
    AGENT_REGISTRY["order_agent"] = {
        "prompt": ORDER_AGENT_PROMPT,
        "tools": P04_TOOLS,
        "execute": p04_exec,
    }


def _service_agent_exec(query: str) -> str:
    """Service Agent 工具执行：调用 P05 的 RAG 搜索"""
    from python_service.projects.p05_advanced_rag.hybrid_search import hybrid_search
    from python_service.projects.p05_advanced_rag.reranker import rerank

    results = hybrid_search(query, top_k=3)
    if results:
        reranked = rerank(query, results, top_k=3)
        texts = [r["text"] for r in reranked]
        return json.dumps({"results": texts}, ensure_ascii=False)
    return json.dumps({"results": [], "message": "未找到相关内容"})


# ─── Orchestrator 的工具定义 ──────────────────────────────────

ORCHESTRATOR_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "delegate_task",
            "description": "将任务委派给专业 Agent 处理",
            "parameters": {
                "type": "object",
                "properties": {
                    "agent": {
                        "type": "string",
                        "description": "目标 Agent: product_agent / service_agent / order_agent",
                        "enum": ["product_agent", "service_agent", "order_agent"],
                    },
                    "task": {
                        "type": "string",
                        "description": "具体的任务描述",
                    },
                },
                "required": ["agent", "task"],
            },
        },
    },
]


def chat(user_message: str, session_id: Optional[str] = None) -> dict:
    """
    Multi-Agent 聊天入口

    流程：
    1. Orchestrator 分析用户意图
    2. 调用 delegate_task 委派给专业 Agent
    3. 专业 Agent 独立执行（有自己的 Agent Loop）
    4. Orchestrator 收到结果，综合回答
    """
    _init_registry()

    if session_id is None:
        session_id = str(uuid.uuid4())[:8]

    log.request(user_message)
    t0 = time.time()

    messages = [
        {"role": "system", "content": ORCHESTRATOR_PROMPT},
        {"role": "user", "content": user_message},
    ]
    steps = []

    for round_num in range(5):
        response = client.chat.completions.create(
            model=settings.QWEN_MODEL,
            messages=messages,
            tools=ORCHESTRATOR_TOOLS,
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

                steps.append({"type": "delegate", "agent": tool_args.get("agent", ""),
                            "task": tool_args.get("task", "")})

                # 委派给子 Agent 执行
                if tool_name == "delegate_task":
                    result_data = _run_sub_agent(
                        tool_args.get("agent", ""),
                        tool_args.get("task", ""),
                        steps,
                    )
                else:
                    result_data = {"error": f"未知工具: {tool_name}"}

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result_data, ensure_ascii=False),
                })

        else:
            log.answer(round=round_num + 1, usage=response.usage, preview=message.content)
            steps.append({"type": "answer", "content": message.content})
            log.complete(rounds=round_num + 1, time_s=time.time() - t0)

            return {
                "answer": message.content,
                "steps": steps,
                "session_id": session_id,
                "rounds": round_num + 1,
            }

    log.complete(rounds=5, time_s=time.time() - t0)
    return {
        "answer": "处理步骤过多，请简化问题。",
        "steps": steps,
        "session_id": session_id,
        "rounds": 5,
    }


def _run_sub_agent(agent_name: str, task: str, steps: list) -> dict:
    """
    运行子 Agent — Multi-Agent 的核心

    每个子 Agent 有独立的 Agent Loop：
    1. 用自己的 System Prompt
    2. 用自己的工具集
    3. 独立执行，最多 3 轮工具调用
    4. 返回结果给 Orchestrator

    【AI 知识点: 上下文隔离（Context Isolation）】

    注意 sub_messages 是全新创建的，不包含 Orchestrator 的消息历史：
      sub_messages = [
          {"role": "system", "content": agent_config["prompt"]},  ← 子 Agent 专属 Prompt
          {"role": "user", "content": task},                       ← Orchestrator 给的任务描述
      ]

    为什么不让子 Agent 看到 Orchestrator 的完整对话历史？
    1. 子 Agent 只需要知道自己要做什么（task），不需要知道用户原始问题
    2. 减少 token 消耗（Orchestrator 历史可能很长）
    3. 避免子 Agent 被其他领域的信息干扰

    对比 P02 单 Agent：
    - P02: 一个 messages 数组贯穿始终，所有工具共用同一上下文
    - P09: Orchestrator 和每个子 Agent 各自有独立的 messages 数组
    """
    agent_config = AGENT_REGISTRY.get(agent_name)
    if not agent_config:
        return {"error": f"Agent '{agent_name}' 不存在"}

    sub_messages = [
        {"role": "system", "content": agent_config["prompt"]},
        {"role": "user", "content": task},
    ]

    steps.append({"type": "sub_agent_start", "agent": agent_name, "task": task})

    for sub_round in range(3):
        try:
            response = client.chat.completions.create(
                model=settings.QWEN_MODEL,
                messages=sub_messages,
                tools=agent_config["tools"],
                tool_choice="auto",
                temperature=0.3,
            )
        except Exception as e:
            return {"error": f"子 Agent 调用失败: {str(e)}"}

        sub_message = response.choices[0].message

        if sub_message.tool_calls:
            msg_dict = {
                "role": "assistant", "content": sub_message.content,
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in sub_message.tool_calls
                ],
            }
            sub_messages.append(msg_dict)

            for tc in sub_message.tool_calls:
                tn = tc.function.name
                ta = json.loads(tc.function.arguments)
                steps.append({"type": "sub_tool", "agent": agent_name, "tool": tn, "args": ta})

                try:
                    result_json = agent_config["execute"](tn, ta)
                    result_data = json.loads(result_json) if isinstance(result_json, str) else result_json
                except Exception as e:
                    result_data = {"error": str(e)}

                steps.append({"type": "sub_result", "agent": agent_name, "tool": tn,
                            "summary": str(result_data)[:100]})

                sub_messages.append({
                    "role": "tool", "tool_call_id": tc.id,
                    "content": json.dumps(result_data, ensure_ascii=False),
                })
        else:
            # 子 Agent 给出最终回答
            answer = sub_message.content
            steps.append({"type": "sub_agent_done", "agent": agent_name,
                        "preview": answer[:100]})
            return {"agent": agent_name, "result": answer}

    return {"agent": agent_name, "result": "子 Agent 处理步骤过多", "warning": True}

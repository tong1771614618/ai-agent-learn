"""
==========================================================================
  AI 知识点: Multi-Agent 请求模型
==========================================================================

  【概念: 为什么所有项目都用类似的请求模型？】

  你可能会注意到 P02/P04/P05/P08/P09 的请求模型都很像：
  - message: str（用户消息）
  - session_id: Optional[str]（会话 ID）

  这不是偷懒，而是一个通用模式：
  ┌───────────────────┬──────────────────────────────────────────┐
  │ 字段              │ 作用                                     │
  ├───────────────────┼──────────────────────────────────────────┤
  │ message           │ 用户的自然语言输入（所有 AI 应用都需要）  │
  │ session_id        │ 多轮对话的标识（需要状态管理时需要）      │
  └───────────────────┴──────────────────────────────────────────┘

  什么时候需要 session_id？
  - P04 HITL: 审批暂停 → 需要恢复 → 必须有 session_id
  - P08 Guardrails: 危险操作暂停 → 需要恢复 → 必须有 session_id
  - P09 Multi-Agent: 本项目简化版，暂未用 session 持久化

  什么时候不需要？
  - P01: 单次 LLM 调用，无状态
  - P07: 单次代码审查，无状态

  【工程提示: DRY vs 过度抽象】

  虽然所有项目都有 message + session_id，但故意不抽"基类"，
  因为每个项目的请求可能独立演化（如 P07 加了 code/language/focus）。
  保持简单 > 过早抽象。

  上游：routes.py 把 HTTP 请求体自动解析为此模型
  下游：ai_service.py 的 chat() 使用 message 和 session_id
==========================================================================
"""

from typing import Optional
from pydantic import BaseModel


class ChatRequest(BaseModel):
    """
    Multi-Agent 聊天请求

    与其他项目的请求模型保持一致：message + session_id。
    Multi-Agent 的特殊性不在请求层，而在 ai_service.py 的内部编排逻辑。
    """
    message: str                        # 用户消息
    session_id: Optional[str] = None    # 会话 ID（可选）

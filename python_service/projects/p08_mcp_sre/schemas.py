"""
==========================================================================
  AI 知识点: HITL（Human-in-the-Loop）请求模型设计
==========================================================================

  【概念: 为什么需要两个不同的请求模型？】

  P08 的 SRE Agent 有两种交互：
  1. 发起诊断（DiagnoseRequest）— 用户只需要描述问题
  2. 确认危险操作（ConfirmAction）— 必须带上 session_id

  为什么要分开？
  - 诊断请求是"无状态"的：用户描述问题 → Agent 开始工作
  - 确认请求是"有状态"的：必须知道是哪个会话的确认

  这与 P04 的设计对比：
  ┌──────────┬──────────────────────────┬──────────────────────────┐
  │          │ P04 HITL                 │ P08 Guardrails           │
  ├──────────┼──────────────────────────┼──────────────────────────┤
  │ 状态存储 │ MySQL 数据库             │ 内存 _sessions dict      │
  │ 恢复方式 │ 从 DB 查 approval_request│ 从内存取 session         │
  │ 适用场景 │ 生产环境（持久化）       │ 学习/演示（简化版）      │
  └──────────┴──────────────────────────┴──────────────────────────┘

  【概念: Optional[str] = None 的妙用】

  session_id: Optional[str] = None
  意思是：用户可以不传 session_id，系统会自动生成一个。
  但如果用户传了（比如继续之前的对话），就用用户传的。

  这种"有就用，没有就自动"的模式在 API 设计中非常常见。

  上游：routes.py 把请求体解析为这些模型
  下游：ai_service.py 的 diagnose() 和 confirm_action() 使用这些字段
==========================================================================
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class DiagnoseRequest(BaseModel):
    """
    运维诊断请求

    message: 用户描述的问题（如 "服务器好像变慢了"）
    session_id: 会话 ID（可选，不传则自动生成）
    """
    message: str
    session_id: Optional[str] = None


class ConfirmAction(BaseModel):
    """
    确认危险操作

    session_id: 必填！必须知道是哪个会话的确认（Agent 暂停时返回的）
    confirmed: True=用户同意执行，False=用户取消
    """
    session_id: str          # ← 注意这里不是 Optional，必须传
    confirmed: bool          # ← True 确认执行 / False 取消操作

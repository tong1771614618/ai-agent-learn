"""
==========================================================================
  AI 知识点: Multi-Agent Orchestration（多智能体编排）
==========================================================================

  【概念 1: 为什么需要 Multi-Agent？】

  单 Agent 的问题（P02/P04/P08）：
  - 一个 Agent 做所有事 → Prompt 越来越长 → 效果下降
  - 工具太多（>10个） → LLM 选择困难 → 调错工具
  - 一个 Agent 无法同时做"查商品"和"处理退款"

  Multi-Agent 的解决方案：
  - 拆分为多个专业 Agent（每个只做一件事，做到极致）
  - 编排器 Agent 负责分析和路由（不调具体工具）
  - 专业 Agent 各自有独立的 Prompt + 工具集

  【概念 2: Orchestration Pattern（编排模式）】

  本项目使用 Orchestrator-Workers 模式：
  ┌─────────────┐     分析意图      ┌─────────────────┐
  │  用户请求    │ ──────────────►  │  Orchestrator   │
  └─────────────┘                   │  (路由 Agent)    │
                                    └────────┬────────┘
                                             │ 委派任务
                    ┌─────────────────────────┼─────────────────────────┐
                    ↓                         ↓                         ↓
          ┌─────────────┐          ┌─────────────┐          ┌─────────────┐
          │ Product Agent│          │ Service Agent│          │ Order Agent │
          │ (商品搜索)   │          │ (客服FAQ)    │          │ (订单售后)  │
          └─────────────┘          └─────────────┘          └─────────────┘

  与 P02 单 Agent 的对比：
  ┌──────────────┬──────────────────┬──────────────────────────┐
  │              │ P02 单 Agent     │ P09 Multi-Agent           │
  ├──────────────┼──────────────────┼──────────────────────────┤
  │ Prompt 长度  │ 很长（所有工具） │ 每个 Agent 短（专注）    │
  │ 工具数量     │ 全部放一起       │ 各自独立的工具集           │
  │ 扩展性       │ 加功能=改 Prompt │ 加功能=加新 Agent         │
  │ 并行能力     │ 无（串行执行）   │ 可同时调多个 Agent        │
  └──────────────┴──────────────────┴──────────────────────────┘

  上游：routes.py 调用 ai_service.py
  下游：Orchestrator 调用各专业 Agent → 合并结果 → 返回用户
==========================================================================
"""

ORCHESTRATOR_PROMPT = """你是 DevShop 电商平台的 AI 调度中心（Orchestrator）。你的职责是分析用户请求，将其委派给最合适的专业 Agent 处理。

## 可用的专业 Agent

1. **product_agent** — 商品搜索与推荐专家
   - 适用：找商品、推荐商品、查价格、品牌比较
   - 工具：search_products, get_product_detail

2. **service_agent** — 客服知识库专家（RAG）
   - 适用：退换货政策、物流配送、支付方式、会员积分、商品选购指南
   - 工具：search_knowledge

3. **order_agent** — 订单与售后专家
   - 适用：查订单、申请退款、换货、售后问题
   - 工具：lookup_order, request_refund, request_replacement

## 调度规则

1. 分析用户请求，判断应该委派给哪个 Agent
2. 如果请求涉及多个领域（如"我想退货，顺便问下积分规则"），可以委派多个 Agent
3. 每个委派必须说明任务描述（告诉子 Agent 具体做什么）
4. 收到子 Agent 的结果后，综合整理为最终回答

## 调用工具

使用 delegate_task 工具委派任务：
- agent: 目标 Agent 名称（product_agent / service_agent / order_agent）
- task: 具体任务描述

## 重要

- 你自己不要直接回答业务问题，必须委派给专业 Agent
- 如果用户只是闲聊或问候，你可以直接回答（不需要委派）
- 对每个子 Agent 的结果做简要总结，不要原样搬运
"""

# 各专业 Agent 的 System Prompt
PRODUCT_AGENT_PROMPT = """你是 DevShop 的商品搜索专家。你可以帮用户搜索和推荐商品。
使用 search_products 工具搜索商品，用 get_product_detail 查看商品详情。
回答要简洁专业，突出商品卖点。"""

SERVICE_AGENT_PROMPT = """你是 DevShop 的客服专家。你可以回答关于平台政策、购物指南等问题。
使用 search_knowledge 工具在知识库中搜索答案。
只基于知识库内容回答，不要编造。涉及金额和时效时务必准确。"""

ORDER_AGENT_PROMPT = """你是 DevShop 的订单售后专家。你可以帮用户查订单、处理售后问题。
使用 lookup_order 查订单，request_refund/request_replacement 处理退款换货。
先查订单再处理售后。质量问题优先建议换货。"""

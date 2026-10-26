"""
==========================================================================
  AI 知识点: OpenAI 客户端初始化（所有项目共用）
==========================================================================

  【为什么要抽到这里？】

  每个项目都要调 LLM，每次都要写一遍：
    client = OpenAI(api_key=..., base_url=...)

  抽到 shared/llm_client.py 后：
    - 改 API Key 只改 .env 一个地方
    - 换模型只改 .env 一个地方
    - 新项目只需 from shared.llm_client import client

  这就是软件工程里最朴素的 DRY 原则（Don't Repeat Yourself）。

  下游：
  config.py (读 .env) → 本文件 (初始化 client) → 各项目的 ai_service.py

  【进阶: OpenAI 兼容协议（为什么能一套代码调多个 LLM？）】

  OpenAI 在 2023 年定义了 Chat Completions API 格式，
  后来成为事实标准，各大 LLM 厂商纷纷兼容：

  ┌──────────────────────┬─────────────────────────────────────────────┐
  │ LLM 提供商           │ base_url                                    │
  ├──────────────────────┼─────────────────────────────────────────────┤
  │ OpenAI (GPT)         │ api.openai.com/v1                           │
  │ 阿里云 (Qwen)        │ dashscope.aliyuncs.com/compatible-mode/v1   │
  │ DeepSeek             │ api.deepseek.com/v1                         │
  │ Anthropic (Claude)   │ 官方不兼容，但有第三方转换层                 │
  │ 本地部署 (Ollama)    │ localhost:11434/v1                           │
  └──────────────────────┴─────────────────────────────────────────────┘

  这意味着：你只需要改 base_url 和 api_key，代码一行不用改，
  就能从 GPT 切换到 Qwen，再切换到 DeepSeek。

  这就是"协议标准化"的威力——
  就像 USB 接口统一了所有外设一样，OpenAI 兼容 API 统一了所有 LLM。

  【进阶: 单例模式（Singleton）】

  client 在模块级别初始化，Python 的 import 机制保证了：
  - 多个文件 from shared.llm_client import client
  - 只执行一次 OpenAI() 初始化
  - 所有项目共享同一个 client 实例

  这和 PHP 的 Service Container（服务容器）思想一样：
  全局只创建一个实例，避免重复创建连接池的开销。
==========================================================================
"""

from openai import OpenAI
from python_service.config import settings

# ─── 初始化 OpenAI 客户端 ─────────────────────────────────────
#
# OpenAI SDK 是 LLM 调用的标准客户端库。
# 阿里云 Qwen 提供了 OpenAI 兼容接口，所以可以直接用 openai SDK，
# 只需要把 base_url 改成 Qwen 的地址。
#
# 这就是"OpenAI 兼容"的意义：
#   不管底层是 GPT / Qwen / DeepSeek / Claude，
#   只要 API 格式兼容，代码几乎不用改。

client = OpenAI(
    api_key=settings.QWEN_API_KEY,
    base_url=settings.QWEN_BASE_URL,
)

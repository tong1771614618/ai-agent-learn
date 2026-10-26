"""
==========================================================================
  AI 知识点: 配置管理（Python vs Laravel 对比）
==========================================================================

  【概念: 为什么用 .env 文件？】

  敏感信息（API Key、数据库密码）不应该写死在代码里：
  1. 代码会上传 GitHub，密钥会泄漏
  2. 开发/测试/生产环境用不同的配置，改代码不现实
  3. .env 文件在 .gitignore 中，不会上传

  这与 Laravel 的做法完全一致：
    // Laravel: config/database.php
    'mysql' => [
        'host' => env('DB_HOST', '127.0.0.1'),
        'password' => env('DB_PASSWORD', ''),
    ]

    # Python: config.py（本文件）
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")

  本质是同一个模式：环境变量 + 默认值。

  【概念: python-dotenv 的作用】

  PHP/Laravel 内置了 env() 函数读取 .env 文件。
  Python 没有内置的，所以需要安装 python-dotenv 包：
    load_dotenv()  # 把 .env 文件的内容加载到 os.environ

  之后就可以用 os.getenv("KEY") 读取了。

  【工程提示: 为什么 Python 和 Laravel 共用同一个 .env？】

  因为两个服务跑在同一台机器上，连同一个数据库：
  - Laravel（PHP）处理前端请求
  - FastAPI（Python）处理 AI 逻辑
  - 两者都读 .env 里的 DB_* 配置 → 连同一个 MySQL

  这就是微服务架构中"共享配置"的常见做法。
  生产环境中通常用环境变量或配置中心（如 Consul）统一管理。

  上游：.env 文件（项目根目录）
  下游：所有 Python 模块通过 settings 对象访问配置
==========================================================================
"""

import os
from dotenv import load_dotenv

# 加载项目根目录的 .env（和 Laravel 共用）
#
# 路径解析：__file__ 是本文件（config.py），
# os.path.dirname 取目录 → 再上一级到项目根 → 找到 .env
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))


class Settings:
    QWEN_API_KEY: str = os.getenv("QWEN_API_KEY", "")
    QWEN_MODEL: str = os.getenv("QWEN_MODEL", "qwen3.7-plus")
    QWEN_BASE_URL: str = os.getenv(
        "QWEN_BASE_URL",
        "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
    )

    # ─── 数据库配置（复用 Laravel .env 的 DB_* 变量）──────────
    DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
    DB_DATABASE: str = os.getenv("DB_DATABASE", "ai_agent_learn")
    DB_USERNAME: str = os.getenv("DB_USERNAME", "root")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")

    # ─── Embedding 配置（P03 RAG 项目使用）────────────────────
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")
    EMBEDDING_DIMENSIONS: int = int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))


settings = Settings()

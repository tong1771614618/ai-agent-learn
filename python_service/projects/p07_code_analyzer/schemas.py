"""
==========================================================================
  AI 知识点: Pydantic BaseModel（请求数据校验）
==========================================================================

  【概念: 为什么用 Pydantic？】

  FastAPI 的核心特性之一是"自动请求校验"。
  你只需要定义一个 Python 类，FastAPI 就能：
  1. 自动解析 JSON 请求体
  2. 自动校验字段类型（code 必须是 str，不能是 int）
  3. 自动处理可选字段（language 不传就是 None）
  4. 自动生成 API 文档（/docs 页面）

  对比手写校验（PHP 风格）：
    # PHP: 手动校验每个字段
    if (!isset($request['code']) || !is_string($request['code'])) {
        return response()->json(['error' => 'code is required'], 422);
    }

  Pydantic 风格：
    class CodeReviewRequest(BaseModel):
        code: str  # FastAPI 自动校验：必须存在、必须是字符串

  【概念: Optional[str] 是什么意思？】

  Python 3.9 的类型标注：
  - str           = 必填，必须是字符串
  - Optional[str] = 可选，可以是字符串或 None
  - str = None    = 可选，默认值是 None（简写形式）

  在 Python 3.10+ 中可以写成 str | None，
  但本项目使用 3.9，所以用 typing.Optional。

  上游：routes.py 的 @router.post("/review") 把请求体自动解析为这个类
  下游：ai_service.py 的 review() 函数接收这些字段
==========================================================================
"""

from typing import Optional
from pydantic import BaseModel


class CodeReviewRequest(BaseModel):
    """
    代码审查请求的数据模型

    字段设计思路：
    - code: 必填，用户必须传代码才能审查
    - language: 可选，不传则让 LLM 自动识别语言（Prompt 里要求了）
    - focus: 可选，让用户可以指定重点方向（安全/性能/规范）
    """
    code: str                              # 待审查的代码（必填）
    language: Optional[str] = None         # 编程语言（可选，LLM 自动检测）
    focus: Optional[str] = None            # 重点方向: security / performance / style

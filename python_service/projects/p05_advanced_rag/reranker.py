"""
==========================================================================
  AI 知识点: Re-ranking（重排序）
==========================================================================

  【概念: 为什么需要 Re-ranking？】

  向量检索的排序不完美：
  - 向量相似度 ≠ 语义相关性
  - 粗检索 Top-10 里可能有噪音（不太相关的结果混进来）
  - Re-ranking 用更精细的方式重新评估每个结果的真实相关性

  Re-ranking 的三种方式：
  ┌───────────────────────┬──────────────────────────────────────────┐
  │ 方式                  │ 本项目                                   │
  ├───────────────────────┼──────────────────────────────────────────┤
  │ Cross-Encoder 模型    │ 精度高但需要额外部署模型                  │
  │ LLM Re-ranking ←     │ 用 LLM 评估相关性，最灵活 ← 本项目使用   │
  │ 规则加权              │ 简单但效果有限                            │
  └───────────────────────┴──────────────────────────────────────────┘

  本项目用 LLM 做 Re-ranking：
  1. 把粗检索的 Top-K 结果 + 用户问题 一起发给 LLM
  2. LLM 给每个结果打分（0-10）并排序
  3. 按 LLM 的排序重新排列结果

  代价是多一次 LLM 调用，但精度显著提升。

  上游：ai_service.py 在混合检索后调用 rerank()
  下游：返回按 LLM 评估重新排序的结果列表
==========================================================================
"""

import re
from typing import List, Dict
from python_service.shared.llm_client import client
from python_service.config import settings
from .prompts import RERANK_PROMPT


def rerank(query: str, results: List[Dict], top_k: int = 3) -> List[Dict]:
    """
    用 LLM 重新排序检索结果

    Args:
        query: 用户原始查询
        results: 混合检索返回的结果列表
        top_k: 重排后保留的结果数

    Returns:
        按 LLM 评估重新排序的结果
    """
    if len(results) <= 1:
        return results[:top_k]

    # 构建待评估的结果文本
    results_text = ""
    for i, r in enumerate(results, 1):
        results_text += f"结果{i}: [{r['source']}] {r['text'][:200]}\n\n"

    prompt = RERANK_PROMPT.format(query=query, results=results_text)

    try:
        response = client.chat.completions.create(
            model=settings.QWEN_MODEL,
            messages=[
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,  # 低温度保证评估稳定性
            max_tokens=500,
        )

        llm_output = response.choices[0].message.content

        # 解析 LLM 输出的排序结果
        order = _parse_ranking(llm_output, len(results))

        # 按 LLM 的排序重排
        reranked = []
        for idx in order[:top_k]:
            if 0 <= idx < len(results):
                r = results[idx].copy()
                r["rerank_score"] = True  # 标记已经过重排
                reranked.append(r)

        return reranked

    except Exception:
        # LLM 调用失败时降级：返回原始排序
        return results[:top_k]


def _parse_ranking(llm_output: str, total: int) -> List[int]:
    """
    解析 LLM 输出的排序结果

    期望格式: "排序: 3,1,2" 或 "排序: 3, 1, 2"
    返回 0-indexed 的索引列表
    """
    # 找 "排序:" 后面的数字
    match = re.search(r'排序[:：]\s*([\d,\s]+)', llm_output)
    if match:
        nums_str = match.group(1)
        nums = [int(n.strip()) - 1 for n in re.findall(r'\d+', nums_str)]
        # 验证所有数字都在有效范围内
        valid = [n for n in nums if 0 <= n < total]
        if valid:
            return valid

    # 解析失败，返回原始顺序
    return list(range(total))

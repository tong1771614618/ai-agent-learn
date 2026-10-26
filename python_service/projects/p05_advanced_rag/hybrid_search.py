"""
==========================================================================
  AI 知识点: Hybrid Search（混合检索）
==========================================================================

  【概念: 为什么需要混合检索？】

  单一检索方式各有短板：
  ┌──────────────┬───────────────────────────┬──────────────────────┐
  │ 检索方式      │ 优点                      │ 缺点                 │
  ├──────────────┼───────────────────────────┼──────────────────────┤
  │ 向量检索      │ 语义理解（"退货"≈"退换"）  │ 精确匹配差（型号/品牌）│
  │ 关键词检索    │ 精确匹配（"GEL-KAYANO 30"）│ 不理解语义          │
  │ 混合检索 ←    │ 两者互补，召回率更高       │ 需要融合两路分数      │
  └──────────────┴───────────────────────────┴──────────────────────┘

  本项目实现：
  1. 向量检索：ChromaDB（复用 P03 的 vector_store）
  2. 关键词检索：简单的 token 重叠度打分
  3. 分数融合：Reciprocal Rank Fusion (RRF) 算法

  【概念: Reciprocal Rank Fusion (RRF)】

  两路检索返回的排序可能不同（向量排第1的，关键词可能排第3）。
  RRF 是一种简单有效的融合算法：

    score(d) = Σ 1/(k + rank_i(d))

  其中 k 是常数（通常取 60），rank_i(d) 是文档 d 在第 i 路检索中的排名。
  排名越靠前，分数越高。两路都排名靠前的文档获得最高融合分数。

  上游：ai_service.py 调用 hybrid_search()
  下游：返回融合排序后的结果，可选进入 Re-ranking 阶段
==========================================================================
"""

import re
from typing import List, Dict
from python_service.projects.p03_rag_search import vector_store as vs


def hybrid_search(query: str, top_k: int = 5, keyword_weight: float = 0.3) -> List[Dict]:
    """
    混合检索 = 向量检索 + 关键词检索 + RRF 融合

    Args:
        query: 用户查询
        top_k: 最终返回的结果数
        keyword_weight: 关键词检索的权重（0-1）

    Returns:
        融合排序后的结果列表
    """
    # ─── 第 1 路：向量检索 ──────────────────────────────────
    vector_results = vs.search_similar(query, top_k=top_k * 2)  # 多取一些用于融合

    # ─── 第 2 路：关键词检索 ──────────────────────────────────
    keyword_results = _keyword_search(query, top_k=top_k * 2)

    # ─── 融合：RRF ──────────────────────────────────────────
    if not keyword_results:
        return vector_results[:top_k]
    if not vector_results:
        return keyword_results[:top_k]

    return _rrf_fusion(vector_results, keyword_results, top_k, keyword_weight)


def _keyword_search(query: str, top_k: int = 10) -> List[Dict]:
    """
    简单关键词检索 — Token 重叠度

    不是完整的 BM25（太复杂），而是一个简化版：
    1. 把查询拆成 token（按空格和标点）
    2. 对每个知识库文档，计算 token 匹配率
    3. 按匹配率排序

    虽然简单，但对精确匹配（品牌名、型号、专有名词）很有效。
    """
    col = vs.init_collection()
    if col.count() == 0:
        return []

    # 获取所有文档
    all_docs = col.get(include=["documents", "metadatas"])
    if not all_docs["documents"]:
        return []

    # 提取查询的关键词
    query_tokens = set(_tokenize(query))
    if not query_tokens:
        return []

    scored = []
    for i, doc_text in enumerate(all_docs["documents"]):
        doc_tokens = set(_tokenize(doc_text.lower()))
        if not doc_tokens:
            continue

        # 计算 token 重叠率
        overlap = len(query_tokens & doc_tokens)
        score = overlap / max(len(query_tokens), 1)

        if score > 0:
            scored.append({
                "text": doc_text,
                "source": all_docs["metadatas"][i].get("source", ""),
                "category": all_docs["metadatas"][i].get("category", ""),
                "score": round(score, 4),
            })

    # 按关键词匹配度排序
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


def _tokenize(text: str) -> List[str]:
    """简单的中英文分词"""
    # 英文按空格和标点拆分
    tokens = re.findall(r'[a-zA-Z0-9]+', text.lower())
    # 中文按 2-gram（简单但有效）
    cn_chars = re.findall(r'[\u4e00-\u9fff]+', text)
    for cn in cn_chars:
        for j in range(len(cn) - 1):
            tokens.append(cn[j:j+2])
    return tokens


def _rrf_fusion(
    vector_results: List[Dict],
    keyword_results: List[Dict],
    top_k: int,
    keyword_weight: float = 0.3,
) -> List[Dict]:
    """
    Reciprocal Rank Fusion (RRF) 分数融合

    RRF 公式: score(d) = Σ 1/(k + rank(d))
    k=60 是论文推荐值，对排名靠前的结果差异影响大
    """
    K = 60
    doc_scores = {}  # text → {score, text, source, category, vector_rank, keyword_rank}

    # 向量检索排名
    for rank, r in enumerate(vector_results):
        key = r["text"][:100]  # 用前100字符做去重 key
        if key not in doc_scores:
            doc_scores[key] = {"text": r["text"], "source": r["source"],
                             "category": r["category"], "rrf_score": 0,
                             "vector_rank": rank+1, "keyword_rank": None}
        doc_scores[key]["rrf_score"] += (1 - keyword_weight) / (K + rank + 1)

    # 关键词检索排名
    for rank, r in enumerate(keyword_results):
        key = r["text"][:100]
        if key not in doc_scores:
            doc_scores[key] = {"text": r["text"], "source": r["source"],
                             "category": r["category"], "rrf_score": 0,
                             "vector_rank": None, "keyword_rank": rank+1}
        doc_scores[key]["rrf_score"] += keyword_weight / (K + rank + 1)
        doc_scores[key]["keyword_rank"] = rank + 1

    # 按 RRF 融合分数排序
    sorted_docs = sorted(doc_scores.values(), key=lambda x: x["rrf_score"], reverse=True)

    # 输出结果（rrf_score 归一化到 0-1 区间方便展示）
    max_score = sorted_docs[0]["rrf_score"] if sorted_docs else 1
    results = []
    for d in sorted_docs[:top_k]:
        results.append({
            "text": d["text"],
            "source": d["source"],
            "category": d["category"],
            "score": round(d["rrf_score"] / max_score, 4) if max_score > 0 else 0,
            "vector_rank": d.get("vector_rank"),
            "keyword_rank": d.get("keyword_rank"),
        })

    return results

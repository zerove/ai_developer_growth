"""TF-IDF 搜索片段生成。"""

from __future__ import annotations

from ._tfidf_models import Document


def _generate_snippet(doc: Document, query_terms: list[str], max_length: int = 200) -> str:
    """Generate a relevant snippet from the document."""
    content = doc.content

    # Find the best matching paragraph
    paragraphs = content.split("\n")
    best_paragraph = paragraphs[0] if paragraphs else ""
    best_score = 0

    for para in paragraphs:
        para_lower = para.lower()
        score = sum(1 for term in query_terms if term in para_lower)
        if score > best_score:
            best_score = score
            best_paragraph = para

    # Truncate to max_length
    if len(best_paragraph) > max_length:
        best_paragraph = best_paragraph[:max_length] + "..."

    return best_paragraph

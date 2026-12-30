"""
Bằng chứng của từng ô bệnh án: ô được điền dựa vào câu thoại nào.

Nguồn chính là mã câu do LLM trả về (`source_turns`), chỉ nhận mã có thật trong hội thoại.
Khi LLM không trả về (hoặc đang chạy bộ quy tắc offline), so khớp chữ một cách thận trọng.
Không xác định được thì để trống: thà không có bằng chứng còn hơn dẫn bác sĩ tới câu sai.
"""

import re
from typing import Any, Dict, List

MAX_SOURCES = 4
MIN_OVERLAP = 0.6
_GENERIC_VALUES = {"true", "false", "none", "không", "có", "không có", "bình thường", "đã chọn"}


def _tokens(text: Any) -> List[str]:
    return re.findall(r"\w+", str(text).lower())


def _match_by_text(value: Any, turns: List[Dict[str, Any]]) -> List[str]:
    val = str(value if value is not None else "").strip().lower()
    words = set(_tokens(val))
    if isinstance(value, bool) or not words or val in _GENERIC_VALUES:
        return []

    # Một từ hoặc một con số xuất hiện ở nhiều câu thì không đủ để kết luận
    if len(words) == 1:
        hits = [t["id"] for t in turns if words <= set(_tokens(t.get("text", "")))]
        return hits if len(hits) == 1 else []

    best_id, best_score = None, 0.0
    for t in turns:
        text = str(t.get("text", ""))
        score = len(words & set(_tokens(text))) / len(words)
        if "?" in text:
            score -= 0.01  # Ngang điểm thì ưu tiên câu trả lời hơn câu hỏi
        if score > best_score:
            best_id, best_score = t["id"], score
    return [best_id] if best_id and best_score >= MIN_OVERLAP else []


def attach_evidence(updates: List[Dict[str, Any]], turns: List[Dict[str, Any]]) -> None:
    """Gắn `source_turn_ids` (theo thứ tự hội thoại) và `source_snippet` cho từng cập nhật."""
    turns = [t for t in turns if t.get("id")]
    order = {str(t["id"]): i for i, t in enumerate(turns)}
    for up in updates:
        cited = set()
        for raw in up.pop("source_turns", None) or []:
            m = re.search(r"\d+", str(raw))
            tid = str(raw).strip(" []")
            if tid not in order and m:
                tid = f"turn_{m.group(0)}"
            if tid in order:
                cited.add(tid)
        ids = sorted(cited, key=order.get)[:MAX_SOURCES]
        if not ids and up.get("type") != "checkbox":
            ids = _match_by_text(up.get("value"), turns)
        up["source_turn_ids"] = ids
        up["source_snippet"] = " … ".join(str(turns[order[i]].get("text", "")) for i in ids)

"""Stateless, bounded pages of already authorized text. No path or file access."""
from hashlib import sha256
import json
import re


DEFAULT_LIMIT = 2100


def chunks(text, limit):
    """Prefer whole lines. Preserve all characters, including blank lines and long lines."""
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            # Keep a Markdown subsection together if it starts late in the page.
            boundary = text.rfind("\n###", start + limit // 2, end) + 1
            if not boundary:
                boundary = text.rfind("\n", start, end) + 1
            if boundary > start:
                end = boundary
        yield text[start:end]
        start = end


class Pages:
    """The receipt at each footer is also a cursor for the next page of this snapshot."""

    def __init__(self, sections, limit=DEFAULT_LIMIT):
        if not 128 <= limit <= 4000:
            raise ValueError("每页正文限制为 128 至 4000 个字符")
        if not sections or any(not title or not body.strip() for title, body in sections):
            raise ValueError("读取内容不完整")
        raw = json.dumps([limit, sections], ensure_ascii=False).encode()
        self.snapshot = sha256(raw).hexdigest()
        self.parts = [(title, part) for title, text in sections for part in chunks(text, limit)]
        self.receipts = [f"{i}-" + sha256(f"{self.snapshot}:{i}".encode()).hexdigest()[:16]
                         for i in range(1, len(self.parts) + 1)]

    def index(self, cursor):
        if cursor == "first":
            return 0
        if not re.fullmatch(r"[1-9][0-9]{0,8}-[0-9a-f]{16}", cursor):
            raise ValueError("续读标识格式无效")
        index = int(cursor.split("-")[0])
        if index > len(self.parts) or self.receipts[index - 1] != cursor:
            raise ValueError("内容、页长或续读标识已变化，请从 first 重读")
        if index == len(self.parts):
            raise ValueError("已到末页")
        return index

    def check(self, receipts):
        if receipts != self.receipts:
            raise ValueError("页尾标识缺失、重复、乱序或版本不一致，请补读或从头重读")
        return f"已核对全部 {len(self.parts)} 个页尾标识"

    def render(self, cursor, command="--page"):
        pos = self.index(cursor)
        title, body = self.parts[pos]
        label = f"{pos + 1}/{len(self.parts)}"
        receipt = self.receipts[pos]
        lines = [f"[{title} 第 {label} 页，正文 {len(body)} 字符]",
                 f"缺少页尾或输出截断时，重读本页 {command} {cursor}。", body,
                 f"[第 {label} 页结束 {receipt}]"]
        if pos + 1 < len(self.parts):
            lines.append(f"尚未读完。继续执行 {command} {receipt}")
        else:
            lines.append("已到末页。核对页码连续、每页完整，再对照原请求逐项完成。")
        return "\n".join(lines)

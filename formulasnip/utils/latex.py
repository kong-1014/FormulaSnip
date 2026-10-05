"""LaTeX 识别结果的轻量清理。"""

from __future__ import annotations

import re


_OPENING_FENCE_RE = re.compile(
    r"^\s*```(?:latex|tex|math)?[ \t]*\r?\n?", re.IGNORECASE
)
_CLOSING_FENCE_RE = re.compile(r"\r?\n?\s*```\s*$")


def clean_latex(raw_text: object) -> str:
    """去掉模型偶尔附带的 Markdown 代码块，不修改公式本身。

    Pix2Text 当前的 ``recognize_formula`` 正常返回字符串；这里仍接受任意
    对象，以便异常返回值能转换为可读文本，而不是让界面崩溃。
    """
    if raw_text is None:
        return ""

    text = str(raw_text).strip().lstrip("\ufeff")
    text = _OPENING_FENCE_RE.sub("", text)
    text = _CLOSING_FENCE_RE.sub("", text)
    return text.strip()


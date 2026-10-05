"""LaTeX 清理函数测试。"""

import pytest

from formulasnip.utils.latex import clean_latex


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("```latex\nx^2 + y^2 = z^2\n```", "x^2 + y^2 = z^2"),
        ("```tex\r\n\\frac{a}{b}\r\n```", "\\frac{a}{b}"),
        ("```\nE = mc^2\n```", "E = mc^2"),
        ("  \\int_0^1 x\\,dx  ", "\\int_0^1 x\\,dx"),
        (None, ""),
    ],
)
def test_clean_latex(raw: object, expected: str) -> None:
    assert clean_latex(raw) == expected


def test_clean_latex_keeps_math_delimiters() -> None:
    assert clean_latex("$$x+1$$") == "$$x+1$$"


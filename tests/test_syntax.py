# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""The code must parse on the oldest Python that pyproject.toml accepts.

Python 3.12 lets an f-string reuse its own quotes inside a replacement field,
f"{", ".join(names)}", and accepts a backslash there. Older versions refuse the
whole file with a SyntaxError. A workstation on 3.12 sees nothing, and neither
does ast.parse(feature_version=...): the failure would only show on a server
with an older Python, at the start of a night run.
"""

from __future__ import annotations

import io
import tokenize

import pytest

from conftest import ROOT

# Before 3.12 the tokenizer has no f-string tokens, and the parser itself
# refuses this syntax: importing the package is the test there.
pytestmark = pytest.mark.skipif(not hasattr(tokenize, "FSTRING_START"),
                                reason="Python older than 3.12 refuses this syntax itself")

FILES = sorted([ROOT / "main.py", *(ROOT / "safran_fairy").glob("*.py"),
                *(ROOT / "tests").glob("*.py")])


def opening_quote(literal: str) -> str:
    """The quote that opens a string literal, prefix left out: ', ", ''' or \"\"\"."""
    body = literal.lstrip("rRfFbBuU")
    return body[:3] if body[:3] in ("'''", '"""') else body[:1]


def clashes(inner: str, outer: str) -> bool:
    """Whether a literal opened by inner would have closed an f-string opened by outer."""
    return inner.startswith(outer) if len(outer) == 3 else inner[0] == outer


def newer_fstrings(source: str) -> list[str]:
    """Replacement fields that only Python 3.12 and later can read."""
    found, enclosing = [], []          # opening quotes of the f-strings we are in
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.FSTRING_START:
            quote = opening_quote(tok.string)
            if any(clashes(quote, outer) for outer in enclosing):
                found.append(f"line {tok.start[0]}: nested f-string reuses the quotes")
            enclosing.append(quote)
        elif tok.type == tokenize.FSTRING_END:
            enclosing.pop()
        elif enclosing and tok.type == tokenize.STRING:
            if any(clashes(opening_quote(tok.string), outer) for outer in enclosing):
                found.append(f"line {tok.start[0]}: string reuses the f-string quotes")
            if "\\" in tok.string:
                found.append(f"line {tok.start[0]}: backslash inside a replacement field")
    return found


def test_the_detector_sees_what_only_python_3_12_reads():
    assert newer_fstrings("""x = f"{", ".join(names)}"\n""")
    assert newer_fstrings("""x = f"{'\\n'.join(names)}"\n""")
    assert newer_fstrings("""x = f"{f"{y}"}"\n""")
    assert not newer_fstrings("""x = f"{', '.join(names)}"\n""")
    assert not newer_fstrings('''x = f"""{"a"}"""\n''')


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_no_fstring_syntax_newer_than_python_3_10(path):
    assert newer_fstrings(path.read_text()) == []

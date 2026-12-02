# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the pipeline says while it works.

The rule is that the shape of the text follows the shape of the run: a banner
for a phase that happens once, one line per unit inside a loop, and a summary
computed over a whole phase rather than over a single file. Before that rule, a
full run wrote about ten thousand lines, thirteen percent of them banners
announcing a transition that had already happened sixty-nine times.

Every line is timestamped: a service that runs at night is read afterwards, and
without a clock nothing says which step cost the time.
"""

from __future__ import annotations

import sys
import time
from datetime import datetime

from art import tprint


def is_terminal() -> bool:
    """Animated progress only makes sense on a terminal, never in a journal."""
    return sys.stdout.isatty()


def _stamp() -> str:
    return f"{datetime.now():%H:%M:%S}"


def banner(name: str) -> None:
    """L'entête d'une phase, une seule fois par phase."""
    print()
    tprint(name, "small")


def phase(title: str, detail: str = "") -> None:
    print(f"{_stamp()}  {title}" + (f" : {detail}" if detail else ""))


def line(message: str) -> None:
    """Une ligne d'avancement, typiquement une unité traitée dans une boucle."""
    print(f"{_stamp()}  {message}")


def detail(message: str) -> None:
    """Un détail, aligné sous la ligne à laquelle il se rapporte."""
    print(f"          {message}")


def summary(outcome: dict) -> None:
    """
    The outcome of a phase, computed over the whole phase and not over one unit.

    The labels are displayed text, hence strings: as keyword names they had to
    lose their accents.
    """
    parts = [f"{label} {value}" for label, value in outcome.items()]
    print(f"{_stamp()}  → {', '.join(parts)}")


def human_size(n_bytes: float) -> str:
    for unit, threshold in (("Go", 1e9), ("Mo", 1e6), ("ko", 1e3)):
        if n_bytes >= threshold:
            return f"{n_bytes / threshold:.1f} {unit}"
    return f"{n_bytes:.0f} o"


class Timer:
    """Mesure une durée et la rend lisible, pour dire ce qui a coûté du temps."""

    def __enter__(self):
        self.start = time.monotonic()
        return self

    def __exit__(self, *_):
        self.elapsed = time.monotonic() - self.start

    def __str__(self) -> str:
        elapsed = time.monotonic() - getattr(self, "start", time.monotonic())
        elapsed = getattr(self, "elapsed", elapsed)
        if elapsed >= 3600:
            return f"{int(elapsed // 3600)} h {int(elapsed % 3600 // 60):02d}"
        if elapsed >= 60:
            return f"{int(elapsed // 60)} min {int(elapsed % 60):02d}"
        return f"{elapsed:.1f} s"

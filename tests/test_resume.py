# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""The chain catches up with an incomplete state, on three real years.

Two failures cost dearly and look alike: a pipeline that believes it is done
while pieces are missing. On 4 August 2026 a record written twice went online.
On 3 September a record with a hole was built, because processing only covered
the last downloaded batch.

What is observed comes from return values and file dates, never from what is
printed: a test that reads the output breaks at the first rewording while
nothing real has moved.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from safran_fairy import build, check, process

pytestmark = pytest.mark.integration
VARIABLE = "TINF_H"


def output_stamps(folder: Path) -> dict:
    return {f.name: f.stat().st_mtime_ns for f in folder.glob("*.nc")}


def run_once(workspace: Path, variables_file: Path, grid_file: Path) -> dict:
    """One full pass, and what it really did."""
    sources = sorted((workspace / "dl").glob("*.csv.gz"))
    before = output_stamps(workspace / "out")
    converted = process(workspace / "dl", workspace / "raw", workspace / "split",
                        workspace / "conv", sources, variables_file=variables_file,
                        grid_file=grid_file, variables=[VARIABLE])
    outputs = build(workspace / "conv", workspace / "out", variables=[VARIABLE])
    return {"converted": len(converted),
            "skipped": len(sources) - len(converted),
            "rebuilt": output_stamps(workspace / "out") != before,
            "rejected": check(outputs)}


def test_the_chain_catches_up_with_an_incomplete_state(real_workspace,
                                                       variables_file, grid_file):
    workspace = real_workspace

    def outcome(converted, skipped, rebuilt):
        return {"converted": converted, "skipped": skipped, "rebuilt": rebuilt,
                "rejected": []}

    # First pass, everything to do
    assert run_once(workspace, variables_file, grid_file) == outcome(3, 0, True)

    # A converted file disappears, as when a folder is emptied by hand
    (workspace / "conv" / f"{VARIABLE}_QUOT_SIM2_1959.nc").unlink()
    assert run_once(workspace, variables_file, grid_file) == outcome(1, 2, True)

    # Nothing moved, everything is skipped
    assert run_once(workspace, variables_file, grid_file) == outcome(0, 3, False)

    # A source is downloaded again, hence newer than what it produced
    (workspace / "dl" / "QUOT_SIM2_1960.csv.gz").touch()
    assert run_once(workspace, variables_file, grid_file) == outcome(1, 2, True)

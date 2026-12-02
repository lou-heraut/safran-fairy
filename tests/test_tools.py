# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""File names, which carry the coverage of what they hold, and the run reports."""

from __future__ import annotations

from safran_fairy.report import Timer, human_size, summary
from safran_fairy.tools import build_filename, parse_filename


def test_a_built_name_reads_back():
    name = build_filename("TINF_H", "19580801", "20261130")
    assert name == "TINF_H_QUOT_SIM2_19580801-20261130.nc"
    parsed = parse_filename(name)
    assert parsed["variable"] == "TINF_H"
    assert (parsed["first_day"], parsed["last_day"]) == ("19580801", "20261130")


def test_foreign_names_are_not_outputs():
    for name in ("T_QUOT_SIM2_1958.nc", "T_QUOT_SIM2_latest.nc",
                 "T_QUOT_SIM2_tmp.nc", "T_QUOT_SIM2_19580801-20261130.nc.part"):
        assert parse_filename(name) is None, name


def test_sizes_read_in_french_units():
    assert human_size(512) == "512 o"
    assert human_size(2_500) == "2.5 ko"
    assert human_size(8_400_000_000) == "8.4 Go"


def test_durations_read_at_the_scale_that_matters():
    timer = Timer()
    for seconds, text in ((4.3, "4.3 s"), (95, "1 min 35"), (7_920, "2 h 12")):
        timer.elapsed = seconds
        assert str(timer) == text


def test_a_summary_is_one_timestamped_line(capsys):
    summary({"sains": 26, "rejetés": 0})
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    assert out.rstrip().endswith("→ sains 26, rejetés 0")

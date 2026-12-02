# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""main.py run as the service runs it, in a subprocess.

Importing main.py is not enough: main() only runs under __main__, so a name
missing from its body stays invisible. Running it with a single option is not
enough either: it only covers that option's path. Two missing imports reached
production that way, one after the other.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from conftest import ROOT

VARIABLE = "TINF_H"
# The keys are fake: should the guard give way, the write would fail instead
# of replacing what is online.
OUTSIDE_PRODUCTION = {"MODE": "dev", "S3_ACCESS_KEY": "refused-by-the-test",
                      "S3_SECRET_KEY": "refused-by-the-test"}


def trial_config(workspace, template_config, **changes) -> str:
    """A configuration whose every folder lies in the scratch workspace."""
    config = dict(template_config)
    config.update({key: str(workspace / folder) for key, folder in (
        ("DOWNLOAD_DIR", "dl"), ("RAW_DIR", "raw"), ("SPLIT_DIR", "split"),
        ("CONVERT_DIR", "conv"), ("OUTPUT_DIR", "out"), ("CATALOG_DIR", "cat"),
        ("STATE_FILE", "state.json"))})
    config.update(changes)
    path = workspace / "config.json"
    path.write_text(json.dumps(config, indent=4))
    return str(path)


def run_main(options, config_file, timeout=120, **env):
    return subprocess.run([sys.executable, "main.py", *options], cwd=ROOT,
                          capture_output=True, text=True, timeout=timeout,
                          env={**os.environ, "CONFIG_FILE": config_file,
                               **OUTSIDE_PRODUCTION, **env})


@pytest.mark.parametrize("options", [["--help"], ["--check"]])
def test_light_invocations_run(options, tmp_path, template_config):
    result = run_main(options, trial_config(tmp_path, template_config))
    assert result.returncode == 0, result.stderr
    assert "Traceback" not in result.stdout + result.stderr


@pytest.mark.parametrize("options", [[], ["--upload"], ["--ui"], ["--setup"],
                                     ["--clean"]],
                         ids=["no option", "upload", "ui", "setup", "clean"])
def test_nothing_is_written_to_the_bucket_outside_production(options, tmp_path,
                                                             template_config):
    # With no option the whole chain runs, upload included.
    result = run_main(options, trial_config(tmp_path, template_config), timeout=60)
    assert result.returncode != 0
    assert "seul MODE=prod" in result.stderr


def test_a_configuration_behind_the_template_is_refused(tmp_path, template_config):
    config_file = trial_config(tmp_path, template_config)
    config = json.loads(open(config_file).read())
    del config["S3_REGION"]
    open(config_file, "w").write(json.dumps(config))

    result = run_main(["--check"], config_file)
    assert result.returncode != 0
    assert "S3_REGION" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.integration
def test_the_whole_local_chain_runs(real_workspace, template_config):
    config_file = trial_config(real_workspace, template_config)
    result = run_main(["--decompress", "--split", "--convert", "--build",
                       "--check", "--variables", VARIABLE], config_file, timeout=1800)
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]
    assert "Traceback" not in result.stdout + result.stderr
    assert len(list((real_workspace / "out").glob(f"{VARIABLE}_QUOT_SIM2_*.nc"))) == 1

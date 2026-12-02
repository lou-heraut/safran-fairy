# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the pipeline knows of the upstream dataset, and how it notices a change."""

from __future__ import annotations

from safran_fairy.sources import (FIRST_YEAR, Resource, check_inventory,
                                  data_resources, is_data_filename, to_resource)


def resource(filename: str, kind: str, year: int | None = None) -> Resource:
    return Resource(id=filename, filename=filename, url=f"https://x/{filename}",
                    last_modified="2026-12-01T00:00:00", size=10,
                    kind=kind, year=year)


def full_inventory(last_year: int = 2025) -> list[Resource]:
    years = [resource(f"QUOT_SIM2_{y}.csv.gz", "year", y)
             for y in range(FIRST_YEAR, last_year + 1)]
    return years + [resource("QUOT_SIM2_latest.csv.gz", "rolling"),
                    resource("notice.pdf", "other")]


def test_current_names_are_data_and_the_rest_is_not():
    assert is_data_filename("QUOT_SIM2_1958.csv.gz")
    assert is_data_filename("QUOT_SIM2_latest.csv.gz")
    # The decade split that Météo-France abandoned in July 2026
    assert not is_data_filename("QUOT_SIM2_1950-1959.csv.gz")
    assert not is_data_filename("QUOT_SIM2_previous-2020-202607.csv.gz")
    assert not is_data_filename("coordonnees_grille_safran_lambert-2-etendu.csv")


def test_resource_takes_its_name_from_the_url_and_its_size_from_the_check():
    raw = {"id": "abc", "url": "https://object.files.data.gouv.fr/x/QUOT_SIM2_2001.csv.gz?v=2",
           "last_modified": "2026-11-30", "filesize": None,
           "extras": {"check:headers:content-length": "1234"}}
    r = to_resource(raw)
    assert (r.filename, r.kind, r.year, r.size) == ("QUOT_SIM2_2001.csv.gz", "year", 2001, 1234)


def test_data_resources_are_years_in_order_then_the_rolling_window():
    inventory = full_inventory()[::-1]
    names = [r.filename for r in data_resources(inventory)]
    assert names[0] == f"QUOT_SIM2_{FIRST_YEAR}.csv.gz"
    assert names[-1] == "QUOT_SIM2_latest.csv.gz"
    assert "notice.pdf" not in names


def test_a_complete_inventory_passes():
    assert check_inventory(full_inventory()) == []


def test_inventory_problems_are_each_reported():
    inventory = [r for r in full_inventory() if r.year != 1990]
    assert any("manquante" in p for p in check_inventory(inventory))

    inventory = full_inventory() + [resource("QUOT_SIM2_2000.csv.gz", "year", 2000)]
    assert any("double" in p for p in check_inventory(inventory))

    inventory = [r for r in full_inventory() if r.year != FIRST_YEAR]
    assert any("première année" in p for p in check_inventory(inventory))

    inventory = full_inventory() + [resource("QUOT_SIM2_latest2.csv.gz", "rolling")]
    assert any("glissant" in p for p in check_inventory(inventory))

    assert check_inventory([resource("notice.pdf", "other")]) == [
        "aucun fichier annuel reconnu, le format amont a changé"]

"""Regression coverage through the data-curation calculator CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CALCULATOR = (
    Path(__file__).resolve().parents[1]
    / "skills/benchmark-data-curation/scripts/cost_calculator.py"
)


def run_calculator(tmp_path: Path, input_text: str) -> subprocess.CompletedProcess[str]:
    source = tmp_path / "calculation.json"
    source.write_text(input_text, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-B", str(CALCULATOR), str(source)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert source.read_text(encoding="utf-8") == input_text
    return result


@pytest.mark.parametrize(
    "input_text",
    [
        '{"tokens":{"output":1000000},"prices":{"output":"NaN"}}',
        '{"energy":{"wh":1000,"price_per_kwh":"Infinity"}}',
        '{"depreciation":{"device_price":"-Infinity","years":5,"annual_ai_hours":1000}}',
        '{"actual_bill":"NaN"}',
        '{"tokens":{"output":NaN}}',
        '{"tokens":{"output":true},"prices":{"output":"1.0"}}',
        '{"tokens":{"output":"not-a-decimal"},"prices":{"output":"1.0"}}',
    ],
)
def test_rejects_nonfinite_numbers_without_emitting_a_report(
    tmp_path: Path, input_text: str
) -> None:
    result = run_calculator(tmp_path, input_text)
    assert result.returncode != 0
    assert result.stdout == ""
    assert "finite decimal" in result.stderr


@pytest.mark.parametrize(
    "input_text,expected_error",
    [
        ("[]", "JSON object"),
        ('{"tokens":[]}', "tokens must be a JSON object"),
        ('{"tokens":{"output":-10},"prices":{"output":"1.0"}}', "non-negative"),
        ('{"tokens":{"output":10},"prices":{"output":"-0.5"}}', "non-negative"),
        ('{"token_unit":0,"tokens":{"output":10},"prices":{"output":"1.0"}}', "token_unit must be positive"),
        ('{"energy":{"wh":-5,"price_per_kwh":"0.5"}}', "non-negative"),
        (
            '{"depreciation":{"device_price":"1000","years":"5","allocation_fraction":"1.5",'
            '"annual_ai_hours":"100","run_hours":"1"}}',
            "allocation_fraction must be between 0 and 1",
        ),
    ],
)
def test_rejects_negative_or_malformed_domain_inputs(
    tmp_path: Path, input_text: str, expected_error: str
) -> None:
    result = run_calculator(tmp_path, input_text)
    assert result.returncode != 0
    assert result.stdout == ""
    assert expected_error in result.stderr


def test_normal_calculation_still_supports_decimal_strings_and_zero(tmp_path: Path) -> None:
    result = run_calculator(
        tmp_path,
        """
        {"tokens":{"cached_input":1000000,"uncached_input":1000,"output":2000},
         "prices":{"cached_input":"0.05","uncached_input":"1.50","output":"4.50"},
         "actual_bill":"0.06","energy":{"wh":"100","price_per_kwh":"0.66",
         "grid_kg_per_kwh":"0.40"},"depreciation":{"device_price":"50000",
         "years":"5","allocation_fraction":"0.25","annual_ai_hours":"1000",
         "run_hours":0}}
    """,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["calculated_api_cost"] == "0.0605"
    assert report["actual_minus_calculated"] == "-0.0005"
    assert report["energy"] == {
        "kwh": "0.1",
        "electricity_cost": "0.066",
        "operational_kg_co2e": "0.04",
    }
    assert report["depreciation"] == {
        "annual_allocated": "2500",
        "per_ai_hour": "2.5",
        "run_cost": "0",
    }


@pytest.mark.parametrize("category", ["cached_input", "uncached_input", "output"])
@pytest.mark.parametrize("explicit_null", [False, True], ids=["omitted", "null"])
def test_measured_token_class_must_have_a_price(
    tmp_path: Path, category: str, explicit_null: bool
) -> None:
    prices = {category: None} if explicit_null else {}
    result = run_calculator(
        tmp_path,
        json.dumps(
            {
                "tokens": {category: 250000},
                "prices": prices,
                "actual_bill": "7.50",
            }
        ),
    )
    assert result.returncode != 0
    assert result.stdout == ""
    assert f"prices.{category}" in result.stderr


def test_explicit_zero_is_free_and_unused_categories_need_no_price(tmp_path: Path) -> None:
    result = run_calculator(
        tmp_path,
        json.dumps(
            {
                "tokens": {"cached_input": 1000000, "uncached_input": 0, "output": 250000},
                "prices": {"cached_input": "0.50", "output": 0},
                "actual_bill": "0.50",
            }
        ),
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["calculated_api_cost"] == "0.5"
    assert report["actual_minus_calculated"] == "0"


def test_energy_only_does_not_require_token_prices(tmp_path: Path) -> None:
    result = run_calculator(tmp_path, '{"energy":{"wh":500,"price_per_kwh":"0.6"}}')
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["energy"]["electricity_cost"] == "0.3"

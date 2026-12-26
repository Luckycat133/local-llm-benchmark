"""Calculate component API, electricity, carbon, and depreciation costs."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path
from typing import Any

getcontext().prec = 28


def dec(value: Any, default: str = "0", *, label: str = "input") -> Decimal:
    if isinstance(value, bool):
        raise SystemExit(f"cost calculator inputs must be finite decimals, not boolean ({label})")
    try:
        number = Decimal(str(default if value is None else value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise SystemExit(f"cost calculator inputs must be finite decimals ({label})") from exc
    if not number.is_finite():
        raise SystemExit(f"cost calculator inputs must be finite decimals ({label})")
    return number


def _require_non_negative(value: Decimal, label: str) -> Decimal:
    if value < 0:
        raise SystemExit(f"{label} must be non-negative")
    return value


def _require_mapping(section: Any, label: str) -> dict[str, Any]:
    if section is None:
        return {}
    if not isinstance(section, dict):
        raise SystemExit(f"{label} must be a JSON object")
    return section


def text(value: Decimal) -> str:
    normalized = value.normalize()
    if normalized == 0:
        return "0"
    return format(normalized, "f")


def calculate_cost_report(source: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(source, dict):
        raise SystemExit("cost calculator input must be a JSON object")

    unit = dec(source.get("token_unit"), "1000000", label="token_unit")
    if unit <= 0:
        raise SystemExit("token_unit must be positive")
    tokens = _require_mapping(source.get("tokens"), "tokens")
    prices = _require_mapping(source.get("prices"), "prices")

    components: dict[str, Decimal] = {}
    for key in ("cached_input", "uncached_input", "output"):
        count = _require_non_negative(dec(tokens.get(key), label=f"tokens.{key}"), f"tokens.{key}")
        price = prices.get(key)
        if count and price is None:
            raise SystemExit(f"prices.{key} is required for nonzero {key} tokens")
        unit_price = _require_non_negative(dec(price, label=f"prices.{key}"), f"prices.{key}")
        components[key] = count / unit * unit_price
    api_total = sum(components.values(), Decimal(0))

    result: dict[str, Any] = {
        "currency": source.get("currency", "unspecified"),
        "token_unit": text(unit),
        "api_components": {key: text(value) for key, value in components.items()},
        "calculated_api_cost": text(api_total),
    }

    if source.get("actual_bill") is not None:
        actual = _require_non_negative(dec(source["actual_bill"], label="actual_bill"), "actual_bill")
        result["actual_bill"] = text(actual)
        result["actual_minus_calculated"] = text(actual - api_total)

    energy = _require_mapping(source.get("energy"), "energy")
    if energy:
        wh = _require_non_negative(dec(energy.get("wh"), label="energy.wh"), "energy.wh")
        price_per_kwh = _require_non_negative(
            dec(energy.get("price_per_kwh"), label="energy.price_per_kwh"),
            "energy.price_per_kwh",
        )
        kwh = wh / Decimal(1000)
        electricity = kwh * price_per_kwh
        result["energy"] = {
            "kwh": text(kwh),
            "electricity_cost": text(electricity),
        }
        if energy.get("grid_kg_per_kwh") is not None:
            grid_intensity = _require_non_negative(
                dec(energy.get("grid_kg_per_kwh"), label="energy.grid_kg_per_kwh"),
                "energy.grid_kg_per_kwh",
            )
            result["energy"]["operational_kg_co2e"] = text(kwh * grid_intensity)

    depreciation = _require_mapping(source.get("depreciation"), "depreciation")
    if depreciation:
        years = dec(depreciation.get("years"), label="depreciation.years")
        annual_hours = dec(depreciation.get("annual_ai_hours"), label="depreciation.annual_ai_hours")
        if years <= 0 or annual_hours <= 0:
            raise SystemExit("depreciation years and annual_ai_hours must be positive")
        device_price = _require_non_negative(
            dec(depreciation.get("device_price"), label="depreciation.device_price"),
            "depreciation.device_price",
        )
        allocation = dec(depreciation.get("allocation_fraction"), label="depreciation.allocation_fraction")
        if allocation < 0 or allocation > 1:
            raise SystemExit("depreciation.allocation_fraction must be between 0 and 1")
        run_hours = _require_non_negative(
            dec(depreciation.get("run_hours"), label="depreciation.run_hours"),
            "depreciation.run_hours",
        )
        annual = device_price / years * allocation
        hourly = annual / annual_hours
        run_cost = hourly * run_hours
        result["depreciation"] = {
            "annual_allocated": text(annual),
            "per_ai_hour": text(hourly),
            "run_cost": text(run_cost),
        }

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8") as handle:
            source = json.load(handle)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid JSON in cost calculator input: {exc}") from exc

    result = calculate_cost_report(source)
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

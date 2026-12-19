#!/usr/bin/env python3
"""Calculate component API, electricity, carbon, and depreciation costs."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any


getcontext().prec = 28


def dec(value: Any, default: str = "0") -> Decimal:
    number = Decimal(str(default if value is None else value))
    if not number.is_finite():
        raise SystemExit("cost calculator inputs must be finite decimals")
    return number


def text(value: Decimal) -> str:
    return format(value.normalize(), "f")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))

    unit = dec(source.get("token_unit"), "1000000")
    if unit <= 0:
        raise ValueError("token_unit must be positive")
    tokens = source.get("tokens", {})
    prices = source.get("prices", {})

    components: dict[str, Decimal] = {}
    for key in ("cached_input", "uncached_input", "output"):
        count = dec(tokens.get(key))
        price = prices.get(key)
        if count and price is None:
            raise SystemExit(f"prices.{key} is required for nonzero {key} tokens")
        components[key] = count / unit * dec(price)
    api_total = sum(components.values(), Decimal(0))

    result: dict[str, Any] = {
        "currency": source.get("currency", "unspecified"),
        "token_unit": text(unit),
        "api_components": {key: text(value) for key, value in components.items()},
        "calculated_api_cost": text(api_total),
    }

    if source.get("actual_bill") is not None:
        actual = dec(source["actual_bill"])
        result["actual_bill"] = text(actual)
        result["actual_minus_calculated"] = text(actual - api_total)

    energy = source.get("energy") or {}
    if energy:
        kwh = dec(energy.get("wh")) / Decimal(1000)
        electricity = kwh * dec(energy.get("price_per_kwh"))
        result["energy"] = {
            "kwh": text(kwh),
            "electricity_cost": text(electricity),
        }
        if energy.get("grid_kg_per_kwh") is not None:
            result["energy"]["operational_kg_co2e"] = text(
                kwh * dec(energy.get("grid_kg_per_kwh"))
            )

    depreciation = source.get("depreciation") or {}
    if depreciation:
        years = dec(depreciation.get("years"))
        annual_hours = dec(depreciation.get("annual_ai_hours"))
        if years <= 0 or annual_hours <= 0:
            raise ValueError("depreciation years and annual_ai_hours must be positive")
        annual = (
            dec(depreciation.get("device_price"))
            / years
            * dec(depreciation.get("allocation_fraction"))
        )
        hourly = annual / annual_hours
        run_cost = hourly * dec(depreciation.get("run_hours"))
        result["depreciation"] = {
            "annual_allocated": text(annual),
            "per_ai_hour": text(hourly),
            "run_cost": text(run_cost),
        }

    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

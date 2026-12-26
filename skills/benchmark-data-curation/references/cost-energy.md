# Cost and energy calculations

Always refresh current prices and tariffs when the result will be published.

## API token cost

For a one-million-token price unit:

```text
API cost =
  cached_input_tokens   / 1,000,000 × cached_input_price
+ uncached_input_tokens / 1,000,000 × uncached_input_price
+ output_tokens         / 1,000,000 × output_price
```

Each token class with nonzero usage needs its own price. Use an explicit zero for a free class; omitting its price (or setting it to null) does not mean free.

If prices vary by time window, calculate each call with the price active at its timestamp before summing. Preserve currency and tax treatment.

An account bill rounded to cents can differ slightly from a high-precision calculation. Report the calculated total and actual charged total separately, explain normal rounding, and investigate larger gaps.

## Local API-equivalent value

Apply the same current component prices to locally observed token categories only when the runtime exposes enough information to distinguish newly prefetched from reused prompt tokens. Label the result `api_equivalent`, not `local_cost`.

## Electricity

```text
energy_kWh = integrated_energy_Wh / 1000
electricity_cost = energy_kWh × applicable_tariff_per_kWh
```

If only periodic watts are available, integrate over sample intervals. Record whether the measurement is whole-system, SoC, GPU, process, or outlet power. Do not compare cloud inference against the local computer's idle/recording power.

## Device cost

A transparent straight-line allocation example:

```text
annual_allocated_depreciation = device_price / years × AI_allocation_fraction
depreciation_per_AI_hour = annual_allocated_depreciation / annual_AI_hours
run_depreciation = depreciation_per_AI_hour × run_hours
```

Store all assumptions. Existing owners may care mainly about marginal electricity; purchase decisions require device cost and utilization.

## Carbon

Operational emissions:

```text
kg_CO2e = energy_kWh × regional_grid_factor_kg_CO2e_per_kWh
```

Use an authoritative regional factor and date. Treat embodied carbon as a separate lifecycle scenario rather than silently adding it to operational emissions.

## Calculator input

`scripts/cost_calculator.py` accepts:

```json
{
  "currency": "CNY",
  "token_unit": 1000000,
  "tokens": {"cached_input": 1000000, "uncached_input": 1000, "output": 2000},
  "prices": {"cached_input": "0.05", "uncached_input": "1.50", "output": "4.50"},
  "actual_bill": "0.06",
  "energy": {"wh": "100", "price_per_kwh": "0.66", "grid_kg_per_kwh": "0.40"},
  "depreciation": {"device_price": "50000", "years": "5", "allocation_fraction": "0.25", "annual_ai_hours": "1000", "run_hours": "1"}
}
```

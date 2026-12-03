# FuelFrontier

**Find the exact city/highway split where the lowest-fuel option changes.**

[![GenVM checks](https://github.com/gabrieladash123-bit/fuel-frontier/actions/workflows/checks.yml/badge.svg)](https://github.com/gabrieladash123-bit/fuel-frontier/actions/workflows/checks.yml)
[Contract](contracts/fuel_frontier.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x8e409C59C17a274Bc091fE4e430092287C9Bf2C5) · [Proof journal](proofs/studionet.json) · [Hosted verification](https://github.com/gabrieladash123-bit/fuel-frontier/actions/runs/47089155267)

A fleet comparing rated fuel use can have one winner for highway trips and another for city trips. FuelFrontier uses published EPA ratings for two to six regular-gasoline vehicle configurations. It builds the exact lower envelope over all possible city-mile shares and makes the result readable by other GenLayer contracts.

```mermaid
flowchart LR
    I[Vehicle record IDs] --> L[Leader fetches city and highway ratings]
    I --> V[Validators independently fetch the ratings]
    L --> C[Compute exact crossovers and winner sets]
    V --> D[Recompute exact crossovers and winner sets]
    C --> A{Full agreement}
    D --> A
    A --> F[Store fuel frontier]
    F --> Q[Quote a specific trip mix]
```

## Evidence and computation

The leader and each validator fetch the official record for every ID. They check each record's identifier, fuel category, model year, and positive city and highway MPG. They normalize the ratings and compare the complete envelope and its source records exactly. A rating change can invalidate consensus even for a vehicle that never wins. [FuelEconomy.gov web services](https://www.fueleconomy.gov/feg/ws/) · [GenLayer equivalence](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

For city fraction `s`, rated gallons per mile are `s / city_mpg + (1 − s) / highway_mpg`. Each vehicle's cost is a line. The contract finds pairwise intersections, retains the points where minimum-cost lines meet, and evaluates the winning set in each open interval. Endpoint ties and vehicles that win only at a single crossing are preserved. Every fraction is reduced and stored as `[numerator, denominator]`.

| Method | Result |
| --- | --- |
| `build(ids)` | Publish the normalized evidence, exact crossover points, and winners. |
| `get_frontier(id)` | Read the immutable result. |
| `quote(id, city_miles, total_miles)` | Resolve an exact trip share to winning IDs and rated gallons per 100 miles. |

The comparison is conditional on the selected configurations and their published laboratory ratings. It treats city and highway miles as separate segments. A later rating revision can produce a different content ID.

### Demonstration vehicles

| EPA ID | 2024 configuration | City MPG | Highway MPG |
| ---: | --- | ---: | ---: |
| 46868 | [Kia Niro FE](https://www.fueleconomy.gov/feg/noframes/46868.shtml) | 53 | 54 |
| 47243 | [Toyota Prius](https://www.fueleconomy.gov/feg/noframes/47243.shtml) | 57 | 56 |
| 47350 | [Hyundai Elantra Hybrid Blue](https://www.fueleconomy.gov/feg/noframes/47350.shtml) | 51 | 58 |

## StudioNet proof

The exact crossover is `969/4217` of miles in city driving, about 22.9784%. Both transactions finalized with 3 of 5 agree votes. The proof checked the stored frontier, five onchain quotes, and the exact source code. [Deployment transaction](https://explorer-studio.genlayer.com/tx/0xb52c8e13716dbaf2b63863d9530148e525ab49cd17103d2ba9a3a605e2944444) · [Frontier transaction](https://explorer-studio.genlayer.com/tx/0x72651a61def2dc6c307e76b2ea13341b69df8a8ce734ebb3476283189d5ae5fb)

| City fraction | Lowest rated fuel use | Gallons per 100 miles |
| --- | --- | ---: |
| `9689/42170` | Hyundai Elantra Hybrid Blue | `11092465/6236943` |
| `969/4217` | Hyundai Elantra Hybrid Blue and Toyota Prius | `7500/4217` |
| `9691/42170` | Toyota Prius | `11969995/6730332` |

## Checks

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/fuel_frontier.py
python -m pytest tests/direct -q
npm ci
npm run preflight
npm run verify
```

The replay computes each vehicle's feasible winning region by intersecting exact inequalities. It independently checks quotes on both sides of the crossover and at the tie.

# FuelFrontier

**Category** · Intelligent Contracts

FuelFrontier computes which of several EPA-rated gasoline vehicle configurations minimizes fuel use at each city/highway mileage mix. Downstream contracts can query the exact crossover, every tied winner, and the rated gallons per 100 miles for a trip.

The leader and validators independently fetch the official FuelEconomy.gov records. Each validates comparable fuel types and exact city and highway ratings, then recomputes the lower envelope. Agreement covers the full normalized records, interval winners, and exact thresholds.

The implementation keeps losing intersections out of the published result and retains ties at endpoints or isolated crossings. Direct tests cover equal lines, ties, nonbinding crossings, malformed evidence, and source changes that leave the previous winning set intact. The independent replay builds winning regions by intersecting inequalities and verifies the onchain quotes.

The StudioNet demonstration compared three 2024 models. It found an exact tie between the Hyundai Elantra Hybrid Blue and Toyota Prius at `969/4217` city-mile share. The five verified quotes include both endpoints and each side of the crossover.

- [Repository](https://github.com/gabrieladash123-bit/fuel-frontier) · [GenVM checks](https://github.com/gabrieladash123-bit/fuel-frontier/actions/runs/47057674544)
- [StudioNet contract](https://explorer-studio.genlayer.com/address/0x8e409C59C17a274Bc091fE4e430092287C9Bf2C5) · [Deployment](https://explorer-studio.genlayer.com/tx/0xb52c8e13716dbaf2b63863d9530148e525ab49cd17103d2ba9a3a605e2944444) · [EPA frontier transaction](https://explorer-studio.genlayer.com/tx/0x72651a61def2dc6c307e76b2ea13341b69df8a8ce734ebb3476283189d5ae5fb)
- [Proof journal](https://github.com/gabrieladash123-bit/fuel-frontier/blob/main/proofs/studionet.json) · [Hosted verification](https://github.com/gabrieladash123-bit/fuel-frontier/actions/runs/47089155267)

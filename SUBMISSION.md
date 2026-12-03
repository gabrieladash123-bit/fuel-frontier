# FuelFrontier

**Category** · Intelligent Contracts

FuelFrontier computes which of several EPA-rated gasoline vehicle configurations minimizes fuel use at each city/highway mileage mix. Downstream contracts can query the exact crossover, every tied winner, and the rated gallons per 100 miles for a trip.

The leader and validators independently fetch the official FuelEconomy.gov records. Each validates comparable fuel types and exact city and highway ratings, then recomputes the lower envelope. Agreement covers the full normalized records, interval winners, and exact thresholds.

The implementation keeps losing intersections out of the published result and retains ties at endpoints or isolated crossings. Direct tests cover equal lines, ties, nonbinding crossings, malformed evidence, and source changes that leave the previous winning set intact. The independent replay builds winning regions by intersecting inequalities and verifies the onchain quotes.

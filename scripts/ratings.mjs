import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const API = "https://www.fueleconomy.gov/ws/rest/vehicle/";
export const vehicles = [46868, 47243, 47350];
const zero = [0n, 1n];
const one = [1n, 1n];

export function canonical(value) {
  if (typeof value === "bigint") return Number(value);
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

export function sha(value) {
  return createHash("sha256").update(value).digest("hex");
}

function rational(n, d) {
  assert.notEqual(d, 0n);
  let a = n < 0n ? -n : n;
  let b = d < 0n ? -d : d;
  while (b) [a, b] = [b, a % b];
  const divisor = d < 0n ? -a : a;
  return [n / divisor, d / divisor];
}

const compare = ([a, b], [c, d]) => (a * d < c * b ? -1 : a * d > c * b ? 1 : 0);
const subtract = ([a, b], [c, d]) => rational(a * d - c * b, b * d);
const divide = ([a, b], [c, d]) => rational(a * d, b * c);
const midpoint = ([a, b], [c, d]) => rational(a * d + c * b, 2n * b * d);

export function normalize(id, row) {
  const integer = value => {
    assert((typeof value === "number" && Number.isInteger(value)) || (typeof value === "string" && /^\d{1,6}$/.test(value)));
    return Number(value);
  };
  const label = value => {
    assert(typeof value === "string" && value.length >= 1 && value.length <= 120);
    const cleaned = value.trim().replace(/\s+/g, " ");
    assert(cleaned && !/\p{C}/u.test(cleaned));
    return cleaned;
  };
  assert.equal(integer(row.id), id);
  assert.equal(row.fuelType, "Regular");
  assert.equal(row.fuelType1, "Regular Gasoline");
  assert(["", null, undefined].includes(row.fuelType2));
  const [city_mpg, highway_mpg, year] = [row.city08, row.highway08, row.year].map(integer);
  assert(city_mpg >= 1 && city_mpg <= 200 && highway_mpg >= 1 && highway_mpg <= 200 && year >= 1984 && year <= 2100);
  return { id, year, city_mpg, highway_mpg, make: label(row.make), model: label(row.model), source: API + id };
}

async function rating(id) {
  const response = await fetch(API + id, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(20_000) });
  assert(response.ok, `EPA HTTP ${response.status} for ${id}`);
  return normalize(id, await response.json());
}

function bestRegion(candidate, lines) {
  let from = zero;
  let to = one;
  for (const other of lines) {
    const limit = subtract(other.intercept, candidate.intercept);
    const slopeChange = subtract(candidate.slope, other.slope);
    const direction = compare(slopeChange, zero);
    if (direction === 0) {
      if (compare(limit, zero) < 0) return null;
      continue;
    }
    const bound = divide(limit, slopeChange);
    if (direction < 0 && compare(bound, from) > 0) from = bound;
    if (direction > 0 && compare(bound, to) < 0) to = bound;
    if (compare(from, to) > 0) return null;
  }
  return { id: candidate.id, from, to };
}

export function compileFrontier(input) {
  const ratings = [...input].sort((a, b) => a.id - b.id);
  const lines = ratings.map(({ id, city_mpg, highway_mpg }) => {
    const intercept = rational(1n, BigInt(highway_mpg));
    return { id, intercept, slope: subtract(rational(1n, BigInt(city_mpg)), intercept) };
  });
  // A vehicle's active region is the intersection of all pairwise lower-cost inequalities.
  const ranges = lines.map(line => bestRegion(line, lines)).filter(Boolean);
  const endpoints = [...ranges.flatMap(({ from, to }) => [from, to])].sort(compare);
  const points = endpoints.filter((point, index) => index === 0 || compare(point, endpoints[index - 1]) !== 0);
  const covering = point => ranges.filter(({ from, to }) => compare(point, from) >= 0 && compare(point, to) <= 0).map(({ id }) => id);
  const normalized = canonical({ vehicles: ratings, knots: points.map(point => ({ city_fraction: point, winners: covering(point) })),
    open_intervals: points.slice(1).map((point, index) => covering(midpoint(points[index], point))) });
  return canonical({ ...normalized, id: sha(JSON.stringify(normalized)) });
}

export async function independentFrontier() {
  return compileFrontier(await Promise.all(vehicles.map(rating)));
}

export function expectedQuote(frontier, city, total) {
  const cityMiles = BigInt(city);
  const roadMiles = BigInt(total);
  let minimum;
  let winners = [];
  for (const row of frontier.vehicles) {
    const highway = BigInt(row.highway_mpg);
    const urban = BigInt(row.city_mpg);
    const gallons = rational(100n * (cityMiles * highway + (roadMiles - cityMiles) * urban), roadMiles * highway * urban);
    if (minimum === undefined || compare(gallons, minimum) < 0) {
      minimum = gallons;
      winners = [];
    }
    if (compare(gallons, minimum) === 0) winners.push(row.id);
  }
  return canonical({ city_fraction: rational(cityMiles, roadMiles), winners, gallons_per_100_miles: minimum });
}

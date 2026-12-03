# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import hashlib
import json
from fractions import Fraction

from genlayer import *


API = "https://www.fueleconomy.gov/ws/rest/vehicle/"


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _pair(value: Fraction) -> list[int]:
    return [value.numerator, value.denominator]


def _name(value) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 120:
        raise ValueError("Invalid vehicle name")
    label = " ".join(value.split())
    if not label or not label.isprintable():
        raise ValueError("Invalid vehicle name")
    return label


def _integer(value) -> int:
    if type(value) is int:
        return value
    if isinstance(value, str) and 1 <= len(value) <= 6 and value.isascii() and value.isdigit():
        return int(value)
    raise ValueError("Invalid EPA integer")


def _rating(vehicle: int) -> dict:
    source = API + str(vehicle)
    response = gl.nondet.web.get(source, headers={"Accept": "application/json"})
    if response.status != 200 or len(response.body) > 24_000:
        raise gl.vm.UserError("EPA vehicle record unavailable")
    try:
        data = json.loads(response.body.decode("utf-8"))
        if _integer(data["id"]) != vehicle:
            raise ValueError("Vehicle identifier mismatch")
        if (data["fuelType"] != "Regular" or data["fuelType1"] != "Regular Gasoline"
                or data.get("fuelType2") not in (None, "")):
            raise ValueError("Expected a single regular gasoline fuel")
        city, highway, year = (_integer(data[field]) for field in ("city08", "highway08", "year"))
        if not 1984 <= year <= 2100:
            raise ValueError("Invalid model year")
        if any(not 1 <= mpg <= 200 for mpg in (city, highway)):
            raise ValueError("Invalid published MPG")
        return {"id": vehicle, "year": year, "make": _name(data["make"]), "model": _name(data["model"]),
                "city_mpg": city, "highway_mpg": highway, "source": source}
    except (KeyError, TypeError, ValueError, RecursionError):
        raise gl.vm.UserError("Invalid or unsupported EPA vehicle record")


def _line(vehicle: dict) -> tuple[Fraction, Fraction]:
    highway = Fraction(1, vehicle["highway_mpg"])
    return highway, Fraction(1, vehicle["city_mpg"]) - highway


def _winners(lines: dict, share: Fraction) -> list[int]:
    values = {identifier: intercept + slope * share for identifier, (intercept, slope) in lines.items()}
    minimum = min(values.values())
    return [identifier for identifier, amount in values.items() if amount == minimum]


def _frontier(vehicles: list[dict]) -> dict:
    lines = {vehicle["id"]: _line(vehicle) for vehicle in vehicles}
    coefficients = list(lines.values())
    points = {Fraction(0), Fraction(1)}
    for index, (base, slope) in enumerate(coefficients):
        for other_base, other_slope in coefficients[index + 1:]:
            if slope == other_slope:
                continue
            point = (other_base - base) / (slope - other_slope)
            if 0 < point < 1:
                points.add(point)
    kept = []
    for point in sorted(points):
        winners = _winners(lines, point)
        if point in (0, 1) or len({lines[identifier][1] for identifier in winners}) > 1:
            kept.append((point, winners))
    return {"vehicles": vehicles,
            "knots": [{"city_fraction": _pair(point), "winners": winners} for point, winners in kept],
            "open_intervals": [_winners(lines, (left[0] + right[0]) / 2) for left, right in zip(kept, kept[1:])]}


class FuelFrontier(gl.Contract):
    frontiers: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.write
    def build(self, identifiers: list[u32]) -> dict:
        if not 2 <= len(identifiers) <= 6 or any(identifier < 1 or identifier > 100_000 for identifier in identifiers):
            raise gl.vm.UserError("Expected two to six EPA vehicle IDs")
        if len(set(identifiers)) != len(identifiers):
            raise gl.vm.UserError("Duplicate EPA vehicle ID")
        ordered = sorted(identifiers)

        def observe():
            return _canonical(_frontier([_rating(identifier) for identifier in ordered]))

        def validate(leader):
            if not isinstance(leader, gl.vm.Return):
                return False
            try:
                return observe() == leader.calldata
            except gl.vm.UserError:
                return False

        observed = gl.vm.run_nondet_unsafe(observe, validate)
        result = json.loads(observed)
        identifier = hashlib.sha256(observed.encode("utf-8")).hexdigest()
        result["id"] = identifier
        self.frontiers[identifier] = _canonical(result)
        return result

    @gl.public.view
    def get_frontier(self, identifier: str) -> dict | None:
        return json.loads(self.frontiers[identifier]) if len(identifier) == 64 and identifier in self.frontiers else None

    @gl.public.view
    def quote(self, identifier: str, city_miles: u32, total_miles: u32) -> dict | None:
        frontier = self.get_frontier(identifier)
        if frontier is None or total_miles == 0 or city_miles > total_miles:
            return None
        share = Fraction(city_miles, total_miles)
        winners = []
        for index, knot in enumerate(frontier["knots"]):
            point = Fraction(*knot["city_fraction"])
            if share == point:
                winners = knot["winners"]
                break
            if share < point:
                winners = frontier["open_intervals"][index - 1]
                break
        vehicle = next(row for row in frontier["vehicles"] if row["id"] == winners[0])
        intercept, slope = _line(vehicle)
        return {"city_fraction": _pair(share), "winners": winners,
                "gallons_per_100_miles": _pair(100 * (intercept + slope * share))}

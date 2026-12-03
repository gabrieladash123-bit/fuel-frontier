import json
import re
from fractions import Fraction

import pytest


API = "https://www.fueleconomy.gov/ws/rest/vehicle/"


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/fuel_frontier.py", sdk_version="v0.2.16")


def rating(identifier, city, highway, **overrides):
    return {"id": str(identifier), "city08": str(city), "highway08": str(highway), "year": "2024", "make": "Example",
            "model": f"Vehicle {identifier}", "fuelType": "Regular", "fuelType1": "Regular Gasoline", "fuelType2": "", **overrides}


def provide(vm, records):
    vm.clear_mocks()
    for identifier, row in records.items():
        vm.mock_web(re.escape(API + str(identifier)), {"status": 200, "body": json.dumps(row).encode()})


def test_exact_boundary_and_ties_at_an_isolated_knot(direct_vm, contract, direct_bob):
    data = {1: rating(1, 60, 30), 2: rating(2, 30, 60), 3: rating(3, 40, 40), 4: rating(4, 60, 30)}
    provide(direct_vm, data)
    with direct_vm.prank(direct_bob):
        record = contract.build([4, 3, 2, 1])
    assert direct_vm.run_validator() is True
    assert record["knots"] == [{"city_fraction": [0, 1], "winners": [2]},
                               {"city_fraction": [1, 2], "winners": [1, 2, 3, 4]},
                               {"city_fraction": [1, 1], "winners": [1, 4]}]
    assert record["open_intervals"] == [[2], [1, 4]]
    key = record["id"]
    assert contract.get_frontier(key) == record
    assert contract.quote(key, 1, 2) == {"city_fraction": [1, 2], "winners": [1, 2, 3, 4], "gallons_per_100_miles": [5, 2]}
    for city in range(51):
        values = {i: 100 * (Fraction(city, 50 * int(row["city08"])) + Fraction(50-city, 50 * int(row["highway08"])))
                  for i, row in data.items()}
        quote = contract.quote(key, city, 50)
        assert quote["winners"] == [i for i, value in values.items() if value == min(values.values())]
        assert Fraction(*quote["gallons_per_100_miles"]) == min(values.values())


def test_nonbinding_crossing_is_removed(direct_vm, contract):
    provide(direct_vm, {1: rating(1, 80, 80), 2: rating(2, 30, 60), 3: rating(3, 60, 30)})
    record = contract.build([1, 2, 3])
    assert record["knots"] == [{"city_fraction": [0, 1], "winners": [1]}, {"city_fraction": [1, 1], "winners": [1]}]
    assert record["open_intervals"] == [[1]]
    assert contract.quote(record["id"], 2, 1) is None
    assert contract.quote(record["id"], 0, 0) is None
    assert contract.quote("0" * 64, 0, 1) is None


def test_endpoint_only_tie_and_equal_lines(direct_vm, contract):
    data = {1: rating(1, 60, 50), 2: rating(2, 40, 50), 3: rating(3, 60, 50)}
    provide(direct_vm, data)
    frontier = contract.build([2, 1, 3])
    assert frontier["open_intervals"] == [[1, 3]]
    assert contract.quote(frontier["id"], 0, 10)["winners"] == [1, 2, 3]
    assert contract.quote(frontier["id"], 1, 100)["winners"] == [1, 3]


def test_normalized_ratings_bind_even_losing_candidates(direct_vm, contract):
    data = {1: rating(1, 60, 50), 2: rating(2, 40, 40)}
    provide(direct_vm, data)
    original = contract.build([1, 2])
    provide(direct_vm, {1: rating(1, 60, 50, city08=60, model="  Vehicle   1 "), 2: data[2]})
    assert direct_vm.run_validator() is True
    provide(direct_vm, {1: data[1], 2: rating(2, 41, 40)})
    assert direct_vm.run_validator() is False
    rebuilt = contract.build([2, 1])
    assert rebuilt["knots"] == original["knots"] and rebuilt["id"] != original["id"]


@pytest.mark.parametrize("overrides", [
    {"id": "9"}, {"fuelType": "Gasoline or Electricity", "fuelType2": "Electricity"}, {"city08": 0}, {"highway08": True},
])
def test_rejects_noncomparable_or_malformed_sources(direct_vm, contract, overrides):
    provide(direct_vm, {1: rating(1, 60, 50), 2: rating(2, 50, 49, **overrides)})
    with direct_vm.expect_revert("Invalid or unsupported EPA vehicle record"):
        contract.build([1, 2])


def test_bad_inputs_are_rejected_before_fetching(direct_vm, contract):
    with direct_vm.expect_revert("Duplicate EPA vehicle ID"):
        contract.build([1, 1])
    with direct_vm.expect_revert("Expected two to six EPA vehicle IDs"):
        contract.build([1])

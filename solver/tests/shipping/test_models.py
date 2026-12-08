"""Task 0: units and estimate wire models (spec §2.1, §2.5)."""

import pytest
from palletopt_solver.shipping.models import EstimateRequest, HandlingUnitIn, PackageIn
from palletopt_solver.shipping.units import inch_up, lb, lb_up, length_plus_girth, sorted_dims_in
from pydantic import ValidationError


def test_inch_up_keeps_exact_inches():
    assert inch_up(1219.2) == 48
    assert inch_up(1016.0) == 40
    assert inch_up(1219.3) == 49
    assert inch_up(25.4) == 1
    assert inch_up(25.41) == 2


def test_lb_and_lb_up():
    assert lb(0.45359237) == pytest.approx(1.0)
    assert lb_up(lb(12)) == 27  # 26.455 lb
    assert lb_up(5.0) == 5


def test_sorted_dims_and_length_plus_girth():
    dims = sorted_dims_in(300, 1250, 400)
    assert dims == (50, 16, 12)
    assert length_plus_girth(dims) == 106


def test_estimate_request_round_trip():
    req = EstimateRequest(
        schema_version=1,
        packages=[PackageIn(ref="c1", length_mm=400, width_mm=300, height_mm=250, weight_kg=12)],
        handling_units=[
            HandlingUnitIn(ref="B1", length_mm=1219.2, width_mm=1016, height_mm=550, weight_kg=99.0, count=1)
        ],
    )
    assert EstimateRequest.model_validate_json(req.model_dump_json()) == req


def test_estimate_request_rejects_empty_and_extra():
    with pytest.raises(ValidationError) as exc:
        EstimateRequest(schema_version=1)
    assert exc.value.errors()[0]["loc"] == ("packages",)
    with pytest.raises(ValidationError):
        EstimateRequest.model_validate({"schema_version": 1, "packages": [], "handling_units": [], "x": 1})


def test_limits():
    pkg = {"ref": "p", "length_mm": 10, "width_mm": 10, "height_mm": 10, "weight_kg": 1}
    with pytest.raises(ValidationError):
        EstimateRequest.model_validate({"schema_version": 1, "packages": [pkg] * 201})
    hu = {**pkg, "count": 2001}
    with pytest.raises(ValidationError):
        EstimateRequest.model_validate({"schema_version": 1, "handling_units": [hu]})

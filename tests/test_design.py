from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from cctv.calculations import classify_dori
from cctv.main import EXCEL_MEDIA_TYPE, app


@pytest.fixture
def client():
    with TestClient(app) as session:
        yield session


@pytest.fixture
def example(client):
    response = client.get("/api/example")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("camera_id, width, density, level, mbps, tb, rate_source", [
    ("G-01", 12, 320, "Identification", 8, 2.592, "Entered"),
    ("W-01", 20, 128, "Recognition", 4.42368, 1.43327232, "Estimated"),
    ("P-01", 40, 48, "Detection", 2.5, 0.81, "Entered"),
])
def test_hand_calculated_zones(client, example, camera_id, width, density, level, mbps, tb, rate_source):
    example["cameras"] = [camera for camera in example["cameras"] if camera["id"] == camera_id]
    response = client.post("/api/calculate", json=example)
    assert response.status_code == 200
    result = response.json()
    row = result["cameras"][0]
    assert row["scene_width_m"] == pytest.approx(width)
    assert row["pixel_density_px_m"] == pytest.approx(density)
    assert row["dori"] == level
    assert row["meets_target"] is True
    assert row["bitrate_mbps"] == pytest.approx(mbps)
    assert row["bitrate_source"] == rate_source
    assert row["storage_tb"] == pytest.approx(tb)
    assert result["planned_storage_tb"] == pytest.approx(tb * 1.2)


@pytest.mark.parametrize("density, level", [
    (24.999, "Below detection"),
    (25, "Detection"),
    (62.499, "Detection"),
    (62.5, "Observation"),
    (124.999, "Observation"),
    (125, "Recognition"),
    (249.999, "Recognition"),
    (250, "Identification"),
])
def test_dori_boundaries(density, level):
    assert classify_dori(density) == level


def test_full_design_and_poe_totals(client, example):
    response = client.post("/api/calculate", json=example)
    assert response.status_code == 200
    result = response.json()
    assert result["total_bitrate_mbps"] == pytest.approx(21.84736)
    assert result["raw_storage_tb"] == pytest.approx(7.07854464)
    assert result["planned_storage_tb"] == pytest.approx(8.494253568)
    assert result["total_poe_load_w"] == 60
    assert [(row["used_ports"], row["load_w"], row["spare_w"]) for row in result["switches"]] == [
        (3, 42, 48), (2, 18, 27),
    ]
    assert all(row["within_limits"] for row in result["switches"])


def test_recording_schedule_and_target_failure(client, example):
    example["recording_hours_per_day"] = 12
    example["retention_days"] = 15
    example["cameras"][-1]["target"] = "Observation"
    result = client.post("/api/calculate", json=example).json()
    assert result["total_bitrate_mbps"] == pytest.approx(21.84736)
    assert result["raw_storage_tb"] == pytest.approx(7.07854464 / 4)
    assert result["cameras"][-1]["meets_target"] is False


def test_overloaded_switch_reports_each_constraint(client, example):
    example["switches"][0].update(poe_ports=2, poe_budget_w=35, max_port_w=15)
    result = client.post("/api/calculate", json=example).json()
    sw = result["switches"][0]
    assert sw["spare_ports"] == -1
    assert sw["spare_w"] == -7
    assert sw["cameras_over_port_limit"] == ["G-01"]
    assert sw["within_limits"] is False


@pytest.mark.parametrize("field, value", [("hfov_deg", 180), ("distance_m", 0), ("switch_id", "missing")])
def test_invalid_camera_inputs(client, example, field, value):
    example["cameras"][0][field] = value
    assert client.post("/api/calculate", json=example).status_code == 422


def test_overflowing_numeric_input_returns_validation_error(client, example):
    import json

    example["cameras"][0]["distance_m"] = "replace-distance"
    payload = json.dumps(example).replace('"replace-distance"', "1e400")
    response = client.post("/api/calculate", content=payload, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_duplicate_ids(client, example):
    example["cameras"][1]["id"] = "g-01"
    assert client.post("/api/calculate", json=example).status_code == 422


def test_excel_workbook_is_readable_and_values_match_design(client, example):
    example["name"] = "=1+1"
    response = client.post("/api/export", json=example)
    assert response.status_code == 200
    assert response.headers["content-type"] == EXCEL_MEDIA_TYPE
    assert 'filename="cctv-design.xlsx"' in response.headers["content-disposition"]
    workbook = load_workbook(BytesIO(response.content))
    assert workbook.sheetnames == ["Design Summary", "Camera Schedule", "Bill of Quantities", "PoE Budget"]
    assert workbook["Design Summary"]["B2"].value == "=1+1"
    assert workbook["Design Summary"]["B2"].data_type == "s"
    assert workbook["Camera Schedule"].max_row == 6
    assert workbook["Camera Schedule"]["I2"].value == pytest.approx(320)
    boq = list(workbook["Bill of Quantities"].values)[1:]
    assert sum(quantity for kind, _, quantity, _, _ in boq if kind == "Camera") == 5
    assert sum(quantity for kind, _, quantity, _, _ in boq if kind == "PoE switch") == 2
    assert boq[-1][2] == pytest.approx(8.494253568)
    assert workbook["PoE Budget"]["F3"].value == 18


def test_web_entry_points(client):
    assert "CCTV Design Toolkit" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200

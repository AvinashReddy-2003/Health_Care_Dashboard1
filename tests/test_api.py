from datetime import timedelta

import pytest

from app import create_app, db


@pytest.fixture
def app(tmp_path):
    return create_app({"DATABASE": str(tmp_path / "test.db"), "TESTING": True})


@pytest.fixture
def client(app):
    return app.test_client()


def post(client, **over):
    body = {"patient_id": "p1", "description": "Headache", "severity": 5}
    body.update(over)
    return client.post("/api/symptoms", json=body)


def test_valid_entry_created(client):
    r = post(client)
    assert r.status_code == 201
    assert r.json["message"] == "Symptom logged successfully"
    assert r.json["log"]["description"] == "Headache"


def test_description_is_trimmed(client):
    assert post(client, description="  Cough  ").json["log"]["description"] == "Cough"


@pytest.mark.parametrize("desc", ["", "   ", None, 123, "x" * 501])
def test_invalid_description(client, desc):
    r = post(client, description=desc)
    assert r.status_code == 400
    assert "description" in r.json["details"]


@pytest.mark.parametrize("sev", [0, 11, -1, 5.5, "5", None, True])
def test_invalid_severity(client, sev):
    r = post(client, severity=sev)
    assert r.status_code == 400
    assert "severity" in r.json["details"]


@pytest.mark.parametrize("sev", [1, 10])
def test_severity_boundaries_ok(client, sev):
    assert post(client, severity=sev).status_code == 201


@pytest.mark.parametrize("pid", ["", "a b", "x" * 65, None, "../etc", "<script>"])
def test_invalid_patient_id(client, pid):
    assert post(client, patient_id=pid).status_code == 400


def test_missing_fields_and_bad_json(client):
    assert client.post("/api/symptoms", json={}).status_code == 400
    assert client.post("/api/symptoms", data="not json", content_type="application/json").status_code == 400
    assert client.post("/api/symptoms", json=[1, 2]).status_code == 400


def test_five_logs_unique_timestamps_sorted_ascending(client):
    for i in range(5):
        post(client, description=f"s{i}", severity=i + 1)
    logs = client.get("/api/patients/p1/symptoms").json["logs"]
    stamps = [l["timestamp"] for l in logs]
    assert len(logs) == 5
    assert len(set(stamps)) == 5
    assert stamps == sorted(stamps)
    assert [l["description"] for l in logs] == [f"s{i}" for i in range(5)]


def test_collision_gets_unique_timestamp(app):
    with app.app_context():
        t = db.now_utc()
        a = db.insert_log("p1", "a", 3, t)
        b = db.insert_log("p1", "b", 3, t)
        assert a["timestamp"] != b["timestamp"]


def test_patients_are_isolated_and_unknown_is_empty(client):
    post(client, patient_id="p1")
    post(client, patient_id="p2")
    assert len(client.get("/api/patients/p1/symptoms").json["logs"]) == 1
    assert client.get("/api/patients/nobody/symptoms").json["logs"] == []


def test_trends_average_and_30_day_window(app, client):
    with app.app_context():
        db.insert_log("p1", "old", 10, db.now_utc() - timedelta(days=45))
    post(client, severity=2)
    post(client, severity=4)
    pts = client.get("/api/patients/p1/trends").json["points"]
    assert len(pts) == 1
    assert pts[0]["average"] == 3.0
    assert pts[0]["count"] == 2


def test_sql_injection_attempt_is_inert(client):
    post(client, description="'); DROP TABLE symptom_logs;--")
    assert len(client.get("/api/patients/p1/symptoms").json["logs"]) == 1


def test_unknown_route_returns_json_404(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and "error" in r.json

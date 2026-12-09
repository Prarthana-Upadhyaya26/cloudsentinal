def H(key):
    return {"X-API-Key": key}


def test_admin_required_to_create_repo(client):
    assert client.post("/api/v1/repositories", json={"name": "x"}).status_code == 401
    r = client.post("/api/v1/repositories", json={"name": "x"}, headers={"X-Admin-Token": "wrong"})
    assert r.status_code == 401


def test_duplicate_repo_conflict(client, api_key):
    r = client.post("/api/v1/repositories", json={"name": "org/demo"}, headers={"X-Admin-Token": "test-admin"})
    assert r.status_code == 409


def test_upload_requires_valid_key(client, vulnerable_payload):
    assert client.post("/api/v1/scans", json=vulnerable_payload).status_code == 401
    assert client.post("/api/v1/scans", json=vulnerable_payload, headers=H("cs_bad")).status_code == 401


def test_upload_and_query(client, api_key, vulnerable_payload):
    r = client.post("/api/v1/scans", json=vulnerable_payload, headers=H(api_key))
    assert r.status_code == 201
    scan_id = r.json()["scan_id"]
    assert r.json()["decision"] == "BLOCK"

    scan = client.get(f"/api/v1/scans/{scan_id}").json()
    assert scan["decision"] == "BLOCK"
    assert scan["critical_count"] == vulnerable_payload["decision"]["counts"]["critical"]
    assert scan["high_count"] == vulnerable_payload["decision"]["counts"]["high"]

    all_f = client.get(f"/api/v1/scans/{scan_id}/findings").json()
    assert {f["category"] for f in all_f} == {"sast", "dependency", "secret", "container", "iac"}
    assert all_f[0]["severity"] == "critical"  # sorted by severity

    blocking = client.get(f"/api/v1/scans/{scan_id}/findings", params={"blocking": True}).json()
    assert blocking and all(f["is_blocking"] for f in blocking)
    secrets_only = client.get(f"/api/v1/scans/{scan_id}/findings", params={"category": "secret"}).json()
    assert len(secrets_only) == 1

    repos = client.get("/api/v1/repositories").json()
    assert repos[0]["latest_scan"]["id"] == scan_id
    hist = client.get(f"/api/v1/repositories/{repos[0]['id']}/scans").json()
    assert [s["id"] for s in hist] == [scan_id]


def test_block_then_fix_compare(client, api_key, vulnerable_payload, clean_payload):
    a = client.post("/api/v1/scans", json=vulnerable_payload, headers=H(api_key)).json()["scan_id"]
    b = client.post("/api/v1/scans", json=clean_payload, headers=H(api_key)).json()
    assert b["decision"] == "PASS"

    diff = client.get(f"/api/v1/scans/{a}/compare/{b['scan_id']}").json()
    assert len(diff["fixed"]) == len(vulnerable_payload["findings"])
    assert diff["new"] == [] and diff["unchanged_count"] == 0

    trend = client.get("/api/v1/stats/trends").json()
    assert [t["decision"] for t in trend] == ["BLOCK", "PASS"]  # oldest first


def test_deployment_flow(client, api_key, clean_payload):
    sid = client.post("/api/v1/scans", json=clean_payload, headers=H(api_key)).json()["scan_id"]
    r = client.post(
        "/api/v1/deployments",
        json={"scan_id": sid, "status": "success", "url": "http://localhost:8080"},
        headers=H(api_key),
    )
    assert r.status_code == 201
    assert client.get(f"/api/v1/scans/{sid}/deployments").json()[0]["status"] == "success"


def test_deployment_for_other_repos_scan_rejected(client, api_key, clean_payload):
    sid = client.post("/api/v1/scans", json=clean_payload, headers=H(api_key)).json()["scan_id"]
    other = client.post(
        "/api/v1/repositories", json={"name": "org/other"}, headers={"X-Admin-Token": "test-admin"}
    ).json()["api_key"]
    r = client.post("/api/v1/deployments", json={"scan_id": sid, "status": "success"}, headers=H(other))
    assert r.status_code == 403


def test_not_found(client):
    assert client.get("/api/v1/scans/999").status_code == 404
    assert client.get("/api/v1/scans/1/findings").status_code == 404

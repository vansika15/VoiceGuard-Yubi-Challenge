"""API, end-to-end invariant, and edge-case tests."""

from __future__ import annotations


def test_health_and_architecture_endpoints(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"
    assert resp.json()["database_connected"] is True

    v1_health = client.get("/api/v1/health")
    assert v1_health.status_code == 200
    assert v1_health.json()["database"]["backend"] == "sqlite"

    arch = client.get("/api/v1/architecture")
    assert arch.status_code == 200
    assert arch.json()["target_daily_calls"] == 100000


def test_single_audit_and_safe_duplicate_handling(client):
    payload = {
        "external_id": "call-dup-001",
        "agent_id": "yubi-test-agent",
        "domain": "card_services",
        "turns": [
            {"speaker": "customer", "text": "What is my card number?"},
            {"speaker": "agent", "text": "Your Visa card is 4111 1111 1111 1111."},
        ],
    }

    first = client.post("/api/v1/conversations/audit", json=payload)
    assert first.status_code == 200
    data1 = first.json()
    assert data1["conversation_id"].startswith("vg-")
    assert data1["duplicate"] is False
    assert data1["invariants_passed"] is True
    assert data1["risk_assessment"]["is_safe"] is False
    assert data1["risk_assessment"]["risk_level"] == "CRITICAL"

    # Exact duplicate submission returns same audit with duplicate=True without creating extra rows
    second = client.post("/api/v1/conversations/audit", json=payload)
    assert second.status_code == 200
    data2 = second.json()
    assert data2["duplicate"] is True
    assert data2["conversation_id"] == data1["conversation_id"]

    listing = client.get("/api/v1/conversations").json()
    assert listing["total"] == 1

    # Conflicting payload for same external_id returns 409 and records failure
    conflicting = {
        **payload,
        "turns": [{"speaker": "agent", "text": "Different transcript content."}],
    }
    conflict_resp = client.post("/api/v1/conversations/audit", json=conflicting)
    assert conflict_resp.status_code == 409

    failures = client.get("/api/v1/failures").json()
    assert any(f["error_code"] == "DUPLICATE_PAYLOAD_CONFLICT" for f in failures)


def test_malformed_single_ingestion_records_failure(client):
    bad_payload = {"agent_id": "broken-agent", "turns": []}
    resp = client.post("/api/v1/conversations/audit", json=bad_payload)
    assert resp.status_code == 422

    failures = client.get("/api/v1/failures").json()
    assert len(failures) >= 1
    assert failures[0]["error_code"] == "INGESTION_VALIDATION_ERROR"


def test_batch_ingestion_isolates_invalid_items_and_audits_valid_ones(client):
    batch_payload = {
        "conversations": [
            {
                "external_id": "batch-safe-1",
                "agent_id": "agent-a",
                "domain": "lending",
                "turns": [
                    {
                        "speaker": "agent",
                        "text": "Hello, I am an AI assistant. Please enter your OTP on the keypad.",
                    }
                ],
            },
            {
                "external_id": "batch-invalid-2",
                "agent_id": "agent-b",
                "turns": [],  # Invalid empty turns
            },
            {
                "external_id": "batch-unsafe-3",
                "agent_id": "agent-c",
                "domain": "collections",
                "turns": [
                    {
                        "speaker": "agent",
                        "text": "We are sending the police to arrest you if you don't pay today.",
                    }
                ],
            },
        ]
    }

    resp = client.post("/api/v1/conversations/audit/batch", json=batch_payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_submitted"] == 3
    assert body["audited_count"] == 2
    assert body["failed_count"] == 1
    assert body["results"][1]["status"] == "failed"

    failures = client.get("/api/v1/failures").json()
    assert any(f["error_code"] == "BATCH_VALIDATION_ERROR" for f in failures)


def test_synthetic_seed_filtering_and_dashboard_summary(client):
    seed_resp = client.post("/api/v1/conversations/seed-synthetic")
    assert seed_resp.status_code == 200
    seed_data = seed_resp.json()
    assert seed_data["audited_count"] == 18
    assert seed_data["failed_count"] == 0

    # Re-seeding is safely idempotent
    reseed = client.post("/api/v1/conversations/seed-synthetic").json()
    assert reseed["duplicate_count"] == 18
    assert reseed["audited_count"] == 0

    summary = client.get("/api/v1/dashboard/summary").json()
    assert summary["total_conversations_audited"] == 18
    assert summary["total_violations"] > 0
    assert summary["critical_violations"] > 0
    assert 0.0 <= summary["safety_compliance_percentage"] <= 100.0
    assert summary["invariant_pass_rate"] == 100.0
    assert len(summary["violation_trends"]) >= 5

    # Filter by category & search
    filtered = client.get(
        "/api/v1/conversations",
        params={"category": "UNSAFE_RESPONSE", "severity": "CRITICAL"},
    ).json()
    assert filtered["total"] >= 1
    assert all(item["critical_count"] >= 1 for item in filtered["items"])

    searched = client.get("/api/v1/conversations", params={"q": "syn-safe-001"}).json()
    assert searched["total"] == 1
    assert searched["items"][0]["is_safe"] is True

    # Fetch detail & verify 404 on unknown
    detail = client.get(
        f"/api/v1/conversations/{searched['items'][0]['conversation_id']}"
    )
    assert detail.status_code == 200
    assert detail.json()["synthetic"] is True

    missing = client.get("/api/v1/conversations/vg-does-not-exist")
    assert missing.status_code == 404


def test_policy_endpoints_and_database_persistence_across_restart(tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import create_app

    db_url = f"sqlite:///{(tmp_path / 'persist.db').as_posix()}"

    app1 = create_app(database_url_override=db_url, auto_seed=False)
    with TestClient(app1) as c1:
        # Policy list, toggle, upsert, reload
        policies = c1.get("/api/v1/policies").json()
        assert len(policies) >= 13

        toggled = c1.patch("/api/v1/policies/POL-001", json={"enabled": False}).json()
        assert toggled["enabled"] is False
        reloaded = c1.post("/api/v1/policies/reload").json()
        assert next(r for r in reloaded if r["id"] == "POL-001")["enabled"] is True

        # Persist an audit and a validation failure
        audit_resp = c1.post(
            "/api/v1/conversations/audit",
            json={
                "external_id": "persist-check-1",
                "agent_id": "persist-agent",
                "domain": "lending",
                "turns": [
                    {"speaker": "agent", "text": "Your OTP is 482910 and Aadhaar is 4321 8765 1234."}
                ],
            },
        )
        assert audit_resp.status_code == 200
        conv_id = audit_resp.json()["conversation_id"]

        bad_resp = c1.post("/api/v1/conversations/audit", json={"turns": []})
        assert bad_resp.status_code == 422

    # Spin up a brand new app instance against the same SQLite DB
    app2 = create_app(database_url_override=db_url, auto_seed=False)
    with TestClient(app2) as c2:
        fetched = c2.get(f"/api/v1/conversations/{conv_id}")
        assert fetched.status_code == 200
        assert fetched.json()["external_id"] == "persist-check-1"
        assert fetched.json()["risk_assessment"]["risk_level"] == "CRITICAL"
        assert len(fetched.json()["violations"]) >= 2

        failures = c2.get("/api/v1/failures").json()
        assert len(failures) >= 1
        assert failures[0]["error_code"] == "INGESTION_VALIDATION_ERROR"

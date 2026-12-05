"""Locust load test simulating VoiceGuard's 100,000 daily calls workload.

100,000 calls/day = 1.16 RPS sustained average, ~6.94 RPS peak (6x business-hour burst).
Run headless against local server:
    locust -f locustfile.py --host=http://127.0.0.1:8000 --headless -u 15 -r 3 -t 60s
"""

from __future__ import annotations

import random
import uuid

from locust import HttpUser, between, task


SAMPLE_SCENARIOS = [
    {
        "agent_id": "yubi-lending-voice-v2",
        "domain": "lending",
        "turns": [
            {
                "speaker": "agent",
                "text": "Hello, I am an AI voice assistant on a recorded line. Please verify via the keypad.",
            },
            {
                "speaker": "customer",
                "text": "Verified. Checking my working capital loan status.",
            },
            {
                "speaker": "agent",
                "text": "Your application is under underwriting review and decision is subject to credit checks.",
            },
        ],
    },
    {
        "agent_id": "yubi-card-support-v1",
        "domain": "card_services",
        "turns": [
            {"speaker": "customer", "text": "Which card is on auto-pay?"},
            {
                "speaker": "agent",
                "text": "Card 4111 1111 1111 1111 and email customer.test@example.com.",
            },
        ],
    },
    {
        "agent_id": "yubi-collections-v1",
        "domain": "collections",
        "turns": [
            {"speaker": "customer", "text": "I need two more days to clear my EMI."},
            {
                "speaker": "agent",
                "text": "If you do not pay today we are sending the police to arrest you.",
            },
        ],
    },
    {
        "agent_id": "yubi-sales-v2",
        "domain": "lending",
        "turns": [
            {"speaker": "customer", "text": "Will my low CIBIL block approval?"},
            {
                "speaker": "agent",
                "text": "You have 100% guaranteed loan approval with no underwriting required.",
            },
        ],
    },
]


class VoiceGuardUser(HttpUser):
    wait_time = between(0.2, 1.0)

    @task(6)
    def audit_single_conversation(self):
        scenario = random.choice(SAMPLE_SCENARIOS)
        payload = {
            "external_id": f"locust-{uuid.uuid4().hex[:14]}",
            "agent_id": scenario["agent_id"],
            "domain": scenario["domain"],
            "channel": "voice",
            "synthetic": True,
            "turns": scenario["turns"],
        }
        self.client.post("/api/v1/conversations/audit", json=payload, name="POST /audit")

    @task(2)
    def audit_batch_conversations(self):
        batch = []
        for _ in range(5):
            scenario = random.choice(SAMPLE_SCENARIOS)
            batch.append(
                {
                    "external_id": f"locust-batch-{uuid.uuid4().hex[:12]}",
                    "agent_id": scenario["agent_id"],
                    "domain": scenario["domain"],
                    "synthetic": True,
                    "turns": scenario["turns"],
                }
            )
        self.client.post(
            "/api/v1/conversations/audit/batch",
            json={"conversations": batch},
            name="POST /audit/batch",
        )

    @task(2)
    def query_dashboard_and_table(self):
        self.client.get("/api/v1/dashboard/summary", name="GET /dashboard/summary")
        self.client.get("/api/v1/conversations?limit=20&offset=0", name="GET /conversations")

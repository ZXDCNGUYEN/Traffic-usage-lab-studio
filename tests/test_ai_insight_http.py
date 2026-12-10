from http.client import HTTPConnection
import json

import ai_runtime
import server

PAYLOAD = {"task": "signal", "inputs": {"demand": 950, "cross": 700, "cycle": 80, "green": 50, "weather": "dry"},
           "results": {"served": 251.5, "remaining": 23.5, "delay": 33}}


def post(httpd, body):
    connection = HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
    try:
        origin = f"http://127.0.0.1:{httpd.server_port}"
        connection.request("POST", "/api/ai/insight", body=json.dumps(body),
                           headers={"Content-Type": "application/json", "Origin": origin})
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def test_guest_gets_rule_based_checks(run_server):
    with run_server() as (httpd, _, _):
        status, data = post(httpd, PAYLOAD)
    assert status == 200
    assert data["model"] == "Nhận xét cục bộ theo quy tắc"
    assert any("Webster" in line for line in data["checks"])


def test_invalid_payload_is_rejected(run_server):
    with run_server() as (httpd, _, _):
        status, data = post(httpd, {"task": "signal", "inputs": {"demand": "x"}})
    assert status == 400
    assert "không hợp lệ" in data["error"]


def test_signed_in_user_gets_model_note_with_checks(run_server, monkeypatch):
    seen = {}

    def fake_glm(system, question, context, history):
        seen.update(system=system, question=question, context=context)
        return "• Ghi chú từ mô hình"

    monkeypatch.setattr(ai_runtime, "providers", lambda: ["GLM"])
    monkeypatch.setattr(ai_runtime, "ask_glm", fake_glm)
    with run_server(offline=False) as (httpd, accounts, _):
        monkeypatch.setattr(accounts, "current_user", lambda token: {"id": 7, "fullName": "Test", "isAdmin": False})
        status, data = post(httpd, {**PAYLOAD, "lang": "en"})
    assert status == 200
    assert data["answer"] == "• Ghi chú từ mô hình"
    assert data["checks"] and seen["context"]["checks"] == data["checks"]
    assert seen["question"].endswith("Answer in English.")
    assert "không bịa số" in seen["system"]
    assert server.insight.SYSTEM == seen["system"]

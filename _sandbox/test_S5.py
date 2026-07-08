import requests
import requests

def test_S5_create_task_priority_wrong_type(base_url):
    for bad_priority in [1.5, "high"]:
        payload = {"title": "bad priority", "priority": bad_priority}
        resp = requests.post(f"{base_url}/tasks", json=payload)
        assert resp.status_code == 422, f"priority {bad_priority!r} should be rejected: {resp.text}"
        body = resp.json()
        assert "detail" in body
        assert any("priority" in str(err.get("loc", [])) for err in body["detail"])

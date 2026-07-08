import requests
import requests

def test_S6_create_task_malformed_email(base_url):
    for bad_email in ["not-an-email", "a@b", "  test@example.com  "]:
        payload = {"title": "email test", "owner_email": bad_email}
        resp = requests.post(f"{base_url}/tasks", json=payload)
        assert resp.status_code == 422, f"email {bad_email!r} should be rejected: {resp.text}"
        body = resp.json()
        assert "detail" in body

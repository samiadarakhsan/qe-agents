import requests
import requests

def test_S7_create_task_owner_email_null_vs_omitted(base_url):
    resp_null = requests.post(f"{base_url}/tasks", json={"title": "null email", "owner_email": None})
    resp_omitted = requests.post(f"{base_url}/tasks", json={"title": "omitted email"})
    assert resp_null.status_code == 201, resp_null.text
    assert resp_omitted.status_code == 201, resp_omitted.text
    assert resp_null.json().get("owner_email") is None
    assert resp_omitted.json().get("owner_email") is None

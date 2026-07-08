import requests
import requests

def test_S9_list_tasks_default_pagination(base_url):
    resp = requests.get(f"{base_url}/tasks")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) <= 10

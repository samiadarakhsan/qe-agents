import requests
import requests

def test_S11_list_tasks_extremely_large_limit(base_url):
    resp = requests.get(f"{base_url}/tasks", params={"limit": 1000000})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert isinstance(body, list)

import requests
import requests

def test_S12_list_tasks_offset_beyond_total(base_url):
    resp = requests.get(f"{base_url}/tasks", params={"offset": 1000000})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body == []

import requests
import requests

def test_TC10_list_tasks_negative_pagination(base_url):
    resp_offset = requests.get(f"{base_url}/tasks", params={"offset": -1})
    assert resp_offset.status_code == 422, f"Expected 422 for offset=-1, got {resp_offset.status_code}: {resp_offset.text}"

    resp_limit = requests.get(f"{base_url}/tasks", params={"limit": -5})
    assert resp_limit.status_code == 422, f"Expected 422 for limit=-5, got {resp_limit.status_code}: {resp_limit.text}"

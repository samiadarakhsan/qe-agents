import requests
import requests

def test_S10_list_tasks_limit_offset_boundaries(base_url):
    resp_zero = requests.get(f"{base_url}/tasks", params={"limit": 0})
    assert resp_zero.status_code == 200, resp_zero.text
    assert resp_zero.json() == []

    resp_neg_limit = requests.get(f"{base_url}/tasks", params={"limit": -1})
    assert resp_neg_limit.status_code == 422, resp_neg_limit.text

    resp_neg_offset = requests.get(f"{base_url}/tasks", params={"offset": -1})
    assert resp_neg_offset.status_code == 422, resp_neg_offset.text

import requests
import requests

def test_S14_get_task_invalid_id_type(base_url):
    resp_str = requests.get(f"{base_url}/tasks/abc")
    assert resp_str.status_code == 422, resp_str.text
    body = resp_str.json()
    assert "detail" in body

    resp_neg = requests.get(f"{base_url}/tasks/-1")
    assert resp_neg.status_code == 404, resp_neg.text

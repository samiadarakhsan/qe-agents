import requests
import requests

def test_S8_create_task_long_description_with_html(base_url):
    long_desc = "<script>alert('xss')</script>" + ("A" * 100000)
    payload = {"title": "long desc test", "description": long_desc}
    resp = requests.post(f"{base_url}/tasks", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["description"] == long_desc

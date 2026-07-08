import requests
import requests

def test_S20_create_task_sql_injection_and_unicode_title(base_url):
    title = "'; DROP TABLE tasks; --  \U0001F600 unicode test \u6d4b\u8bd5"
    resp = requests.post(f"{base_url}/tasks", json={"title": title})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["title"] == title

    list_resp = requests.get(f"{base_url}/tasks")
    assert list_resp.status_code == 200, list_resp.text

import requests
import requests

def test_S16_complete_nonexistent_task(base_url):
    resp = requests.patch(f"{base_url}/tasks/999999999/complete")
    assert resp.status_code == 404, resp.text

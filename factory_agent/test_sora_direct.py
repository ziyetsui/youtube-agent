import requests
import yaml
import json
import urllib3
urllib3.disable_warnings()

with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)
api_key = config['api_keys']['kie_api_key']

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

url = "https://api.kie.ai/api/v1/jobs/createTask"

def test_p(model, name):
    payload = {
        "model": model,
        "input": {
            "prompt": "a beautiful forest",
            "n_frames": "10",
            "aspect_ratio": "portrait",
            "upload_method": "oss"
        }
    }
    resp = requests.post(url, headers=headers, json=payload, verify=False)
    print(f"--- {name} ({model}) ---")
    print(resp.status_code)
    try:
        print(resp.json())
    except:
        print(resp.text)

test_p("sora-2-pro", "Sora 2 Pro")
test_p("sora-2", "Sora 2")
test_p("sora-2-pro-storyboard", "Sora 2 Pro Storyboard (without images)")

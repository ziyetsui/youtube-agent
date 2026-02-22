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

def test_p(model, payload_input, name):
    payload = {
        "model": model,
        "input": payload_input
    }
    resp = requests.post(url, headers=headers, json=payload, verify=False)
    print(f"--- {name} ({model}) ---")
    print(resp.status_code)
    try:
        print(resp.json())
    except:
        print(resp.text)

test_p("sora-2-pro-storyboard", {
    "n_frames": "10",
    "aspect_ratio": "portrait",
    "upload_method": "oss",
    "shots": [
        {
            "prompt": "a beautiful forest",
            "duration": 10
        }
    ]
}, "Storyboard with only prompt in shots")

test_p("sora-video-latest", {
    "prompt": "a beautiful forest",
    "aspect_ratio": "9:16"
}, "sora-video-latest")

test_p("sora-2", {
    "prompt": "a beautiful forest",
}, "sora-2")


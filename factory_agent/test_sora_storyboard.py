import requests
import yaml
import json

with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)
api_key = config['api_keys']['kie_api_key']

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}

url = "https://api.kie.ai/api/v1/jobs/createTask"

def test_payload(name, input_data):
    payload = {
        "model": "sora-2-pro-storyboard",
        "input": input_data
    }
    print(f"\n--- Testing {name} ---")
    resp = requests.post(url, headers=headers, json=payload)
    print(resp.status_code, resp.text)

# Test 1: Add prompt and image_urls
test_payload("Normal User Doc", {
    "n_frames": "10",
    "image_urls": ["https://static.aiquickdraw.com/tools/example/1764234173157_0nmhDbXC.png"],
    "aspect_ratio": "portrait",
    "upload_method": "oss"
})

# Test 2: Add shots array
test_payload("With shots array", {
    "shots": [
        {
            "prompt": "test prompt",
            "image_urls": ["https://static.aiquickdraw.com/tools/example/1764234173157_0nmhDbXC.png"]
        }
    ],
    "n_frames": "10",
    "aspect_ratio": "portrait"
})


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

def test_payload(name, input_data):
    payload = {
        "model": "sora-2-pro-storyboard",
        "input": input_data
    }
    print(f"\n--- Testing {name} ---")
    resp = requests.post(url, headers=headers, json=payload, verify=False)
    print(resp.status_code)
    try:
        print(json.dumps(resp.json(), indent=2, ensure_ascii=False))
    except:
        print(resp.text)

test_payload("Normal User Doc", {
    "n_frames": "10",
    "image_urls": ["https://static.aiquickdraw.com/tools/example/1764234173157_0nmhDbXC.png"],
    "aspect_ratio": "portrait",
    "upload_method": "oss"
})

test_payload("With shots array 1", {
    "n_frames": "10",
    "aspect_ratio": "portrait",
    "upload_method": "oss",
    "shots": [
        {
            "prompt": "flying across a cyberpunk city",
            "image_urls": ["https://static.aiquickdraw.com/tools/example/1764234173157_0nmhDbXC.png"]
        }
    ]
})

test_payload("With shots array 2", {
    "n_frames": "10",
    "aspect_ratio": "portrait",
    "upload_method": "oss",
    "shots": [
        {
            "prompt": "flying across a cyberpunk city",
            "image_url": "https://static.aiquickdraw.com/tools/example/1764234173157_0nmhDbXC.png",
            "duration": 10
        }
    ]
})

test_payload("With shots array 3", {
    "aspect_ratio": "portrait",
    "upload_method": "oss",
    "shots": [
        {
            "prompt": "flying across a cyberpunk city",
            "image_url": "https://static.aiquickdraw.com/tools/example/1764234173157_0nmhDbXC.png"
        }
    ]
})

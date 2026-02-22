import requests
import yaml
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

payload = {
    "model": "sora-2-pro-storyboard",
    "input": {
        "n_frames": "10",
        "aspect_ratio": "portrait",
        "upload_method": "oss",
        "shots": [
            {
                "image_url": "http://tmpfiles.org/dl/25578864/1-labubu0.png",
                "prompt": "a beautiful forest",
                "duration": 10
            }
        ]
    }
}
resp = requests.post(url, headers=headers, json=payload, verify=False, timeout=30)
print(resp.status_code)
try:
    print(resp.json())
except:
    print(resp.text)

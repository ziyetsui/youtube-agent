import requests
import yaml
import json
import base64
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

def test_p():
    with open("input/1-生成 Labubu 分镜图片（0）.png", "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode('utf-8')
    data_uri = f"data:image/png;base64,{img_b64}"
    
    payload = {
        "model": "sora-2-pro-storyboard",
        "input": {
            "n_frames": "10",
            "aspect_ratio": "portrait",
            "upload_method": "oss",
            "shots": [
                {
                    "image_url": data_uri,
                    "prompt": "a test video",
                    "duration": 10
                }
            ]
        }
    }
    resp = requests.post(url, headers=headers, json=payload, verify=False)
    print(resp.status_code)
    try:
        print(resp.json())
    except:
        print(resp.text)

test_p()

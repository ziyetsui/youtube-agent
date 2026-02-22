import requests

def upload_image_tmpfiles(filepath):
    url = "https://tmpfiles.org/api/v1/upload"
    try:
        with open(filepath, 'rb') as f:
            files = {'file': f}
            response = requests.post(url, files=files, timeout=30)
            response.raise_for_status()
            data = response.json()
            if data.get('status') == 'success':
                # Convert https://tmpfiles.org/123/image.png -> https://tmpfiles.org/dl/123/image.png
                return data['data']['url'].replace('tmpfiles.org/', 'tmpfiles.org/dl/')
    except Exception as e:
        print(f"tmpfiles upload error: {e}")
    return None

def upload_image_catbox(filepath):
    url = "https://catbox.moe/user/api.php"
    try:
        with open(filepath, 'rb') as f:
            data = {'reqtype': 'fileupload', 'userhash': ''}
            files = {'fileToUpload': f}
            response = requests.post(url, data=data, files=files, timeout=30)
            response.raise_for_status()
            return response.text
    except Exception as e:
        print(f"catbox upload error: {e}")
    return None

if __name__ == "__main__":
    test_file = "input/1-生成 Labubu 分镜图片（0）.png"
    print("Test tmpfiles:")
    print(upload_image_tmpfiles(test_file))
    print("Test catbox:")
    print(upload_image_catbox(test_file))

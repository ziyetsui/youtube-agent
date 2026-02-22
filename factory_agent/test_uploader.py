import requests

def upload_image(filepath):
    url = "https://tmpfiles.org/api/v1/upload"
    with open(filepath, 'rb') as f:
        files = {'file': f}
        response = requests.post(url, files=files)
        response.raise_for_status()
        data = response.json()
        print(data)
        # the url requires replacing /api/v1/upload with a direct link maybe?
        if data.get('status') == 'success':
            url_str = data['data']['url']
            # e.g., https://tmpfiles.org/12345/image.png
            # direct link is https://tmpfiles.org/dl/12345/image.png
            dl_url = url_str.replace('tmpfiles.org/', 'tmpfiles.org/dl/')
            print(f"Direct link: {dl_url}")
            return dl_url

upload_image("input/1-生成 Labubu 分镜图片（0）.png")

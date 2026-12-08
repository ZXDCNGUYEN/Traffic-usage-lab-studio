"""Download pinned analysis assets once for local offline camera use."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import urlopen

WEB = Path(__file__).resolve().parent / "web"
VENDOR = WEB / "vendor"
MODELS = WEB / "models"
SCRIPTS = {
    "tf.min.js": "https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.22.0/dist/tf.min.js",
    "coco-ssd.min.js": "https://cdn.jsdelivr.net/npm/@tensorflow-models/coco-ssd@2.2.2/dist/coco-ssd.min.js",
    "teachablemachine-image.min.js": "https://cdn.jsdelivr.net/npm/@teachablemachine/image@0.8.5/dist/teachablemachine-image.min.js",
}


def download(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(url,timeout=60) as response:
        data = response.read(100 * 1024 * 1024 + 1)
    if len(data) > 100 * 1024 * 1024:
        raise ValueError("Tệp tải về vượt kích thước.")
    pending = path.with_suffix(path.suffix + ".part")
    pending.write_bytes(data)
    pending.replace(path)
    return data


def save_model(root_url, directory, metadata=False):
    data = download(root_url + "model.json", directory / "model.json")
    manifest = json.loads(data)["weightsManifest"]
    for group in manifest:
        for name in group["paths"]:
            if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*",name):
                raise ValueError("Tên tệp trọng số không hợp lệ.")
            download(root_url + name, directory / name)
    if metadata:
        download(root_url + "metadata.json", directory / "metadata.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teachable", action="append", default=[], metavar="URL")
    args = parser.parse_args()
    model_ids = []
    for value in args.teachable:
        url = urlsplit(value)
        match = re.fullmatch(r"/models/([A-Za-z0-9_-]+)/?",url.path)
        if url.scheme != "https" or url.netloc != "teachablemachine.withgoogle.com" or not match or url.query or url.fragment:
            parser.error("Cần link Teachable Machine dạng https://teachablemachine.withgoogle.com/models/MODEL_ID/.")
        model_ids.append(match[1])
    for name,url in SCRIPTS.items():
        download(url, VENDOR / name)
    save_model("https://storage.googleapis.com/tfjs-models/savedmodel/ssdlite_mobilenet_v2/", MODELS / "coco-ssd")
    (VENDOR / "offline-assets.json").write_text('{"ready":true}',encoding="utf-8")
    for model_id in model_ids:
        save_model(f"https://teachablemachine.withgoogle.com/models/{model_id}/", MODELS / "teachable" / model_id, metadata=True)
        print(f"Duong dan model offline: /models/teachable/{model_id}/")
    print("Da tai bo nhan dien offline.")


if __name__ == "__main__":
    main()

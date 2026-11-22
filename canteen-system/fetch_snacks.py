import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from PIL import Image, ImageOps

assets = Path(__file__).resolve().parent / "web" / "assets"
entries = json.loads((assets / "snack-candidates.json").read_text(encoding="utf-8"))

def download(entry):
    for candidate in entry["candidates"]:
        try:
            request = Request(candidate["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(request, timeout=15) as response:
                data = response.read(15000000)
            with Image.open(BytesIO(data)) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((1000, 1000))
                image.save(assets / entry["file"], quality=86)
            return {**entry, "source": candidate["source"], "url": candidate["url"]}
        except Exception:
            continue
    return {**entry, "error": "No working image"}

if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(download, entries))
    (assets / "snack-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for result in results:
        print(result["file"], result.get("error", "OK"))

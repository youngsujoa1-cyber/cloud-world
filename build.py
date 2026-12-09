"""전 세계 저해상도 구름 '한 벌'을 만들어 GitHub Pages에 올리는 생성기.

앱은 manifest.json 을 먼저 받아 위성별 세계 이미지(1024px) 한 장씩만 받으면
켜자마자 전 세계 구름을 보여 줄 수 있다. 배율이 높아지면 지금처럼 NASA에서
세부 타일을 받아 덧그린다.

자료
  · NASA GIBS  히마와리·GOES-East·GOES-West 적외선(Band13) 10분
  · EUMETSAT   메테오샷 적외선(1시간 이상 지연, EUMETView 무료 배포본) — 유럽·아프리카

출력(out/)
  manifest.json
  world/himawari.webp, goes_east.webp, goes_west.webp, msg.webp  (z=2, 1024px)
  world/all.webp                                                (겹쳐 본 미리보기)
"""
import io
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

UA = {"User-Agent": "CloudWeatherRadar/1.5"}
GIBS = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best"
GIBS_LAYERS = {
    "himawari": "Himawari_AHI_Band13_Clean_Infrared",
    "goes_east": "GOES-East_ABI_Band13_Clean_Infrared",
    "goes_west": "GOES-West_ABI_Band13_Clean_Infrared",
}
EUM = "https://view.eumetsat.int/geoserver/ows"
EUM_LAYER = "msg_fes:ir108"
WORLD = 20037508.342789244
Z = 2
N = 1 << Z
OUT = os.environ.get("OUT_DIR", "out")


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def gibs_url(layer, stamp, z, x, y):
    return f"{GIBS}/{layer}/default/{stamp}/GoogleMapsCompatible_Level6/{z}/{y}/{x}.png"


def eum_url(z, x, y):
    n = 1 << z
    size = 2 * WORLD / n
    minx = -WORLD + x * size
    maxy = WORLD - y * size
    bbox = f"{minx:.1f},{maxy - size:.1f},{minx + size:.1f},{maxy:.1f}"
    return (f"{EUM}?service=WMS&version=1.3.0&request=GetMap&layers={EUM_LAYER}"
            f"&styles=&format=image/png&crs=EPSG:3857&bbox={bbox}"
            f"&width=256&height=256&transparent=true")


def stamp_of(ms):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ms // 1000))


def has_alpha(data):
    try:
        im = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        return False
    return im.getchannel("A").getextrema()[1] > 8


def latest_stamp(layer, now_ms, steps=18):
    """10분 간격으로 거슬러 올라가며 실제 자료가 있는 가장 최근 시각을 찾는다."""
    base = now_ms - (now_ms % 600_000)
    probe = (2, 3 if layer.startswith("Himawari") else 1, 1)
    for i in range(steps):
        stamp = stamp_of(base - i * 600_000)
        try:
            if has_alpha(fetch(gibs_url(layer, stamp, *probe))):
                return base - i * 600_000
        except Exception:
            continue
    return None


def stitch(get_bytes):
    """타일 16장을 1024×1024 한 장으로 잇는다. 받은 칸만 얹는다."""
    canvas = Image.new("RGBA", (256 * N, 256 * N), (0, 0, 0, 0))

    def work(xy):
        x, y = xy
        try:
            im = Image.open(io.BytesIO(get_bytes(x, y))).convert("RGBA")
            return (x, y), im.resize((256, 256))
        except Exception:
            return (x, y), None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for (x, y), im in ex.map(work, [(x, y) for y in range(N) for x in range(N)]):
            if im is not None:
                canvas.alpha_composite(im, (x * 256, y * 256))
    return canvas


def main():
    os.makedirs(f"{OUT}/world", exist_ok=True)
    now_ms = int(time.time() * 1000)
    sources = {}
    images = {}

    for name, layer in GIBS_LAYERS.items():
        ms = latest_stamp(layer, now_ms)
        if ms is None:
            print(f"{name}: 자료 없음 — 건너뜀")
            continue
        stamp = stamp_of(ms)
        images[name] = stitch(lambda x, y: fetch(gibs_url(layer, stamp, Z, x, y)))
        sources[name] = {
            "layer": layer,
            "time": stamp,
            "attribution": "NASA GIBS / JMA / NOAA",
            "file": f"world/{name}.webp",
        }
        print(f"{name} {stamp} 완료")

    try:
        msg = stitch(lambda x, y: fetch(eum_url(Z, x, y)))
        if msg.getchannel("A").getextrema()[1] > 8:
            images["msg"] = msg
            sources["msg"] = {
                "layer": EUM_LAYER,
                "time": stamp_of(now_ms),
                "attribution": "Contains modified EUMETSAT Meteosat data "
                               f"{time.strftime('%Y')}, CC BY 4.0",
                "file": "world/msg.webp",
            }
            print("msg 완료")
        else:
            print("msg: 비어 있음 — 건너뜀")
    except Exception as e:
        print("msg 실패", e)

    if not images:
        sys.exit("자료를 하나도 받지 못했습니다")

    for name, im in images.items():
        im.save(f"{OUT}/world/{name}.webp", quality=85, method=6)

    # 겹쳐 본 미리보기(앱은 위성별로 받아 각자 팔레트로 그린다)
    order = [n for n in ("msg", "himawari", "goes_east", "goes_west") if n in images]
    preview = None
    for i, name in enumerate(order):
        if preview is None:
            preview = images[name].copy()
        else:
            preview.alpha_composite(images[name])
    if preview is not None:
        preview.save(f"{OUT}/world/all.webp", quality=85, method=6)

    manifest = {
        "generated": stamp_of(now_ms),
        "zoom": Z,
        "tile_size": 256,
        "sources": sources,
        "preview": "world/all.webp" if preview is not None else None,
    }
    with open(f"{OUT}/manifest.json", "w") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("manifest ok", manifest["generated"])


if __name__ == "__main__":
    main()

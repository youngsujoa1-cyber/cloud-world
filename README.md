# cloud-world

`구름 날씨 레이더` 앱이 켜자마자 전 세계 구름을 보여 줄 수 있도록, 저해상도 세계 구름
한 벌을 10분마다 만들어 GitHub Pages로 내보내는 저장소입니다.

- `build.py` — NASA GIBS(히마와리·GOES-East·GOES-West 적외선)와 EUMETSAT 메테오샷
  적외선을 받아 위성별 1024px 세계 이미지(WebP)로 잇습니다.
- `.github/workflows/world.yml` — 10분마다 생성해 Pages에 배포합니다.
- 결과: `https://youngsujoa1-cyber.github.io/cloud-world/manifest.json`

## 자료 출처

- NASA GIBS (Himawari AHI, GOES ABI Band13) — NASA Open Data
- Contains modified EUMETSAT Meteosat data, CC BY 4.0

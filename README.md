# ASCII Christmas Tree · Live Code Art + Immich

Spalvota 3D procedūrinė ASCII Kalėdų eglutės animacija (`leo.code.art` stiliumi), kuri **gyvai piešiama matematiškai Python + NumPy kodu** — per visą ekraną arba 24-bit spalvotame terminale — su galimybe vienu paspaudimu užfiksuoti nuotrauką / sklandžią MP4 kilpą ir įkelti tiesiai į **Immich**.

Eglutė turi vieną spalvų derinį su žaliais spygliais, auksiniu šerkšnu ir spalvotais žaisliukais. Svetainėje (`web-splash/index.html`) palinkėjimą galima perskaityti bakstelėjus burbulą. Bakstelėjus šalia, jis užsidaro.

## Failai
- `christmas_tree.py` — 3D procedūrinis eglutės variklis (sukamasis 3D eglės sluoksniavimas su apšvietimu, dviguba spiralinė švieselių girlianda, žaisliukai, švytinti viršūnės žvaigždė, naktinis dangus su šiaurės pašvaiste, horizonto švieselės, mirguliuojantis sniego atspindys ir 3 sluoksnių krintantis sniegas).
- `renderer.py` — greitas NumPy simbolių atlaso atvaizdavimas (50+ FPS su subtiliu *bloom* švytėjimu) ir 24-bit ANSI TrueColor terminalo režimas.
- `immich_uploader.py` — įkėlimas į Immich per `POST /api/assets` (su pasirinktiniu pridėjimu į albumą).
- `main.py` — gyvas interaktyvus langas, terminalo režimas ir CLI eksportas.

## Paleidimas

### 1. Gyva animacija lange (rekomenduojama)
```powershell
cd C:\Users\zida\Desktop\ascii-code-art-immich
python main.py
```
Arba iš karto per visą ekraną:
```powershell
python main.py --fullscreen
```

**Valdymas gyvame lange:**
- `F` — pilnas ekranas / langas
- `Space` — pauzė / tęsti
- `S` — išsaugoti PNG nuotrauką į `output/`
- `R` — įrašyti 16 s sklandžią MP4 kilpą į `output/`
- `U` — užfiksuoti PNG ir iškart įkelti į **Immich**
- `V` — įrašyti MP4 kilpą ir iškart įkelti į **Immich**
- `Q` arba `Esc` — uždaryti

### 2. Gyva animacija tiesiog terminale (24-bit TrueColor)
```powershell
python main.py --terminal
```

### 3. Immich prijungimas
1. Nukopijuokite `.env.example` į `.env` ir įrašykite `IMMICH_URL` bei `IMMICH_API_KEY` (raktą sukursite Immich → *Account Settings* → *API Keys*).
2. Patikrinkite ryšį:
```powershell
python main.py --test-immich
```
3. Įkėlimas iš komandinės eilutės (nebūtina atidaryti lango):
```powershell
# Vienas PNG kadras į Immich:
python main.py --snapshot --upload

# 16 s sklandi 1080x1920 MP4 kilpa į Immich:
python main.py --record --upload
```

# Yerel Web Uygulaması (`uygulama/`)

Bu modül, Anket Tarama projesinin **#75 (1/2)** yerel web uygulaması çekirdeğini ve **#76 (2/2)** eklenti sözleşmesini içerir:

- **Backend (`uygulama/api/`):** Yalnızca `127.0.0.1` üzerinde çalışan `FastAPI + Uvicorn` sunucusu. Mevcut `prototip/sozlesme/`, `prototip/birlesik/` (`sozlesme_form_oku`, `disa_aktar`) ve `prototip/inceleme/` (`IncelemeDeposu`) modüllerini doğrudan çağırır.
- **Frontend (`uygulama/web/`):** Çevrimdışı çalışan (`http/https` haricî CDN yok) `React + TypeScript + Vite + Tailwind CSS` arayüzü.
- **Gizlilik (#19):** Sunucu yalnızca loopback (`127.0.0.1`, `localhost`, `::1`) arayüzünü ve `TrustedHostMiddleware` üzerinden yalnızca bu `Host` başlıklarını kabul eder. Tarama oturumları bulut eşitlemesinden (OneDrive/iCloud) kaçınmak için depo dışında yerel uygulama verisi klasöründe (Windows: `%LOCALAPPDATA%\anket-tarama\oturumlar`, macOS: `~/Library/Application Support/anket-tarama/oturumlar`; `--oturum-klasoru` ile değiştirilebilir) tutulur ve kurum dışına gönderilmez.

## Gereksinimler

- **Python 3.12+** (depo kökündeki `requirements.txt`)
- **Node.js 20+** ve **npm**

---

## Kurulum ve Çalıştırma (Windows — PowerShell)

```powershell
# 1. Python sanal ortamı ve bağımlılıklar
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Frontend bağımlılıkları ve üretim derlemesi
cd uygulama\web
npm install
npm run build
cd ..\..

# 3. Tek sunucu ile yerel çalıştırma (http://127.0.0.1:8000)
.\.venv\Scripts\python.exe -m uygulama.api.sunucu
```

Geliştirme modunda (hot reload) iki ayrı terminal açabilirsiniz:

```powershell
# Terminal 1 (API: 127.0.0.1:8000)
.\.venv\Scripts\python.exe -m uygulama.api.sunucu

# Terminal 2 (Vite: http://127.0.0.1:5173 -> /api proxy)
cd uygulama\web
npm run dev
```

---

## Kurulum ve Çalıştırma (macOS — Terminal)

```bash
# 1. Python sanal ortamı ve bağımlılıklar
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt

# 2. Frontend bağımlılıkları ve üretim derlemesi
cd uygulama/web
npm install
npm run build
cd ../..

# 3. Tek sunucu ile yerel çalıştırma (http://127.0.0.1:8000)
./.venv/bin/python -m uygulama.api.sunucu
```

Geliştirme modunda:

```bash
# Terminal 1
./.venv/bin/python -m uygulama.api.sunucu

# Terminal 2
cd uygulama/web && npm run dev
```

---

## #76 Eklenti ve API Sözleşmesi

- **`GET /api/saglik`:** Sunucu durumu ve kayıtlı eklentiler (`sablon-studyosu`, `okuma-onizleme`).
- **`GET /api/sablonlar`:** Depodaki yerleşik `geometri.json` + boş şablon PDF çiftleri (`aday-v1`, `turler-ornek-v1`).
- **`POST /api/oturumlar/oku` & `DELETE /api/oturumlar/{id}`:** PDF + sözleşme yükleyip `sozlesme_form_oku` ve `disa_aktar` çalıştırır (varsayılan `sayfa_gruplamasi=None`); yerel oturumu diskten siler.
- **`GET /api/oturumlar/{id}/kuyruk` & `POST /api/oturumlar/{id}/karar`:** İnceleme kuyruğu ve `IncelemeDeposu.karar_kaydet`.
- **`GET /api/oturumlar/{id}/sonuclar` & `GET /api/oturumlar/{id}/indir/{dosya}`:** `Katman B` tablosu ve `katman_a.csv`, `katman_b.csv`, `katman_a.jsonl`, `inceleme_kuyrugu.csv` indirme.
- **Frontend Sekme Kaydı:** `uygulama/web/src/eklentiler.ts` (`ANA_SEKMELER`) ve `App.tsx` içindeki sekme panelleri #76 bileşenlerini doğrudan bağlamak için hazırdır.

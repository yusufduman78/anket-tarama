import { Lock, ScanText } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  type IncelemeOzeti,
  type OturumMeta,
  oturumlariGetir,
  oturumSil,
  type SablonBilgisi,
  sablonlariGetir,
} from "./api";
import { IncelemeEkrani } from "./components/IncelemeEkrani";
import { OkumaOnizleme } from "./components/OkumaOnizleme";
import { SablonStudyosu } from "./components/SablonStudyosu";
import { SonuclarEkrani } from "./components/SonuclarEkrani";
import { YuklemeEkrani } from "./components/YuklemeEkrani";
import { ANA_SEKMELER, type AnaSekmeId } from "./eklentiler";

export default function App() {
  const [aktifSekme, setAktifSekme] = useState<AnaSekmeId>("yukle");
  const [sablonlar, setSablonlar] = useState<SablonBilgisi[]>([]);
  const [oturumlar, setOturumlar] = useState<OturumMeta[]>([]);
  const [aktifOturumId, setAktifOturumId] = useState<string | null>(null);
  const [baglantiHatasi, setBaglantiHatasi] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([sablonlariGetir(), oturumlariGetir()])
      .then(([sab, otr]) => {
        setSablonlar(sab.sablonlar);
        setOturumlar(otr.oturumlar);
        if (otr.oturumlar.length > 0) {
          setAktifOturumId((onceki) => onceki ?? otr.oturumlar[0].oturum_id);
        }
      })
      .catch((err) => {
        setBaglantiHatasi(
          err instanceof Error
            ? `Yerel FastAPI sunucusuna erişilemedi: ${err.message}`
            : "Yerel FastAPI sunucusuna erişilemedi.",
        );
      });
  }, []);

  const handleOturumSec = useCallback((oturumId: string) => {
    setAktifOturumId(oturumId);
    setAktifSekme("inceleme");
  }, []);

  const handleYeniOturum = useCallback((oturum: OturumMeta) => {
    setOturumlar((onceki) => [oturum, ...onceki]);
    setAktifOturumId(oturum.oturum_id);
    setAktifSekme(oturum.ozet && oturum.ozet.bekleyen > 0 ? "inceleme" : "sonuclar");
  }, []);

  const handleOzetGuncellendi = useCallback(
    (ozet: IncelemeOzeti) => {
      if (!aktifOturumId) return;
      setOturumlar((onceki) =>
        onceki.map((o) => (o.oturum_id === aktifOturumId ? { ...o, ozet } : o)),
      );
    },
    [aktifOturumId],
  );

  const handleYenidenOkundu = useCallback((eskiOturumId: string, yeni: OturumMeta) => {
    setOturumlar((onceki) => [yeni, ...onceki.filter((o) => o.oturum_id !== eskiOturumId)]);
    setAktifOturumId(yeni.oturum_id);
  }, []);

  const handleSablonKaydedildi = useCallback(() => {
    sablonlariGetir()
      .then((sab) => setSablonlar(sab.sablonlar))
      .catch(() => setBaglantiHatasi("Kaydedilen form listeye alınamadı; sayfayı yenileyin."));
  }, []);

  const handleOturumSil = useCallback(
    async (oturumId: string) => {
      try {
        await oturumSil(oturumId);
        setOturumlar((onceki) => {
          const kalan = onceki.filter((o) => o.oturum_id !== oturumId);
          setAktifOturumId((mevcut) =>
            mevcut === oturumId ? (kalan[0]?.oturum_id ?? null) : mevcut,
          );
          return kalan;
        });
      } catch (err) {
        setBaglantiHatasi(
          err instanceof Error ? `Oturum silinemedi: ${err.message}` : "Oturum silinemedi.",
        );
      }
    },
    [],
  );

  const aktifOturum = oturumlar.find((o) => o.oturum_id === aktifOturumId) ?? null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-700 text-white">
              <ScanText className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-900 sm:text-lg">
                Anket Tarama
              </h1>
              <p className="text-xs text-slate-500">
                Yerel Sözleşmeli Okuma, İnsan İncelemesi (HITL) ve Katman A/B Dışa Aktarım
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {aktifOturum && (
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <span>Aktif Oturum:</span>
                <select
                  aria-label="Aktif oturum"
                  value={aktifOturum.oturum_id}
                  onChange={(e) => setAktifOturumId(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800"
                >
                  {oturumlar.map((o) => (
                    <option key={o.oturum_id} value={o.oturum_id}>
                      {o.form_id} ({o.oturum_id})
                    </option>
                  ))}
                </select>
              </label>
            )}

            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              127.0.0.1 · Çevrimdışı
            </span>
          </div>
        </div>

        <nav className="mx-auto max-w-7xl px-4 sm:px-6" aria-label="Ana uygulama sekmeleri">
          <div role="tablist" aria-label="Çalışma ekranları" className="flex gap-1 overflow-x-auto">
            {ANA_SEKMELER.map((sekme) => {
              const secili = aktifSekme === sekme.id;
              return (
                <button
                  key={sekme.id}
                  id={`tab-${sekme.id}`}
                  type="button"
                  role="tab"
                  aria-selected={secili}
                  onClick={() => setAktifSekme(sekme.id)}
                  className={`tab-indicator shrink-0 whitespace-nowrap px-4 py-3 text-sm font-medium transition ${
                    secili ? "text-teal-800" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <span>{sekme.etiket}</span>
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {baglantiHatasi && (
          <div role="alert" className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {baglantiHatasi}
          </div>
        )}

        {aktifSekme === "yukle" && (
          <div role="tabpanel" aria-labelledby="tab-yukle">
            <YuklemeEkrani
              sablonlar={sablonlar}
              oturumlar={oturumlar}
              aktifOturumId={aktifOturumId}
              onOturumSec={handleOturumSec}
              onYeniOturum={handleYeniOturum}
              onOturumSil={handleOturumSil}
            />
          </div>
        )}

        {aktifSekme === "inceleme" && (
          <div role="tabpanel" aria-labelledby="tab-inceleme">
            <IncelemeEkrani
              oturumId={aktifOturumId}
              onOzetGuncellendi={handleOzetGuncellendi}
              onSonuclaraGit={() => setAktifSekme("sonuclar")}
              onYenidenOkundu={handleYenidenOkundu}
              onSayfalaraBak={() => setAktifSekme("okuma-onizleme")}
            />
          </div>
        )}

        {aktifSekme === "sonuclar" && (
          <div role="tabpanel" aria-labelledby="tab-sonuclar">
            <SonuclarEkrani oturumId={aktifOturumId} />
          </div>
        )}

        {aktifSekme === "sablon-studyosu" && (
          <div role="tabpanel" aria-labelledby="tab-sablon-studyosu">
            <SablonStudyosu onSablonKaydedildi={handleSablonKaydedildi} />
          </div>
        )}

        {aktifSekme === "okuma-onizleme" && (
          <div role="tabpanel" aria-labelledby="tab-okuma-onizleme">
            <OkumaOnizleme
              oturumId={aktifOturumId}
              onIncelemeyeGit={() => setAktifSekme("inceleme")}
              onYenidenOkundu={handleYenidenOkundu}
            />
          </div>
        )}
      </main>
    </div>
  );
}

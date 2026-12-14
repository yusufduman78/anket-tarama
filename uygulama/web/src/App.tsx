import { Settings, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  type IncelemeOzeti,
  okumaBitmedi,
  okumaDurumuGetir,
  oturumEtiketi,
  type OturumMeta,
  oturumlariGetir,
  oturumSil,
  type SablonBilgisi,
  sablonlariGetir,
} from "./api";
import { AyarlarEkrani } from "./components/AyarlarEkrani";
import { Logo } from "./components/Logo";
import { BaskiEkrani } from "./components/BaskiEkrani";
import { IncelemeEkrani } from "./components/IncelemeEkrani";
import { OkumaBekleniyor } from "./components/OkumaBekleniyor";
import { OkumaOnizleme } from "./components/OkumaOnizleme";
import { SablonStudyosu } from "./components/SablonStudyosu";
import { SonuclarEkrani } from "./components/SonuclarEkrani";
import { YuklemeEkrani } from "./components/YuklemeEkrani";
import { Alert, AlertDescription } from "./components/ui/alert";
import { Toaster } from "./components/ui/sonner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { TooltipProvider } from "./components/ui/tooltip";
import { ANA_SEKMELER, type AnaSekmeId } from "./eklentiler";
import { useTema } from "./lib/tema";

const tarihBicimi = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export default function App() {
  const [aktifSekme, setAktifSekme] = useState<AnaSekmeId>("yukle");
  const [sablonlar, setSablonlar] = useState<SablonBilgisi[]>([]);
  const [oturumlar, setOturumlar] = useState<OturumMeta[]>([]);
  const [aktifOturumId, setAktifOturumId] = useState<string | null>(null);
  const [baglantiHatasi, setBaglantiHatasi] = useState<string | null>(null);
  const { koyu } = useTema();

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
    // Okuma arka planda sürüyorsa yükleme ekranında ilerleme gösterilir; bitince aşağıdaki izleyici geçirir.
    if (!okumaBitmedi(oturum)) {
      setAktifSekme(oturum.ozet && oturum.ozet.bekleyen > 0 ? "inceleme" : "sonuclar");
    }
  }, []);

  // #106: arka planda okunan oturumların durumunu saniyede bir sorgula.
  const sekmeRef = useRef(aktifSekme);
  const aktifIdRef = useRef(aktifOturumId);
  useEffect(() => {
    sekmeRef.current = aktifSekme;
    aktifIdRef.current = aktifOturumId;
  }, [aktifSekme, aktifOturumId]);
  const okunanIdler = oturumlar
    .filter((o) => o.okuma_durumu === "okunuyor")
    .map((o) => o.oturum_id)
    .join(",");
  useEffect(() => {
    if (!okunanIdler) return;
    let iptal = false;
    let zamanlayici: number | undefined;
    const sorgula = async () => {
      for (const id of okunanIdler.split(",")) {
        try {
          const d = await okumaDurumuGetir(id);
          if (iptal) return;
          const yeni: OturumMeta = { ...d.oturum, ozet: d.ozet ?? undefined };
          setOturumlar((onceki) => onceki.map((o) => (o.oturum_id === id ? yeni : o)));
          if (d.oturum.okuma_durumu === "tamam") {
            const bekleyen = d.ozet?.bekleyen ?? 0;
            const hatali = d.oturum.hatali_form_sayisi ?? 0;
            const aciklama = bekleyen > 0 ? `${bekleyen} alan inceleme bekliyor.` : "İnceleme bekleyen alan yok.";
            if (d.oturum.el_yazisi_motor_notu) {
              toast.warning("El yazısı motorsuz okundu", { description: d.oturum.el_yazisi_motor_notu, duration: 12000 });
            }
            if (hatali > 0) {
              toast.warning(`${oturumEtiketi(d.oturum)} okundu; ${hatali} form okunamadı`, {
                description: `${aciklama} Okunamayan formlar Sonuçlar ekranında listelenir.`,
              });
            } else {
              toast.success(`${oturumEtiketi(d.oturum)} okundu`, { description: aciklama });
            }
            if (aktifIdRef.current === id && sekmeRef.current === "yukle") {
              setAktifSekme(bekleyen > 0 ? "inceleme" : "sonuclar");
            }
          } else if (d.oturum.okuma_durumu !== "okunuyor") {
            toast.error(`${oturumEtiketi(d.oturum)} okunamadı`, { description: d.oturum.okuma_hatasi ?? undefined });
          }
        } catch {
          // Bağlantı kısa süre kopabilir; bir sonraki turda yeniden denenir.
        }
      }
      if (!iptal) zamanlayici = window.setTimeout(sorgula, 1000);
    };
    zamanlayici = window.setTimeout(sorgula, 500);
    return () => {
      iptal = true;
      window.clearTimeout(zamanlayici);
    };
  }, [okunanIdler]);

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
      .catch(() => toast.error("Kaydedilen form listeye alınamadı; sayfayı yenileyin."));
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
        toast.success("Oturum silindi.");
      } catch (err) {
        toast.error(err instanceof Error ? `Oturum silinemedi: ${err.message}` : "Oturum silinemedi.");
      }
    },
    [],
  );

  const aktifOturum = oturumlar.find((o) => o.oturum_id === aktifOturumId) ?? null;
  const okumaBekleniyor = aktifOturum !== null && okumaBitmedi(aktifOturum);
  const bekletme = okumaBekleniyor ? (
    <OkumaBekleniyor oturum={aktifOturum} onYuklemeyeDon={() => setAktifSekme("yukle")} />
  ) : null;

  return (
    <TooltipProvider>
      <div className="min-h-screen bg-background text-foreground">
        <Tabs
          value={aktifSekme}
          onValueChange={(deger) => setAktifSekme(deger as AnaSekmeId)}
          className="gap-0"
        >
          <header className="bg-bant text-bant-yazi">
            <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
              <div className="flex items-center gap-3">
                {/* key: sekme değişince yeniden takılır, tarama ışığı bir kez geçer */}
                <div className="rounded-xl bg-white p-1 shadow-sm">
                  <Logo key={aktifSekme} tekGecis className="size-9" />
                </div>
                <h1 className="text-base font-bold tracking-tight sm:text-lg">Anket Tarama</h1>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                {aktifOturum && (
                  <label className="flex items-center gap-2 text-xs text-bant-soluk">
                    <span>Tarama:</span>
                    <select
                      aria-label="Aktif oturum"
                      value={aktifOturum.oturum_id}
                      onChange={(e) => setAktifOturumId(e.target.value)}
                      className="h-8 rounded-md border border-white/25 bg-white/10 px-2.5 text-xs font-medium text-bant-yazi outline-none focus-visible:ring-[3px] focus-visible:ring-white/40 [&>option]:text-foreground"
                    >
                      {oturumlar.map((o) => (
                        <option key={o.oturum_id} value={o.oturum_id}>
                          {oturumEtiketi(o)} · {tarihBicimi.format(new Date(o.olusturma_zamani_utc))}
                        </option>
                      ))}
                    </select>
                  </label>
                )}

                <button
                  type="button"
                  onClick={() => setAktifSekme("ayarlar")}
                  aria-pressed={aktifSekme === "ayarlar"}
                  className="inline-flex h-8 items-center gap-1.5 rounded-md border border-white/25 bg-white/10 px-2.5 text-xs font-medium text-bant-yazi outline-none hover:bg-white/20 focus-visible:ring-[3px] focus-visible:ring-white/40 aria-pressed:bg-white/25"
                >
                  <Settings className="size-4" aria-hidden="true" />
                  Ayarlar
                </button>
              </div>
            </div>

            <nav className="mx-auto max-w-7xl px-4 sm:px-6" aria-label="Ana uygulama sekmeleri">
              <TabsList aria-label="Çalışma ekranları" className="flex overflow-x-auto text-bant-soluk">
                {ANA_SEKMELER.map((sekme) => (
                  <TabsTrigger
                    key={sekme.id}
                    value={sekme.id}
                    className="hover:text-bant-yazi focus-visible:ring-white/40 data-[state=active]:text-bant-yazi data-[state=active]:after:bg-vurgu"
                  >
                    {sekme.etiket}
                  </TabsTrigger>
                ))}
              </TabsList>
            </nav>
          </header>

          <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6">
            {baglantiHatasi && (
              <Alert variant="destructive" className="mb-6">
                <TriangleAlert aria-hidden="true" />
                <AlertDescription>{baglantiHatasi}</AlertDescription>
              </Alert>
            )}

            <TabsContent value="yukle">
              <YuklemeEkrani
                oturumlar={oturumlar}
                aktifOturumId={aktifOturumId}
                onOturumSec={handleOturumSec}
                onYeniOturum={handleYeniOturum}
                onOturumSil={handleOturumSil}
              />
            </TabsContent>

            <TabsContent value="inceleme">
              {bekletme ?? <IncelemeEkrani
                oturumId={aktifOturumId}
                onOzetGuncellendi={handleOzetGuncellendi}
                onSonuclaraGit={() => setAktifSekme("sonuclar")}
                onYenidenOkundu={handleYenidenOkundu}
                onSayfalaraBak={() => setAktifSekme("okuma-onizleme")}
              />}
            </TabsContent>

            <TabsContent value="sonuclar">
              {bekletme ?? (
                <SonuclarEkrani oturumId={aktifOturumId} onIncelemeyeGit={() => setAktifSekme("inceleme")} />
              )}
            </TabsContent>

            <TabsContent value="sablon-studyosu">
              <SablonStudyosu onSablonKaydedildi={handleSablonKaydedildi} />
            </TabsContent>

            <TabsContent value="form-bas">
              <BaskiEkrani sablonlar={sablonlar} />
            </TabsContent>

            <TabsContent value="okuma-onizleme">
              {bekletme ?? <OkumaOnizleme
                oturumId={aktifOturumId}
                onIncelemeyeGit={() => setAktifSekme("inceleme")}
                onYenidenOkundu={handleYenidenOkundu}
              />}
            </TabsContent>

            <TabsContent value="ayarlar">
              <AyarlarEkrani />
            </TabsContent>
          </main>
        </Tabs>

        <Toaster koyu={koyu} />
      </div>
    </TooltipProvider>
  );
}

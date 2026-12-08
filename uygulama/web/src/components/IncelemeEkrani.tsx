import { CheckCircle2, RefreshCw, Undo2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import {
  type IncelemeOzeti,
  kararGeriAl,
  kararGonder,
  kuyrukGetir,
  type KuyrukKarti,
  onizlemeGetir,
  type OnizlemeVerisi,
  type OturumMeta,
} from "../api";
import { AlanListesi, kartAnahtari, ONCELIK_ETIKETLERI } from "./inceleme/AlanListesi";
import { KararPaneli } from "./inceleme/KararPaneli";
import { KirpimGorunumu } from "./inceleme/KirpimGorunumu";
import { FormOkunmadi } from "./FormOkunmadi";
import { Alert, AlertDescription } from "./ui/alert";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Label } from "./ui/label";

interface Props {
  oturumId: string | null;
  onOzetGuncellendi: (ozet: IncelemeOzeti) => void;
  onSonuclaraGit: () => void;
  onYenidenOkundu: (eskiOturumId: string, yeni: OturumMeta) => void;
  onSayfalaraBak: () => void;
}

const SECENEKLI_TURLER = new Set(["olcek", "tek_secim", "evet_hayir", "coklu_secim"]);
const COKLU_TURLER = new Set(["coklu_secim"]);
const ISLEM_ADLARI: Record<string, string> = {
  onayla: "onaylandı",
  duzelt: "kaydedildi",
  bos: "boş olarak kaydedildi",
  okunaksiz: "okunaksız olarak kaydedildi",
  goruntu_eksik: "görüntü eksik olarak kaydedildi",
};

type Karar = Pick<KuyrukKarti, "form_id" | "alan_kodu">;

function suz(kartlar: KuyrukKarti[], oncelik: number | null, gerekce: string | null, form: string | null = null) {
  return kartlar.filter(
    (k) =>
      (form === null || k.form_id === form) &&
      (oncelik === null || k.oncelik === oncelik) &&
      (gerekce === null || (k.inceleme_gerekcesi ?? "") === gerekce),
  );
}

export function IncelemeEkrani({
  oturumId,
  onOzetGuncellendi,
  onSonuclaraGit,
  onYenidenOkundu,
  onSayfalaraBak,
}: Props) {
  const [operator, setOperator] = useState<string>("yerel_operator");
  const [kuyruk, setKuyruk] = useState<KuyrukKarti[]>([]);
  const [ozet, setOzet] = useState<IncelemeOzeti | null>(null);
  const [oncelikFiltre, setOncelikFiltre] = useState<number | null>(null);
  const [gerekceFiltre, setGerekceFiltre] = useState<string | null>(null);
  const [formFiltre, setFormFiltre] = useState<string | null>(null);
  const cokFormlu = useMemo(() => new Set(kuyruk.map((k) => k.form_id)).size > 1, [kuyruk]);
  const [seciliAnahtar, setSeciliAnahtar] = useState<string | null>(null);
  const [metinDeger, setMetinDeger] = useState<string>("");
  const [cokluSecim, setCokluSecim] = useState<string[]>([]);
  const [yukleniyor, setYukleniyor] = useState<boolean>(false);
  const [kaydediliyor, setKaydediliyor] = useState<boolean>(false);
  const [hata, setHata] = useState<string | null>(null);
  const [onizleme, setOnizleme] = useState<OnizlemeVerisi | null>(null);
  /** Seçili kartın ekranda açıldığı an; karar süresi için sunucuya gönderilir (#103, #50). */
  const acilis = useRef<{ anahtar: string; zaman: string } | null>(null);
  /** Ctrl+Z ile geri alınabilecek son karar. */
  const sonKarar = useRef<Karar | null>(null);
  /**
   * Kayıt ya da geri alma sürerken ikinci isteği engelleyen eşzamanlı kilit. `kaydediliyor`
   * state'i ancak sonraki render'da güncellendiği için arka arkaya gelen tuş olaylarını
   * durduramaz; aynı alana iki karar yazılmasın ve sıradaki alana görülmeden karar gitmesin.
   */
  const islemSuruyor = useRef(false);

  const kuyruguYenile = useCallback(async () => {
    if (!oturumId) return null;
    const veri = await kuyrukGetir(oturumId, null);
    setKuyruk(veri.kuyruk);
    setOzet(veri.ozet);
    onOzetGuncellendi(veri.ozet);
    return veri.kuyruk;
  }, [oturumId, onOzetGuncellendi]);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      await kuyruguYenile();
    } catch (err) {
      setHata(err instanceof Error ? err.message : "İnceleme kuyruğu yüklenemedi.");
    } finally {
      setYukleniyor(false);
    }
  }, [kuyruguYenile]);

  useEffect(() => {
    setSeciliAnahtar(null);
    setFormFiltre(null);
    sonKarar.current = null;
    yukle();
  }, [yukle]);

  const suzulmus = useMemo(
    () => suz(kuyruk, oncelikFiltre, gerekceFiltre, formFiltre),
    [kuyruk, oncelikFiltre, gerekceFiltre, formFiltre],
  );
  const kart = useMemo(
    () => suzulmus.find((k) => kartAnahtari(k) === seciliAnahtar) ?? suzulmus[0] ?? null,
    [suzulmus, seciliAnahtar],
  );
  const kartKey = kart ? kartAnahtari(kart) : null;

  // Kart değişince açılış zamanını ve giriş alanlarını sıfırla.
  useEffect(() => {
    if (!kart || !kartKey) {
      acilis.current = null;
      setMetinDeger("");
      setCokluSecim([]);
      return;
    }
    if (acilis.current?.anahtar !== kartKey) {
      acilis.current = { anahtar: kartKey, zaman: new Date().toISOString() };
    }
    const baslangic = kart.norm_deger ?? kart.ham_deger ?? "";
    setMetinDeger(baslangic);
    setCokluSecim(
      COKLU_TURLER.has(kart.soru_turu) && baslangic
        ? baslangic.split(";").map((s) => s.trim()).filter(Boolean)
        : [],
    );
    // kart nesnesi her yenilemede yeniden oluşur; yalnızca anahtar değişince sıfırla.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kartKey]);

  // Kutuların yakın planı ve alanın sayfadaki yeri için seçili alanın formunun Okuma Önizleme verisi;
  // yoksa bu bölümler gizlenir. Çok formlu oturumda form değişince yeniden alınır (#106).
  const kartFormu = kart?.form_id ?? null;
  useEffect(() => {
    setOnizleme(null);
    if (!oturumId || !kartFormu) return;
    const iptal = new AbortController();
    onizlemeGetir(oturumId, iptal.signal, kartFormu)
      .then(setOnizleme)
      .catch(() => undefined);
    return () => iptal.abort();
  }, [oturumId, kartFormu]);

  const { sayfa, alan } = useMemo(() => {
    if (!kart || !onizleme) return { sayfa: null, alan: null };
    if (onizleme.form_id && onizleme.form_id !== kart.form_id) return { sayfa: null, alan: null };
    for (const s of onizleme.sayfalar) {
      if (kart.sayfa_no !== null && s.sayfa_no !== kart.sayfa_no) continue;
      const a = s.alanlar.find((x) => x.alan_kodu === kart.alan_kodu);
      if (a) return { sayfa: s, alan: a };
    }
    return { sayfa: null, alan: null };
  }, [kart, onizleme]);

  const geriAl = useCallback(
    async (hedef: Karar) => {
      if (!oturumId || islemSuruyor.current) return;
      islemSuruyor.current = true;
      setKaydediliyor(true);
      try {
        const veri = await kararGeriAl(oturumId, {
          form_id: hedef.form_id,
          alan_kodu: hedef.alan_kodu,
          operator: operator.trim() || "yerel_operator",
        });
        setOzet(veri.ozet);
        onOzetGuncellendi(veri.ozet);
        await kuyruguYenile();
        // Geri alınan alan yeniden seçilir; süzgeç onu gizliyorsa süzgeç kaldırılır.
        setOncelikFiltre(null);
        setGerekceFiltre(null);
        setFormFiltre((f) => (f === null || f === hedef.form_id ? f : null));
        setSeciliAnahtar(kartAnahtari(hedef));
        if (sonKarar.current && kartAnahtari(sonKarar.current) === kartAnahtari(hedef)) sonKarar.current = null;
        toast.info(`${hedef.alan_kodu} kararı geri alındı.`);
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Karar geri alınamadı.");
      } finally {
        islemSuruyor.current = false;
        setKaydediliyor(false);
      }
    },
    [oturumId, operator, onOzetGuncellendi, kuyruguYenile],
  );

  const gonderKarar = useCallback(
    async (islem: string, sonDeger: string | null = null) => {
      if (!oturumId || !kart || islemSuruyor.current) return;
      islemSuruyor.current = true;
      const hedef: Karar = { form_id: kart.form_id, alan_kodu: kart.alan_kodu };
      // Tek seçimli alanda okuyucunun değeriyle aynı şık seçildiyse bu bir onaydır, düzeltme değil.
      if (
        islem === "duzelt" &&
        sonDeger !== null &&
        SECENEKLI_TURLER.has(kart.soru_turu) &&
        !COKLU_TURLER.has(kart.soru_turu) &&
        sonDeger.trim() === (kart.ham_deger ?? "").trim()
      ) {
        islem = "onayla";
      }
      const sira = suzulmus.findIndex((k) => kartAnahtari(k) === kartAnahtari(kart));
      setKaydediliyor(true);
      setHata(null);
      try {
        const veri = await kararGonder(oturumId, {
          ...hedef,
          islem,
          operator: operator.trim() || "yerel_operator",
          son_deger: sonDeger,
          acilis_utc: acilis.current?.anahtar === kartAnahtari(kart) ? acilis.current.zaman : null,
        });
        setOzet(veri.ozet);
        onOzetGuncellendi(veri.ozet);
        sonKarar.current = hedef;
        // Sıradaki alana geç: aynı süzgeçte, kaydedilen alanın yerine gelen alan.
        const yeni = (await kuyruguYenile()) ?? [];
        const yeniSuzulmus = suz(yeni, oncelikFiltre, gerekceFiltre, formFiltre);
        const sonraki = yeniSuzulmus[Math.min(Math.max(sira, 0), yeniSuzulmus.length - 1)];
        setSeciliAnahtar(sonraki ? kartAnahtari(sonraki) : null);
        toast.success(`${hedef.alan_kodu} ${ISLEM_ADLARI[islem] ?? "kaydedildi"}${sonDeger ? `: ${sonDeger}` : ""}`, {
          action: { label: "Geri al", onClick: () => geriAl(hedef) },
          duration: 6000,
        });
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Karar kaydedilemedi.");
      } finally {
        islemSuruyor.current = false;
        setKaydediliyor(false);
      }
    },
    [oturumId, kart, suzulmus, operator, onOzetGuncellendi, kuyruguYenile, oncelikFiltre, gerekceFiltre, formFiltre, geriAl],
  );

  const formEslesmeKarti = kart?.alan_kodu === "FORM_ESLESME";
  const secenekler = useMemo(() => {
    if (!kart || formEslesmeKarti || !SECENEKLI_TURLER.has(kart.soru_turu)) return [];
    return kart.secenekler ?? [];
  }, [kart, formEslesmeKarti]);
  const cokluMod = Boolean(kart && COKLU_TURLER.has(kart.soru_turu) && !formEslesmeKarti);

  const cokluSecimDegistir = useCallback((kod: string) => {
    setCokluSecim((onceki) => (onceki.includes(kod) ? onceki.filter((k) => k !== kod) : [...onceki, kod]));
  }, []);

  const komsuyaGit = useCallback(
    (yon: 1 | -1) => {
      if (!kart || suzulmus.length === 0) return;
      const i = suzulmus.findIndex((k) => kartAnahtari(k) === kartAnahtari(kart));
      const j = Math.min(Math.max(i + yon, 0), suzulmus.length - 1);
      setSeciliAnahtar(kartAnahtari(suzulmus[j]));
    },
    [kart, suzulmus],
  );

  useEffect(() => {
    function tusDinle(e: KeyboardEvent) {
      // Basılı tutulan tuşun tekrar olayları ve süren kayıt sırasında gelen tuşlar karar yazmaz.
      if (e.repeat || islemSuruyor.current) return;
      const hedef = e.target as HTMLElement | null;
      const yaziAlani =
        hedef?.tagName === "INPUT" || hedef?.tagName === "TEXTAREA" || hedef?.tagName === "SELECT";

      if ((e.ctrlKey || e.metaKey) && (e.key === "z" || e.key === "Z") && !yaziAlani) {
        if (sonKarar.current) {
          e.preventDefault();
          geriAl(sonKarar.current);
        }
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (!kart) return;

      if (e.key === "Enter" && !e.shiftKey) {
        if (yaziAlani && hedef?.id === "operator-ad") return;
        if (hedef?.tagName === "SELECT") return;
        e.preventDefault();
        if (formEslesmeKarti) return;
        if (cokluMod) {
          if (cokluSecim.length > 0) gonderKarar("duzelt", cokluSecim.join(";"));
          return;
        }
        const temiz = metinDeger.trim();
        const ham = (kart.ham_deger ?? "").trim();
        if (temiz && temiz === ham) {
          gonderKarar("onayla", temiz);
        } else if (temiz) {
          gonderKarar("duzelt", temiz);
        }
        return;
      }

      if (yaziAlani) return;

      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        komsuyaGit(e.key === "ArrowDown" ? 1 : -1);
      } else if (!formEslesmeKarti && /^[1-9]$/.test(e.key) && secenekler.length > 0) {
        const idx = Number(e.key) - 1;
        if (idx < secenekler.length) {
          e.preventDefault();
          const kod = secenekler[idx].kod;
          if (cokluMod) cokluSecimDegistir(kod);
          else gonderKarar("duzelt", kod);
        }
      } else if (!formEslesmeKarti && (e.key === "b" || e.key === "B")) {
        e.preventDefault();
        gonderKarar("bos");
      } else if (!formEslesmeKarti && (e.key === "o" || e.key === "O")) {
        e.preventDefault();
        gonderKarar("okunaksiz");
      } else if (!formEslesmeKarti && (e.key === "g" || e.key === "G")) {
        e.preventDefault();
        gonderKarar("goruntu_eksik");
      }
    }

    window.addEventListener("keydown", tusDinle);
    return () => window.removeEventListener("keydown", tusDinle);
  }, [kart, kaydediliyor, formEslesmeKarti, cokluMod, cokluSecim, metinDeger, secenekler, gonderKarar, geriAl, komsuyaGit, cokluSecimDegistir]);

  if (!oturumId) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
        Önce <strong className="text-foreground">Tarama Yükle</strong> sekmesinden bir form okuyun veya mevcut bir oturum seçin.
      </div>
    );
  }

  const tamamlanan = ozet ? ozet.toplam - ozet.bekleyen : 0;
  const yuzde = ozet && ozet.toplam > 0 ? Math.round((tamamlanan / ozet.toplam) * 100) : 0;
  const hepsiBitti = ozet !== null && ozet.bekleyen === 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl border border-border bg-card px-4 py-3 shadow-xs">
        <div className="min-w-56 flex-1">
          <div className="mb-1 flex items-center justify-between text-xs">
            <span className="font-medium">
              {ozet ? (
                <>
                  <span className="tabular-nums">{ozet.bekleyen}</span> alan bekliyor ·{" "}
                  <span className="tabular-nums">
                    {tamamlanan}/{ozet.toplam}
                  </span>{" "}
                  tamam
                </>
              ) : (
                "Yükleniyor…"
              )}
            </span>
            <span className="tabular-nums text-muted-foreground">%{yuzde}</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
            <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${yuzde}%` }} />
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Label htmlFor="operator-ad" className="text-xs text-muted-foreground">
            Operatör
          </Label>
          <Input
            id="operator-ad"
            value={operator}
            onChange={(e) => setOperator(e.target.value)}
            className="h-8 w-36 text-xs"
          />
          <Button
            variant="outline"
            size="sm"
            disabled={!sonKarar.current}
            onClick={() => sonKarar.current && geriAl(sonKarar.current)}
            title="Son kararı geri al (Ctrl+Z)"
          >
            <Undo2 aria-hidden="true" />
            Geri al
          </Button>
          <Button variant="outline" size="sm" onClick={yukle} aria-label="Kuyruğu yenile">
            <RefreshCw className={yukleniyor ? "animate-spin" : undefined} aria-hidden="true" />
            Yenile
          </Button>
        </div>
      </div>

      {hata && (
        <Alert variant="destructive">
          <AlertDescription>{hata}</AlertDescription>
        </Alert>
      )}

      {hepsiBitti ? (
        <div className="rounded-xl border border-basari/30 bg-basari/5 p-8 text-center">
          <CheckCircle2 className="mx-auto size-10 text-basari" aria-hidden="true" />
          <h3 className="mt-3 text-lg font-semibold">İnceleme tamamlandı</h3>
          <p className="mt-1 text-sm text-muted-foreground">
            Katman A ve Katman B tablolarını Sonuçlar ekranında inceleyip CSV olarak indirebilirsiniz.
          </p>
          <div className="mt-4 flex justify-center gap-2">
            {sonKarar.current && (
              <Button variant="outline" onClick={() => sonKarar.current && geriAl(sonKarar.current)}>
                <Undo2 aria-hidden="true" />
                Son kararı geri al
              </Button>
            )}
            <Button onClick={onSonuclaraGit}>Sonuçlara geç</Button>
          </div>
        </div>
      ) : (
        <div className="grid gap-4 lg:h-[calc(100vh-15rem)] lg:min-h-[34rem] lg:grid-cols-12">
          <div className="flex min-h-0 max-h-80 flex-col lg:col-span-3 lg:max-h-none">
            <AlanListesi
              tumKartlar={kuyruk}
              kartlar={suzulmus}
              seciliAnahtar={kartKey}
              onSec={setSeciliAnahtar}
              oncelikFiltre={oncelikFiltre}
              onOncelikFiltre={(p) => {
                setOncelikFiltre(p);
                setGerekceFiltre(null);
              }}
              gerekceFiltre={gerekceFiltre}
              onGerekceFiltre={setGerekceFiltre}
              formFiltre={formFiltre}
              onFormFiltre={(f) => {
                setFormFiltre(f);
                setOncelikFiltre(null);
                setGerekceFiltre(null);
              }}
            />
          </div>

          {kart ? (
            <>
              <div className="min-h-0 space-y-3 overflow-y-auto lg:col-span-5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-sm font-semibold">{kart.alan_kodu}</span>
                  <Badge variant="outline">{ONCELIK_ETIKETLERI[kart.oncelik] ?? `Öncelik ${kart.oncelik}`}</Badge>
                  <span className="ml-auto text-xs text-muted-foreground">
                    Form {kart.form_id} · Sayfa {kart.sayfa_no ?? "—"}
                  </span>
                </div>
                {kart.soru_metni && <p className="text-sm font-medium leading-snug">{kart.soru_metni}</p>}
                {formEslesmeKarti ? (
                  <div className="rounded-xl border border-border bg-card p-6 text-sm text-muted-foreground shadow-xs">
                    Sayfalar bir forma bağlanamadığı için bu kayıtta tek bir alan kırpımı yok. Sağdaki adımlarla formu
                    yeniden okutun veya sayfalara bakın.
                  </div>
                ) : (
                  <KirpimGorunumu kart={kart} sayfa={sayfa} alan={alan} onSayfalaraBak={onSayfalaraBak} />
                )}
              </div>

              <div className="min-h-0 overflow-y-auto rounded-xl border border-border bg-card p-4 shadow-xs lg:col-span-4">
                <h3 className="mb-3 text-sm font-semibold">Karar</h3>
                {formEslesmeKarti ? (
                  <FormOkunmadi
                    key={oturumId}
                    oturumId={oturumId}
                    gerekce={kart.inceleme_gerekcesi}
                    onYenidenOkundu={onYenidenOkundu}
                    onSayfalaraBak={onSayfalaraBak}
                    cokFormlu={cokFormlu}
                  />
                ) : (
                  <KararPaneli
                    kart={kart}
                    secenekler={secenekler}
                    cokluMod={cokluMod}
                    metinDeger={metinDeger}
                    onMetinDeger={setMetinDeger}
                    cokluSecim={cokluSecim}
                    onCokluSecimDegistir={cokluSecimDegistir}
                    kaydediliyor={kaydediliyor}
                    onKarar={gonderKarar}
                  />
                )}
                <p className="mt-4 border-t border-border pt-3 text-[11px] leading-relaxed text-muted-foreground">
                  Kaydedince sıradaki alana geçilir. Son kararı <kbd className="font-mono">Ctrl+Z</kbd> veya bildirimdeki
                  “Geri al” ile geri alabilirsiniz.
                </p>
              </div>
            </>
          ) : (
            <div className="flex items-center justify-center rounded-xl border border-dashed border-border p-8 text-sm text-muted-foreground lg:col-span-9">
              {yukleniyor ? "Kuyruk yükleniyor…" : "Bu süzgeçte bekleyen alan yok; süzgeci değiştirin."}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

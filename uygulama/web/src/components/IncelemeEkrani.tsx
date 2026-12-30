import { ChevronLeft, ChevronRight, Loader2, Undo2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import {
  elYazisiTopluKaydet,
  type IncelemeOzeti,
  kararGeriAl,
  kararGonder,
  type Konum,
  kuyrukGetir,
  type KuyrukKarti,
  type OnizlemeAlani,
  onizlemeGetir,
  type OnizlemeVerisi,
  type OturumMeta,
  type SecenekTanimi,
  type TopluElYazisiYaniti,
} from "../api";
import { kisaGerekce } from "../gerekceler";
import { cn } from "../lib/utils";
import { FormOkunmadi } from "./FormOkunmadi";
import { type KartGorunumu, KararKarti } from "./inceleme/KararKarti";
import { type OkunanIsaret, type SayfaIsareti, SayfaGorunumu } from "./inceleme/SayfaGorunumu";
import { TopluElYazisi } from "./inceleme/TopluElYazisi";
import { Button } from "./ui/button";

interface Props {
  oturumId: string | null;
  onOzetGuncellendi: (ozet: IncelemeOzeti) => void;
  onSonuclaraGit: () => void;
  onYenidenOkundu: (eskiOturumId: string, yeni: OturumMeta) => void;
}

const SECENEKLI_TURLER = new Set(["olcek", "tek_secim", "evet_hayir", "coklu_secim"]);
const COKLU_TURLER = new Set(["coklu_secim"]);
const ISLEM_ADLARI: Record<string, string> = {
  onayla: "Onaylandı",
  duzelt: "Kaydedildi",
  bos: "Boş olarak kaydedildi",
  okunaksiz: "Okunaksız olarak kaydedildi",
  goruntu_eksik: "Görüntü eksik olarak kaydedildi",
};

type Bolum = "ust_bilgi" | "olcek" | "acik_uclu" | "ek";
const BOLUM_ADLARI: Record<Bolum, string> = {
  ust_bilgi: "Kişisel bilgiler",
  olcek: "Ölçek soruları",
  acik_uclu: "Açık uçlu sorular",
  ek: "Diğer sorular",
};
const BOLUM_SIRASI: Bolum[] = ["ust_bilgi", "olcek", "acik_uclu", "ek"];

/** Listedeki bir alan: önizlemedeki yeri ve (bekliyorsa) inceleme kaydı birlikte. */
interface Satir {
  anahtar: string;
  form_id: string;
  alan_kodu: string;
  soru_metni: string;
  soru_turu: string;
  bolum: Bolum;
  sayfaIdx: number | null;
  sayfaNo: number | null;
  konum: Konum | null;
  alan: OnizlemeAlani | null;
  kart: KuyrukKarti | null;
  bekliyor: boolean;
  /** Şu anki değer (kod); karar verilmişse son değer. */
  deger: string | null;
  secenekler: SecenekTanimi[];
}

type Karar = { form_id: string; alan_kodu: string };
// CSS seçicisinde kullanıldığı için ayraç görünür bir karakter.
const anahtarOf = (k: Karar) => `${k.form_id}|${k.alan_kodu}`;
const dogalSira = (a: string, b: string) => a.localeCompare(b, "tr", { numeric: true });

function bolumBul(kart: KuyrukKarti | null, kod: string): Bolum {
  const b = kart?.bolum;
  if (b === "ust_bilgi" || b === "olcek" || b === "acik_uclu") return b;
  if (b) return "ek";
  if (kod.startsWith("UST_")) return "ust_bilgi";
  if (kod.startsWith("OLCEK_")) return "olcek";
  if (kod.startsWith("ACIK_")) return "acik_uclu";
  return "ek";
}

/** Değerin okunur hali: şık kodu yerine etiketi ("2" → "Katılıyorum"). */
function degerMetni(s: Pick<Satir, "deger" | "secenekler" | "kart">): string | null {
  const d = s.deger?.trim();
  if (!d) {
    const durum = s.kart?.durum;
    return durum && durum !== "tek seçim" ? durum : null;
  }
  if (s.secenekler.length === 0) return d;
  const parcalar = d.split(";").filter(Boolean);
  return parcalar.map((p) => s.secenekler.find((x) => x.kod === p)?.etiket ?? p).join(", ");
}

/** Kutuların kapladığı alan; ölçek satırında soru metni değil, kutular kırpılır. */
function kutuSiniri(alan: OnizlemeAlani | null): Konum | null {
  if (!alan) return null;
  if (alan.kutular.length === 0 || alan.soru_turu === "kutucuklu_sayi") return alan.konum;
  const x0 = Math.min(...alan.kutular.map((k) => k.konum.x));
  const y0 = Math.min(...alan.kutular.map((k) => k.konum.y));
  const x1 = Math.max(...alan.kutular.map((k) => k.konum.x + k.konum.w));
  const y1 = Math.max(...alan.kutular.map((k) => k.konum.y + k.konum.h));
  const x = Math.max(0, x0 - 0.02);
  const y = Math.max(0, y0 - 0.006);
  return { x, y, w: Math.min(1, x1 + 0.02) - x, h: Math.min(1, y1 + 0.006) - y };
}

export function IncelemeEkrani({ oturumId, onOzetGuncellendi, onSonuclaraGit, onYenidenOkundu }: Props) {
  const [kuyruk, setKuyruk] = useState<KuyrukKarti[]>([]);
  const [ozet, setOzet] = useState<IncelemeOzeti | null>(null);
  const [kuyrukHazir, setKuyrukHazir] = useState(false);
  const [formId, setFormId] = useState<string | null>(null);
  const [onizleme, setOnizleme] = useState<OnizlemeVerisi | null>(null);
  const [onizlemeYok, setOnizlemeYok] = useState(false);
  const [mod, setMod] = useState<"bakilacak" | "tum">("bakilacak");
  const [seciliAnahtar, setSeciliAnahtar] = useState<string | null>(null);
  const [metinDeger, setMetinDeger] = useState("");
  const [cokluSecim, setCokluSecim] = useState<string[]>([]);
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [onizlemeSurumu, setOnizlemeSurumu] = useState(0);
  /** Seçili alanın açıldığı an; karar süresi için sunucuya gönderilir (#103, #50). */
  const acilis = useRef<{ anahtar: string; zaman: string } | null>(null);
  /** Ctrl+Z ile geri alınabilecek son karar. */
  const sonKarar = useRef<Karar | null>(null);
  /** Kayıt sürerken ikinci isteği eşzamanlı engelleyen kilit (state bir sonraki render'a kalır). */
  const islemSuruyor = useRef(false);
  const liste = useRef<HTMLDivElement>(null);

  const kuyruguYenile = useCallback(async () => {
    if (!oturumId) return null;
    const veri = await kuyrukGetir(oturumId, null);
    setKuyruk(veri.kuyruk);
    setOzet(veri.ozet);
    onOzetGuncellendi(veri.ozet);
    setKuyrukHazir(true);
    return veri.kuyruk;
  }, [oturumId, onOzetGuncellendi]);

  useEffect(() => {
    setKuyrukHazir(false);
    setKuyruk([]);
    setOzet(null);
    setFormId(null);
    setOnizleme(null);
    setSeciliAnahtar(null);
    setMod("bakilacak");
    setHata(null);
    sonKarar.current = null;
    kuyruguYenile().catch((err: unknown) =>
      setHata(err instanceof Error ? err.message : "Bekleyen alanlar yüklenemedi."),
    );
  }, [kuyruguYenile]);

  // Açılışta bekleyen alanı olan ilk form gösterilir.
  useEffect(() => {
    if (!kuyrukHazir || formId !== null) return;
    const bekleyenForm = [...new Set(kuyruk.map((k) => k.form_id))].sort(dogalSira)[0];
    if (bekleyenForm) setFormId(bekleyenForm);
  }, [kuyrukHazir, kuyruk, formId]);

  // Formun sayfaları ve bütün alanları (eski adıyla Okuma Önizleme verisi).
  useEffect(() => {
    if (!oturumId || !kuyrukHazir) return;
    const iptal = new AbortController();
    setOnizlemeYok(false);
    onizlemeGetir(oturumId, iptal.signal, formId)
      .then((v) => {
        setOnizleme(v);
        if (formId === null && v.form_id) setFormId(v.form_id);
      })
      .catch(() => {
        if (!iptal.signal.aborted) {
          setOnizleme(null);
          setOnizlemeYok(true);
        }
      });
    return () => iptal.abort();
  }, [oturumId, formId, kuyrukHazir, onizlemeSurumu]);

  const gecerliOnizleme = onizleme && (formId === null || onizleme.form_id === formId) ? onizleme : null;

  const formlar = useMemo(() => {
    const hepsi = new Set<string>([...(onizleme?.formlar ?? []), ...kuyruk.map((k) => k.form_id)]);
    if (formId) hepsi.add(formId);
    return [...hepsi].sort(dogalSira);
  }, [onizleme, kuyruk, formId]);
  const bekleyenSayisi = useCallback((f: string) => kuyruk.filter((k) => k.form_id === f).length, [kuyruk]);

  const formKartlari = useMemo(() => kuyruk.filter((k) => k.form_id === formId), [kuyruk, formId]);
  const formEslesme = formKartlari.find((k) => k.alan_kodu === "FORM_ESLESME") ?? null;

  /** Formun bütün alanları, kâğıttaki sırayla. */
  const satirlar = useMemo<Satir[]>(() => {
    // Önizleme gelmeden satır kurulmaz: yoksa sıra kuyruk sırasından kâğıt sırasına atlar ve seçim kayar.
    if (!formId || (!gecerliOnizleme && !onizlemeYok)) return [];
    const kartlar = new Map(formKartlari.map((k) => [k.alan_kodu, k]));
    const sonuc: Satir[] = [];
    const gorulen = new Set<string>();
    // Aynı alan birden çok sayfada görünürse inceleme kaydının sayfası, yoksa ilk sayfa seçilir.
    const sayfasi = new Map<string, number>();
    gecerliOnizleme?.sayfalar.forEach((s, idx) => {
      for (const a of s.alanlar) {
        const kart = kartlar.get(a.alan_kodu);
        const onceki = sayfasi.get(a.alan_kodu);
        if (onceki === undefined || (kart?.sayfa_no != null && s.sayfa_no === kart.sayfa_no)) sayfasi.set(a.alan_kodu, idx);
      }
    });
    gecerliOnizleme?.sayfalar.forEach((s, idx) => {
      for (const a of s.alanlar) {
        if (gorulen.has(a.alan_kodu) || sayfasi.get(a.alan_kodu) !== idx) continue;
        gorulen.add(a.alan_kodu);
        const kart = kartlar.get(a.alan_kodu) ?? null;
        const secenekler =
          kart?.secenekler?.length
            ? kart.secenekler
            : SECENEKLI_TURLER.has(a.soru_turu)
              ? a.kutular.map((k) => ({ kod: k.secenek, etiket: k.etiket }))
              : [];
        sonuc.push({
          anahtar: anahtarOf({ form_id: formId, alan_kodu: a.alan_kodu }),
          form_id: formId,
          alan_kodu: a.alan_kodu,
          soru_metni: a.soru_metni || kart?.soru_metni || "",
          soru_turu: a.soru_turu,
          bolum: bolumBul(kart, a.alan_kodu),
          sayfaIdx: idx,
          sayfaNo: s.sayfa_no,
          konum: a.konum,
          alan: a,
          kart,
          bekliyor: Boolean(kart),
          deger: kart ? (kart.norm_deger ?? kart.ham_deger) : a.deger,
          secenekler,
        });
      }
    });
    // Önizlemede yeri olmayan bekleyen alanlar (eski oturum, eksik sayfa) yine listelenir.
    for (const k of formKartlari) {
      if (gorulen.has(k.alan_kodu) || k.alan_kodu === "FORM_ESLESME") continue;
      sonuc.push({
        anahtar: anahtarOf(k),
        form_id: k.form_id,
        alan_kodu: k.alan_kodu,
        soru_metni: k.soru_metni,
        soru_turu: k.soru_turu,
        bolum: bolumBul(k, k.alan_kodu),
        sayfaIdx: null,
        sayfaNo: k.sayfa_no,
        konum: null,
        alan: null,
        kart: k,
        bekliyor: true,
        deger: k.norm_deger ?? k.ham_deger,
        secenekler: SECENEKLI_TURLER.has(k.soru_turu) ? (k.secenekler ?? []) : [],
      });
    }
    return sonuc;
  }, [formId, formKartlari, gecerliOnizleme, onizlemeYok]);

  const gorunen = useMemo(() => (mod === "bakilacak" ? satirlar.filter((s) => s.bekliyor) : satirlar), [satirlar, mod]);
  const bekleyenler = useMemo(() => satirlar.filter((s) => s.bekliyor), [satirlar]);
  const secili = useMemo(
    // Yalnız listede görünen alan seçili olabilir; gizli bir alana klavyeyle karar yazılmasın.
    () => gorunen.find((s) => s.anahtar === seciliAnahtar) ?? gorunen[0] ?? null,
    [gorunen, seciliAnahtar],
  );
  const seciliKey = secili?.anahtar ?? null;
  const cokluMod = Boolean(secili && COKLU_TURLER.has(secili.soru_turu));

  // Alan değişince açılış zamanı ve giriş alanları güncellenir.
  useEffect(() => {
    if (!secili || !seciliKey) {
      acilis.current = null;
      setMetinDeger("");
      setCokluSecim([]);
      return;
    }
    if (acilis.current?.anahtar !== seciliKey) acilis.current = { anahtar: seciliKey, zaman: new Date().toISOString() };
    const deger = secili.deger ?? "";
    setMetinDeger(secili.secenekler.length ? "" : deger);
    setCokluSecim(COKLU_TURLER.has(secili.soru_turu) && deger ? deger.split(";").map((s) => s.trim()).filter(Boolean) : []);
    liste.current?.querySelector(`[data-anahtar="${CSS.escape(seciliKey)}"]`)?.scrollIntoView({ block: "nearest" });
    // satır nesnesi her yenilemede yeniden oluşur; yalnız anahtar değişince sıfırla.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seciliKey]);


  const formaGec = useCallback((f: string) => {
    setFormId(f);
    setSeciliAnahtar(null);
    setMod("bakilacak");
  }, []);

  const topluKaydet = async (yanitlar: TopluElYazisiYaniti[], acilisUtc: string) => {
    if (!oturumId || !formId || islemSuruyor.current) throw new Error("İnceleme kaydı şu anda kullanılamıyor.");
    islemSuruyor.current = true;
    setKaydediliyor(true);
    try {
      const veri = await elYazisiTopluKaydet(oturumId, formId, yanitlar, acilisUtc);
      setKuyruk((onceki) => onceki.filter(
        (k) => k.form_id !== formId || !yanitlar.some((y) => y.alan_kodu === k.alan_kodu),
      ));
      setOzet(veri.ozet);
      onOzetGuncellendi(veri.ozet);
      setOnizlemeSurumu((n) => n + 1);
      setSeciliAnahtar(null);
      sonKarar.current = null;
      toast.success(`${veri.adet} el yazısı kaydedildi.`);
      void kuyruguYenile().catch(() => setHata("Kararlar kaydedildi. Güncel kuyruk alınamadı."));
    } catch (err) {
      await kuyruguYenile().catch(() => null);
      throw err;
    } finally {
      islemSuruyor.current = false;
      setKaydediliyor(false);
    }
  };

  const geriAl = useCallback(
    async (hedef: Karar) => {
      if (!oturumId || islemSuruyor.current) return;
      islemSuruyor.current = true;
      setKaydediliyor(true);
      try {
        const veri = await kararGeriAl(oturumId, hedef);
        setOzet(veri.ozet);
        onOzetGuncellendi(veri.ozet);
        const yeni = (await kuyruguYenile()) ?? [];
        setOnizlemeSurumu((n) => n + 1);
        setFormId(hedef.form_id);
        // Geri alınan alan otomatik kabule döndüyse "Bakılacak"ta yoktur; tümü gösterilir.
        if (!yeni.some((k) => anahtarOf(k) === anahtarOf(hedef))) setMod("tum");
        setSeciliAnahtar(anahtarOf(hedef));
        if (sonKarar.current && anahtarOf(sonKarar.current) === anahtarOf(hedef)) sonKarar.current = null;
        toast.info("Karar geri alındı.");
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Karar geri alınamadı.");
      } finally {
        islemSuruyor.current = false;
        setKaydediliyor(false);
      }
    },
    [oturumId, onOzetGuncellendi, kuyruguYenile],
  );

  const gonderKarar = useCallback(
    async (islem: string, sonDeger: string | null = null) => {
      if (!oturumId || !secili || islemSuruyor.current) return;
      islemSuruyor.current = true;
      const hedef: Karar = { form_id: secili.form_id, alan_kodu: secili.alan_kodu };
      // Okunan şıkkın aynısı seçildiyse bu bir onaydır, düzeltme değil.
      const sirali = (d: string | null) => (d ?? "").split(";").map((x) => x.trim()).filter(Boolean).sort().join(";");
      if (islem === "duzelt" && sonDeger !== null && sirali(sonDeger) === sirali(secili.deger)) islem = "onayla";
      const sira = gorunen.findIndex((s) => s.anahtar === secili.anahtar);
      setKaydediliyor(true);
      setHata(null);
      try {
        const veri = await kararGonder(oturumId, {
          ...hedef,
          islem,
          son_deger: sonDeger,
          acilis_utc: acilis.current?.anahtar === secili.anahtar ? acilis.current.zaman : null,
        });
        setOzet(veri.ozet);
        onOzetGuncellendi(veri.ozet);
        sonKarar.current = hedef;
        const yeni = (await kuyruguYenile()) ?? [];
        setOnizlemeSurumu((n) => n + 1);
        // Sıradaki alana geç: bakılacaklarda kalan ilk bekleyen, tümünde bir sonraki satır.
        if (mod === "bakilacak") {
          const kalan = new Set(yeni.filter((k) => k.form_id === secili.form_id).map((k) => anahtarOf(k)));
          const sonraki = gorunen.slice(sira + 1).find((s) => kalan.has(s.anahtar)) ?? gorunen.find((s) => kalan.has(s.anahtar));
          setSeciliAnahtar(sonraki?.anahtar ?? null);
        } else {
          setSeciliAnahtar(gorunen[Math.min(sira + 1, gorunen.length - 1)]?.anahtar ?? null);
        }
        toast.success(ISLEM_ADLARI[islem] ?? "Kaydedildi", {
          description: secili.soru_metni.length > 60 ? `${secili.soru_metni.slice(0, 60)}…` : secili.soru_metni,
          action: { label: "Geri al", onClick: () => geriAl(hedef) },
          duration: 5000,
        });
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Karar kaydedilemedi.");
      } finally {
        islemSuruyor.current = false;
        setKaydediliyor(false);
      }
    },
    [oturumId, secili, gorunen, mod, onOzetGuncellendi, kuyruguYenile, geriAl],
  );

  const kartGorunumu = useMemo<KartGorunumu | null>(() => {
    if (!secili) return null;
    const isaretliler = secili.alan
      ? secili.alan.kutular.filter((k) => k.secili || (k.durum !== null && k.durum !== "bos")).map((k) => k.secenek)
      : (secili.deger ?? "").split(";").filter(Boolean);
    const sayfa = secili.sayfaIdx !== null ? gecerliOnizleme?.sayfalar[secili.sayfaIdx] : undefined;
    const sinir = kutuSiniri(secili.alan);
    const bekleyenSira = bekleyenler.findIndex((s) => s.anahtar === secili.anahtar);
    return {
      soruMetni: secili.soru_metni,
      soruTuru: secili.soru_turu,
      sira: secili.bekliyor ? `${bekleyenSira + 1} / ${bekleyenler.length}` : null,
      sayfaNo: secili.sayfaNo,
      gerekce: secili.kart ? kisaGerekce(secili.kart.inceleme_gerekcesi, isaretliler) : null,
      // Tek seçimli soruda yalnız tek ve geçerli şık onaylanabilir; "2;4" gibi çift işaret onaylanamaz.
      okunan:
        secili.secenekler.length && !COKLU_TURLER.has(secili.soru_turu)
          ? secili.secenekler.some((x) => x.kod === (secili.deger ?? "").trim())
            ? secili.deger
            : null
          : secili.deger,
      bekliyor: secili.bekliyor,
      ilkOkuma: secili.kart?.ham_deger ?? null,
      supheliKelimeler: secili.kart?.supheli_kelimeler ?? [],
      secenekler: secili.secenekler,
      yakinAdaylar: secili.kart?.yakin_adaylar ?? [],
      // Bekleyen alanda kâğıtta işaretli görünenler, kesinleşmiş alanda son değer vurgulanır.
      isaretliler: secili.bekliyor && secili.alan ? isaretliler : (secili.deger ?? "").split(";").filter(Boolean),
      kirpim:
        sayfa && sinir
          ? { goruntuUrl: sayfa.goruntu_url, konum: sinir, genislik: sayfa.genislik, yukseklik: sayfa.yukseklik }
          : secili.kart?.kirpim_url
            ? { url: secili.kart.kirpim_url }
            : null,
    };
  }, [secili, gecerliOnizleme, bekleyenler]);

  /** Ana düğme ve Enter: okunanı onayla ya da girileni kaydet. */
  const onayla = useCallback(() => {
    if (!secili) return;
    if (!secili.bekliyor) {
      // Kesinleşmiş alanda Enter yalnız değiştirilmiş yazıyı kaydeder.
      if (cokluMod) {
        if (cokluSecim.length) gonderKarar("duzelt", cokluSecim.join(";"));
        return;
      }
      const temiz = metinDeger.trim();
      if (!secili.secenekler.length && temiz && temiz !== (secili.deger ?? "").trim()) gonderKarar("duzelt", temiz);
      return;
    }
    if (cokluMod) {
      if (cokluSecim.length) gonderKarar("duzelt", cokluSecim.join(";"));
      return;
    }
    if (secili.secenekler.length) {
      if (kartGorunumu?.okunan) gonderKarar("onayla", kartGorunumu.okunan);
      return;
    }
    const temiz = metinDeger.trim();
    if (!temiz) return;
    gonderKarar(temiz === (secili.deger ?? "").trim() ? "onayla" : "duzelt", temiz);
  }, [secili, cokluMod, cokluSecim, metinDeger, gonderKarar, kartGorunumu]);

  const cokluSecimDegistir = useCallback((kod: string) => {
    setCokluSecim((o) => (o.includes(kod) ? o.filter((k) => k !== kod) : [...o, kod]));
  }, []);

  const komsuyaGit = useCallback(
    (yon: 1 | -1) => {
      if (!secili || gorunen.length === 0) return;
      const i = gorunen.findIndex((s) => s.anahtar === secili.anahtar);
      const j = Math.min(Math.max(i + yon, 0), gorunen.length - 1);
      setSeciliAnahtar(gorunen[j].anahtar);
    },
    [secili, gorunen],
  );

  useEffect(() => {
    function tusDinle(e: KeyboardEvent) {
      if (e.repeat || e.isComposing || islemSuruyor.current) return;
      const hedef = e.target as HTMLElement | null;
      if (hedef?.closest('[role="dialog"]')) return;
      const yaziAlani = hedef?.tagName === "INPUT" || hedef?.tagName === "TEXTAREA" || hedef?.tagName === "SELECT";
      if ((e.ctrlKey || e.metaKey) && (e.key === "z" || e.key === "Z") && !yaziAlani) {
        if (sonKarar.current) {
          e.preventDefault();
          geriAl(sonKarar.current);
        }
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey || !secili || formEslesme) return;
      if (e.key === "Enter" && !e.shiftKey) {
        if (hedef?.tagName === "SELECT" || hedef?.tagName === "BUTTON") return;
        e.preventDefault();
        onayla();
        return;
      }
      // Tek satırlık yazı kutusunda ↑/↓ yine alan değiştirir.
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && hedef?.tagName === "INPUT" && !e.shiftKey) {
        e.preventDefault();
        komsuyaGit(e.key === "ArrowDown" ? 1 : -1);
        return;
      }
      if (yaziAlani) return;
      // Yazı alanında harf kısayolu yok: kutu dışındayken basılan harf kutuya gider ("Biyoloji" Boş sayılmaz).
      // Boş, Okunaksız ve Eksik bu alanlarda düğmeyle seçilir.
      if (!secili.secenekler.length && e.key.length === 1 && e.key !== " ") {
        document.querySelector<HTMLElement>("[data-karar-girdi]")?.focus();
        return;
      }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        komsuyaGit(e.key === "ArrowDown" ? 1 : -1);
      } else if (/^[1-9]$/.test(e.key) && secili.secenekler.length > 0) {
        const idx = Number(e.key) - 1;
        if (idx < secili.secenekler.length) {
          e.preventDefault();
          const kod = secili.secenekler[idx].kod;
          if (cokluMod) cokluSecimDegistir(kod);
          else gonderKarar("duzelt", kod);
        }
      } else if (e.key === "b" || e.key === "B") {
        e.preventDefault();
        gonderKarar("bos");
      } else if (e.key === "o" || e.key === "O") {
        e.preventDefault();
        gonderKarar("okunaksiz");
      } else if (e.key === "g" || e.key === "G") {
        e.preventDefault();
        gonderKarar("goruntu_eksik");
      }
    }
    window.addEventListener("keydown", tusDinle);
    return () => window.removeEventListener("keydown", tusDinle);
  }, [secili, formEslesme, cokluMod, onayla, gonderKarar, geriAl, komsuyaGit, cokluSecimDegistir]);

  const sayfaIsaretleri = useMemo<SayfaIsareti[]>(
    () =>
      satirlar
        .filter((s) => s.sayfaIdx !== null && s.konum)
        .map((s) => ({
          anahtar: s.anahtar,
          sayfaIdx: s.sayfaIdx as number,
          konum: s.konum as Konum,
          bekliyor: s.bekliyor,
          etiket: s.soru_metni,
        })),
    [satirlar],
  );

  // Kabul edilmiş işaretli alanlarda seçilen kutular: operatör kâğıtla yan yana görsün (ikinci göz).
  const okunanIsaretler = useMemo<OkunanIsaret[]>(
    () =>
      satirlar.flatMap((s): OkunanIsaret[] => {
        const alan = s.alan;
        if (s.bekliyor || s.sayfaIdx === null || alan?.sinif !== "kabul" || alan.kutular.length === 0) return [];
        const insan = Boolean(alan.operator_karari);
        const secilenler = alan.kutular.filter((k) => k.secili);
        if (secilenler.length > 0) {
          return secilenler.map((k) => ({ anahtar: s.anahtar, sayfaIdx: s.sayfaIdx as number, konum: k.konum, insan }));
        }
        // Hiçbir kutu seçilmeden kabul edildi (boş bırakılmış, okunaksız…): bunu da kâğıtta göster.
        const sinir = kutuSiniri(alan);
        if (!sinir) return [];
        const d = (alan.durum || "boş").toLocaleLowerCase("tr");
        const bosEtiketi = d.charAt(0).toLocaleUpperCase("tr") + d.slice(1);
        return [{ anahtar: s.anahtar, sayfaIdx: s.sayfaIdx as number, konum: sinir, insan, bosEtiketi }];
      }),
    [satirlar],
  );

  const sayfadanSec = useCallback(
    (anahtar: string) => {
      // Kayıt sürerken seçim değişmez; kayıt bitince sıradaki alana geçilir.
      if (islemSuruyor.current) return;
      if (!gorunen.some((s) => s.anahtar === anahtar)) setMod("tum");
      setSeciliAnahtar(anahtar);
    },
    [gorunen],
  );

  if (!oturumId) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
        Henüz tarama yok. Formları <strong className="text-foreground">Tara</strong> ekranında okutun.
      </div>
    );
  }

  const formSira = formId ? formlar.indexOf(formId) : -1;
  const sonrakiBekleyenForm = formlar.find((f, i) => i !== formSira && bekleyenSayisi(f) > 0) ?? null;
  const hepsiBitti = ozet !== null && ozet.bekleyen === 0;
  const gruplar = BOLUM_SIRASI.map((b) => [b, gorunen.filter((s) => s.bolum === b)] as const).filter(([, l]) => l.length > 0);

  return (
    <div className="grid h-[calc(100dvh-7.5rem)] min-h-[32rem] overflow-hidden lg:grid-cols-[minmax(22rem,26rem)_1fr]">
      <section className="flex min-h-0 flex-col border-r border-border bg-card" aria-label="Alanlar">
        <div className="space-y-2 border-b border-border p-3">
          {formlar.length > 1 && formId && (
            <div className="flex items-center gap-1 text-sm">
              <Button variant="ghost" size="icon" className="size-7" disabled={formSira <= 0} onClick={() => formaGec(formlar[formSira - 1])} aria-label="Önceki form">
                <ChevronLeft aria-hidden="true" />
              </Button>
              <select
                aria-label="Form"
                value={formId}
                onChange={(e) => formaGec(e.target.value)}
                className="h-8 min-w-0 flex-1 rounded-md border border-input bg-background px-2 text-sm font-medium"
              >
                {formlar.map((f) => {
                  const n = bekleyenSayisi(f);
                  return (
                    <option key={f} value={f}>
                      {f} · {n ? `${n} bakılacak` : "tamam"}
                    </option>
                  );
                })}
              </select>
              <Button variant="ghost" size="icon" className="size-7" disabled={formSira >= formlar.length - 1} onClick={() => formaGec(formlar[formSira + 1])} aria-label="Sonraki form">
                <ChevronRight aria-hidden="true" />
              </Button>
            </div>
          )}
          {!formEslesme && (
            <div className="inline-flex rounded-lg bg-muted p-1" role="group" aria-label="Gösterilen alanlar">
              {(
                [
                  ["bakilacak", "Bakılacak", bekleyenler.length],
                  ["tum", "Tüm alanlar", satirlar.length],
                ] as const
              ).map(([m, ad, n]) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mod === m}
                  onClick={() => setMod(m)}
                  className={cn(
                    "rounded-md px-3 py-1 text-sm",
                    mod === m ? "bg-card font-semibold text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {ad} <span className="tabular-nums">{n}</span>
                </button>
              ))}
            </div>
          )}
          {!formEslesme && formId && (
            <TopluElYazisi key={`${oturumId}:${formId}`} formId={formId}
              kartlar={kuyruk.filter((k) => k.form_id === formId)}
              devreDisi={kaydediliyor} onKaydet={topluKaydet} />
          )}
        </div>

        <div ref={liste} className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
          {hata && <p role="alert" className="px-2 py-2 text-sm text-destructive">{hata}</p>}
          {!kuyrukHazir && !hata && (
            <p role="status" className="flex items-center gap-2 px-2 py-6 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Yükleniyor…
            </p>
          )}
          {formEslesme && oturumId && (
            <div className="p-2">
              <FormOkunmadi
                key={`${oturumId}-${formId}`}
                oturumId={oturumId}
                gerekce={formEslesme.inceleme_gerekcesi}
                onYenidenOkundu={onYenidenOkundu}
                cokFormlu={formlar.length > 1}
              />
            </div>
          )}
          {kuyrukHazir && !formEslesme && formId && !gecerliOnizleme && !onizlemeYok && (
            <p role="status" className="flex items-center gap-2 px-2 py-6 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Yükleniyor…
            </p>
          )}
          {kuyrukHazir && !formEslesme && (gecerliOnizleme || onizlemeYok) && gorunen.length === 0 && (
            <p className="px-2 py-6 text-sm text-muted-foreground">
              {mod === "bakilacak" ? "Bu formda bakılacak alan kalmadı." : "Bu formun alanları gösterilemiyor."}
            </p>
          )}
          {!formEslesme &&
            gruplar.map(([b, liste_]) => (
              <section key={b} className="mb-2">
                <h4 className="px-2 pt-2 pb-1 text-xs font-semibold text-primary">{BOLUM_ADLARI[b]}</h4>
                <ul>
                  {liste_.map((s) =>
                    s.anahtar === seciliKey && kartGorunumu ? (
                      <li key={s.anahtar} data-anahtar={s.anahtar} aria-current="true" className="py-1">
                        <KararKarti
                          kart={kartGorunumu}
                          cokluMod={cokluMod}
                          metinDeger={metinDeger}
                          onMetinDeger={setMetinDeger}
                          cokluSecim={cokluSecim}
                          onCokluSecimDegistir={cokluSecimDegistir}
                          kaydediliyor={kaydediliyor}
                          onKarar={gonderKarar}
                          onOnayla={onayla}
                        />
                      </li>
                    ) : (
                      <li key={s.anahtar} data-anahtar={s.anahtar}>
                        <button
                          type="button"
                          onClick={() => !islemSuruyor.current && setSeciliAnahtar(s.anahtar)}
                          className="relative flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left text-sm hover:bg-muted"
                        >
                          <span
                            aria-hidden="true"
                            className={cn("size-2.5 shrink-0 rounded-full", s.bekliyor ? "bg-vurgu" : "bg-basari/60")}
                          />
                          <span className="min-w-0 flex-1 truncate">{s.soru_metni || "Adsız soru"}</span>
                          <span className={cn("max-w-[45%] shrink-0 truncate text-right text-xs", s.bekliyor ? "font-medium text-vurgu-yazi" : "text-muted-foreground")}>
                            {degerMetni(s) ?? "—"}
                          </span>
                          <span className="sr-only">{s.bekliyor ? "bakılacak" : "tamam"}</span>
                        </button>
                      </li>
                    ),
                  )}
                </ul>
              </section>
            ))}
        </div>

        <div className="flex items-center gap-2 border-t border-border px-3 py-3 text-sm">
          <span className="min-w-0 flex-1 text-muted-foreground">
            {hepsiBitti
              ? "Bütün alanlar tamam."
              : bekleyenler.length > 0
                ? `${bekleyenler.length} alan kaldı`
                : formEslesme
                  ? ""
                  : "Bu form tamam."}
          </span>
          <Button
            variant="ghost"
            size="sm"
            disabled={!sonKarar.current || kaydediliyor}
            onClick={() => sonKarar.current && geriAl(sonKarar.current)}
            title="Son kararı geri al (Ctrl+Z)"
          >
            <Undo2 aria-hidden="true" />
            Geri al
          </Button>
          {hepsiBitti ? (
            <Button onClick={onSonuclaraGit}>Sonuçlara geç</Button>
          ) : (
            bekleyenler.length === 0 &&
            sonrakiBekleyenForm && (
              <Button onClick={() => formaGec(sonrakiBekleyenForm)}>
                Sonraki form <ChevronRight aria-hidden="true" />
              </Button>
            )
          )}
        </div>
      </section>

      <section className="hidden min-h-0 lg:block" aria-label="Taranmış sayfa">
        {gecerliOnizleme && gecerliOnizleme.sayfalar.length > 0 ? (
          <SayfaGorunumu
            sayfalar={gecerliOnizleme.sayfalar}
            formAnahtari={`${oturumId}:${gecerliOnizleme.form_id}`}
            isaretler={formEslesme ? [] : sayfaIsaretleri}
            okunanlar={formEslesme ? [] : okunanIsaretler}
            seciliAnahtar={seciliKey}
            onSec={sayfadanSec}
            ust={
              gecerliOnizleme.form_okundu && gecerliOnizleme.eksik_sayfalar.length > 0
                ? `Taramada ${gecerliOnizleme.eksik_sayfalar.join(", ")}. sayfa yok`
                : undefined
            }
          />
        ) : (
          <div className="flex h-full items-center justify-center bg-muted text-sm text-muted-foreground">
            {onizlemeYok ? "Bu taramanın sayfaları gösterilemiyor." : kuyrukHazir ? <Loader2 className="size-5 animate-spin" aria-label="Sayfa yükleniyor" /> : null}
          </div>
        )}
      </section>
    </div>
  );
}

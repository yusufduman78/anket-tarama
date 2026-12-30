import { useEffect, useId, useRef, useState } from "react";
import type { KuyrukKarti, TopluElYazisiYaniti } from "../../api";
import { kisaGerekce } from "../../gerekceler";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "../ui/dialog";
import { BenzerAdlar } from "./BenzerAdlar";

interface Props {
  formId: string;
  kartlar: KuyrukKarti[];
  devreDisi: boolean;
  onKaydet: (yanitlar: TopluElYazisiYaniti[], acilisUtc: string) => Promise<void>;
}

interface Yanit extends TopluElYazisiYaniti {
  etiket: string;
  gerekce: string | null;
  yakinAdaylar: string[];
  goruntu: string;
  goruntuDurumu: "bekliyor" | "hazır" | "hata";
  dahil: boolean;
}

export function TopluElYazisi({ formId, kartlar, devreDisi, onKaydet }: Props) {
  const [acik, setAcik] = useState(false);
  const [yanitlar, setYanitlar] = useState<Yanit[]>([]);
  const [hata, setHata] = useState<string | null>(null);
  const [listeSonuGoruldu, setListeSonuGoruldu] = useState(false);
  const liste = useRef<HTMLUListElement>(null);
  const listeSonu = useRef<HTMLLIElement>(null);
  const uyarilarId = useId();
  const acilis = useRef("");
  const kayitSuruyor = useRef(false);
  const adaylar = kartlar.filter((k) => (
    (k.soru_turu === "kisa_yazi" || k.soru_turu === "acik_uclu") &&
    k.durum === "okunabilir" && k.kirpim_url && (k.norm_deger || k.ham_deger)?.trim()
  ));
  const secilenler = yanitlar.filter((y) => y.dahil && y.goruntuDurumu !== "hata");
  const goruntulerHazir = secilenler.length > 0 && secilenler.every((y) => y.goruntuDurumu === "hazır");
  const kaydedilebilir = listeSonuGoruldu && goruntulerHazir && secilenler.every((y) => y.son_deger.trim());

  useEffect(() => {
    if (!acik || !goruntulerHazir || listeSonuGoruldu || !liste.current || !listeSonu.current) return;
    const gozlemci = new IntersectionObserver(([kayit]) => {
      if (kayit.isIntersecting) setListeSonuGoruldu(true);
    }, { root: liste.current });
    gozlemci.observe(listeSonu.current);
    return () => gozlemci.disconnect();
  }, [acik, goruntulerHazir, listeSonuGoruldu]);

  const acikDegisti = (yeni: boolean) => {
    if (kayitSuruyor.current) return;
    if (yeni) {
      acilis.current = new Date().toISOString();
      setHata(null);
      setListeSonuGoruldu(false);
      setYanitlar(adaylar.map((k) => {
        const deger = (k.norm_deger || k.ham_deger || "").trim();
        return {
          alan_kodu: k.alan_kodu, beklenen_oneri: deger, son_deger: deger,
          etiket: k.soru_metni || k.alan_kodu, goruntu: k.kirpim_url!,
          gerekce: kisaGerekce(k.inceleme_gerekcesi),
          yakinAdaylar: k.soru_turu === "kisa_yazi" ? k.yakin_adaylar ?? [] : [],
          goruntuDurumu: "bekliyor", dahil: true,
        };
      }));
    }
    setAcik(yeni);
  };

  const guncelle = (kod: string, yeni: Partial<Yanit>) => {
    setYanitlar((liste) => liste.map((y) => y.alan_kodu === kod ? { ...y, ...yeni } : y));
  };

  const kaydet = async () => {
    if (!kaydedilebilir || devreDisi || kayitSuruyor.current) return;
    kayitSuruyor.current = true;
    setHata(null);
    try {
      await onKaydet(secilenler.map(({ alan_kodu, beklenen_oneri, son_deger }) => ({
        alan_kodu, beklenen_oneri, son_deger,
      })), acilis.current);
      setAcik(false);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Kararlar kaydedilemedi.");
    } finally {
      kayitSuruyor.current = false;
    }
  };

  if (!acik && adaylar.length === 0) return null;
  return (
    <Dialog open={acik} onOpenChange={acikDegisti}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm" className="ml-2" disabled={devreDisi}>El yazılarını birlikte incele</Button>
      </DialogTrigger>
      <DialogContent className="max-h-[90dvh] grid-rows-[auto_minmax(0,1fr)_auto] sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle>El yazısı inceleme · {formId}</DialogTitle>
          <DialogDescription>
            Her görüntüyü yanındaki metinle karşılaştırın. Emin olmadığınız alanın seçimini kaldırın.
            {" "}Kaydetmek için listenin sonuna kadar ilerleyin.
          </DialogDescription>
        </DialogHeader>
        <ul ref={liste} tabIndex={0} aria-label="İncelenecek el yazısı yanıtları"
          className="space-y-3 overflow-y-auto pr-2">
          {yanitlar.map((y) => (
            <li key={y.alan_kodu} className="grid gap-2 rounded-lg border border-border p-3 sm:grid-cols-2">
              <div>
                <label className="mb-2 flex items-start gap-2 text-sm font-medium">
                  <input type="checkbox" checked={y.dahil && y.goruntuDurumu !== "hata"}
                    disabled={devreDisi || y.goruntuDurumu === "hata"}
                    onChange={(e) => guncelle(y.alan_kodu, { dahil: e.target.checked })} />
                  {y.etiket}
                </label>
                <img src={y.goruntu} alt={`${y.etiket} · kâğıttaki yanıt`} className="max-h-48 w-full object-contain object-left"
                  onLoad={() => guncelle(y.alan_kodu, { goruntuDurumu: "hazır" })}
                  onError={() => guncelle(y.alan_kodu, { goruntuDurumu: "hata" })} />
                {y.goruntuDurumu === "hata" && <p className="text-sm text-destructive">Görüntü açılamadı. Alan incelemede kalacak.</p>}
              </div>
              <div className="flex min-w-0 flex-col gap-2">
                {y.gerekce && (
                  <p id={`${uyarilarId}-${y.alan_kodu}`}
                    className="self-start rounded-md bg-vurgu-zemin px-2 py-1 text-sm font-medium text-vurgu-yazi">
                    {y.gerekce}
                  </p>
                )}
                <BenzerAdlar adaylar={y.yakinAdaylar} deger={y.son_deger}
                  devreDisi={devreDisi || !y.dahil || y.goruntuDurumu !== "hazır"}
                  onSec={(ad) => guncelle(y.alan_kodu, { son_deger: ad })} />
                <textarea aria-label={`${y.etiket} · kaydedilecek metin`}
                  aria-describedby={y.gerekce ? `${uyarilarId}-${y.alan_kodu}` : undefined}
                  value={y.son_deger} rows={3} disabled={devreDisi || !y.dahil || y.goruntuDurumu === "hata"}
                  onChange={(e) => guncelle(y.alan_kodu, { son_deger: e.target.value })}
                  className="rounded-md border border-input bg-background px-3 py-2 text-sm" />
              </div>
            </li>
          ))}
          <li ref={listeSonu} aria-hidden="true" className="h-px" />
        </ul>
        <DialogFooter>
          {hata && <p role="alert" className="mr-auto text-sm text-destructive">{hata}</p>}
          <Button variant="outline" onClick={() => acikDegisti(false)} disabled={devreDisi}>Vazgeç</Button>
          <Button onClick={kaydet} disabled={devreDisi || !kaydedilebilir}>
            {devreDisi ? "Kaydediliyor…" : `${secilenler.length} yanıtı onayla ve kaydet`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

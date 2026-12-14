import { CircleAlert, CircleCheck, Loader2, Lock } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { type Ayarlar, type AyarMotoru, type ElYazisiDurum, ayarlariKaydet, elYazisiDurumuGetir } from "../api";
import { cn } from "../lib/utils";
import { Button } from "./ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "./ui/card";
import { Label } from "./ui/label";

const SECENEKLER: { motor: AyarMotoru; ad: string; not: string }[] = [
  { motor: "hibrit", ad: "Otomatik", not: "Önerilen. Kısa cevaplar ve uzun metinler ayrı modelle okunur." },
  { motor: "ollama", ad: "Tek model", not: "Bütün el yazısı aynı modelle okunur. Daha az bellek kullanır." },
  { motor: "kirpma", ad: "Kapalı", not: "El yazısı okunmaz; incelemede siz girersiniz." },
];

function kuruluMu(kurulu: string[], ad: string): boolean {
  return kurulu.includes(ad) || (!ad.includes(":") && kurulu.includes(`${ad}:latest`));
}

/** Kurulu modeller listesi; kayıtlı model kurulu değilse o da "(kurulu değil)" notuyla eklenir. */
function ModelSecimi({ id, deger, kurulu, onDegis }: { id: string; deger: string; kurulu: string[]; onDegis: (m: string) => void }) {
  const secenekler = kuruluMu(kurulu, deger) ? kurulu : [deger, ...kurulu];
  return (
    <select
      id={id}
      value={deger}
      onChange={(e) => onDegis(e.target.value)}
      disabled={kurulu.length === 0}
      className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-60"
    >
      {secenekler.map((m) => (
        <option key={m} value={m}>
          {m}
          {kuruluMu(kurulu, m) ? "" : " (kurulu değil)"}
        </option>
      ))}
    </select>
  );
}

function esit(a: Ayarlar | null, b: Ayarlar | null): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

/** Ayarlar (#103): okuma tercihleri tek yerde; diğer ekranlar bunları sormaz. */
export function AyarlarEkrani() {
  const [durum, setDurum] = useState<ElYazisiDurum | null>(null);
  const [kayitli, setKayitli] = useState<Ayarlar | null>(null);
  const [taslak, setTaslak] = useState<Ayarlar | null>(null);
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

  useEffect(() => {
    let aktif = true;
    let zamanlayici: number | undefined;
    let deneme = 0;
    const sor = (ilk: boolean) =>
      elYazisiDurumuGetir()
        .then((d) => {
          if (!aktif) return;
          setDurum(d);
          if (ilk && d.ayarlar) {
            setKayitli(d.ayarlar);
            setTaslak(d.ayarlar);
          }
          // Uygulama Ollama'yı az önce başlattıysa hazır olana kadar birkaç saniyede bir yeniden sor.
          if (!d.ollama_erisilebilir && d.ollama_baslatiliyor && deneme++ < 15) {
            zamanlayici = window.setTimeout(() => sor(false), 2000);
          }
        })
        .catch((err) => aktif && setHata(err instanceof Error ? err.message : "Ayarlar alınamadı."));
    sor(true);
    return () => {
      aktif = false;
      window.clearTimeout(zamanlayici);
    };
  }, []);

  const degistir = (parca: Partial<Ayarlar>) => setTaslak((t) => (t ? { ...t, ...parca } : t));

  async function kaydet() {
    if (!taslak) return;
    setKaydediliyor(true);
    setHata(null);
    try {
      const { ayarlar } = await ayarlariKaydet(taslak);
      setKayitli(ayarlar);
      setTaslak(ayarlar);
      toast.success("Ayarlar kaydedildi", { description: "Sonraki taramalar bu ayarlarla okunur." });
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Ayarlar kaydedilemedi.");
    } finally {
      setKaydediliyor(false);
    }
  }

  const motor = taslak?.el_yazisi_motoru ?? "hibrit";
  const modelKullaniliyor = motor !== "kirpma";
  const gerekenler = !taslak
    ? []
    : motor === "hibrit"
      ? [taslak.kisa_model, taslak.acik_model]
      : motor === "ollama"
        ? [taslak.kisa_model]
        : [];
  const eksikler = durum ? gerekenler.filter((m) => !kuruluMu(durum.kurulu_modeller, m)) : [];

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h2 className="text-xl font-bold tracking-tight">Ayarlar</h2>

      {hata && (
        <p role="alert" className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
          {hata}
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle>El yazısı okuma</CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          {!taslak ? (
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Yükleniyor…
            </p>
          ) : (
            <>
              <fieldset className="grid gap-2 sm:grid-cols-3">
                <legend className="sr-only">El yazısı okuma biçimi</legend>
                {SECENEKLER.map((s) => (
                  <label
                    key={s.motor}
                    className={cn(
                      "cursor-pointer rounded-lg border p-3 transition-colors hover:bg-accent",
                      motor === s.motor ? "border-primary bg-accent ring-1 ring-primary" : "border-border",
                    )}
                  >
                    <input
                      type="radio"
                      name="el-yazisi-motoru"
                      value={s.motor}
                      checked={motor === s.motor}
                      onChange={() => degistir({ el_yazisi_motoru: s.motor })}
                      className="sr-only"
                    />
                    <span className="block text-sm font-semibold">{s.ad}</span>
                    <span className="mt-1 block text-xs text-muted-foreground">{s.not}</span>
                  </label>
                ))}
              </fieldset>

              {modelKullaniliyor && durum && (
                <div className="text-sm">
                  {!durum.ollama_erisilebilir && durum.ollama_baslatiliyor ? (
                    <p className="flex items-center gap-2 text-muted-foreground">
                      <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Okuyucu açılıyor…
                    </p>
                  ) : !durum.ollama_erisilebilir && durum.ollama_kurulu === false ? (
                    <p className="flex items-start gap-2 text-uyari">
                      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                      Bu bilgisayarda Ollama kurulu değil. Kurulana kadar el yazısını incelemede siz girersiniz.
                    </p>
                  ) : !durum.ollama_erisilebilir ? (
                    <p className="flex items-start gap-2 text-uyari">
                      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                      Okuyucu açılamadı. Uygulamayı yeniden başlatın; o zamana kadar el yazısını incelemede siz girersiniz.
                    </p>
                  ) : eksikler.length > 0 ? (
                    <div className="space-y-1.5 text-uyari">
                      <p className="flex items-start gap-2">
                        <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                        Eksik model var. Kurmak için terminalde çalıştırın:
                      </p>
                      {eksikler.map((m) => (
                        <code key={m} className="block rounded bg-muted px-2 py-1 font-mono text-xs text-foreground select-all">
                          ollama pull {m}
                        </code>
                      ))}
                    </div>
                  ) : (
                    <p className="flex items-center gap-2 text-basari">
                      <CircleCheck className="size-4" aria-hidden="true" /> Okuyucu hazır.
                    </p>
                  )}
                </div>
              )}

              {modelKullaniliyor && (
                <label className="flex cursor-pointer items-start gap-3 text-sm">
                  <input
                    type="checkbox"
                    checked={taslak.turkce_duzeltme}
                    onChange={(e) => degistir({ turkce_duzeltme: e.target.checked })}
                    className="mt-0.5 size-4 accent-primary"
                  />
                  <span>
                    <span className="font-medium">Yazım düzeltmesi öner</span>
                    <span className="block text-xs text-muted-foreground">
                      Kısa cevaplarda Türkçe düzeltme önerisi gösterilir; okunan metin değişmez. Okumayı yavaşlatır.
                    </span>
                  </span>
                </label>
              )}

              {modelKullaniliyor && (
                <details className="group rounded-lg border border-border">
                  <summary className="cursor-pointer px-3 py-2 text-sm font-medium text-muted-foreground hover:text-foreground">
                    Modeller
                  </summary>
                  <div className="grid gap-4 border-t border-border p-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="kisa-model">{motor === "hibrit" ? "Kısa cevaplar" : "Model"}</Label>
                      <ModelSecimi
                        id="kisa-model"
                        deger={taslak.kisa_model}
                        kurulu={durum?.kurulu_modeller ?? []}
                        onDegis={(m) => degistir({ kisa_model: m })}
                      />
                    </div>
                    {motor === "hibrit" && (
                      <div className="space-y-1.5">
                        <Label htmlFor="acik-model">Uzun metinler</Label>
                        <ModelSecimi
                          id="acik-model"
                          deger={taslak.acik_model}
                          kurulu={durum?.kurulu_modeller ?? []}
                          onDegis={(m) => degistir({ acik_model: m })}
                        />
                      </div>
                    )}
                    {durum && (
                      <Button
                        type="button"
                        variant="link"
                        size="sm"
                        className="justify-start px-0 sm:col-span-2"
                        onClick={() =>
                          degistir({ kisa_model: durum.varsayilan_kisa_model, acik_model: durum.varsayilan_acik_model })
                        }
                      >
                        Varsayılan modellere dön
                      </Button>
                    )}
                  </div>
                </details>
              )}

              <div className="flex justify-end">
                <Button type="button" onClick={kaydet} disabled={kaydediliyor || esit(taslak, kayitli)}>
                  {kaydediliyor && <Loader2 className="animate-spin" aria-hidden="true" />}
                  Kaydet
                </Button>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <Lock className="size-4" aria-hidden="true" />
        Formlar yalnız bu bilgisayarda işlenir; internete gönderilmez.
      </p>
    </div>
  );
}

import { Check, CheckCircle2, HelpCircle, ImageOff, RefreshCw, Slash } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { type IncelemeOzeti, kararGonder, kuyrukGetir, type KuyrukKarti, type OturumMeta } from "../api";
import { gerekceMetni } from "../gerekceler";
import { FormOkunmadi } from "./FormOkunmadi";

interface Props {
  oturumId: string | null;
  onOzetGuncellendi: (ozet: IncelemeOzeti) => void;
  onSonuclaraGit: () => void;
  onYenidenOkundu: (eskiOturumId: string, yeni: OturumMeta) => void;
  onSayfalaraBak: () => void;
}

const SECENEKLI_TURLER = new Set(["olcek", "tek_secim", "evet_hayir", "coklu_secim"]);
const COKLU_TURLER = new Set(["coklu_secim"]);
const ONCELIK_ETIKETLERI: Record<number, string> = {
  1: "1 · Sayfa / Form",
  2: "2 · Ölçek / Seçenekli",
  3: "3 · Kısa Yazı / Sayı",
  4: "4 · Açık Uçlu",
};

export function IncelemeEkrani({
  oturumId,
  onOzetGuncellendi,
  onSonuclaraGit,
  onYenidenOkundu,
  onSayfalaraBak,
}: Props) {
  const [operator, setOperator] = useState<string>("yerel_operator");
  const [seciliOncelik, setSeciliOncelik] = useState<number | null>(null);
  const [kuyruk, setKuyruk] = useState<KuyrukKarti[]>([]);
  const [ozet, setOzet] = useState<IncelemeOzeti | null>(null);
  const [metinDeger, setMetinDeger] = useState<string>("");
  const [cokluSecim, setCokluSecim] = useState<string[]>([]);
  const [yukleniyor, setYukleniyor] = useState<boolean>(false);
  const [kaydediliyor, setKaydediliyor] = useState<boolean>(false);
  const [mesaj, setMesaj] = useState<{ tur: "bilgi" | "hata"; yazi: string } | null>(null);

  const yukle = useCallback(async () => {
    if (!oturumId) return;
    setYukleniyor(true);
    setMesaj(null);
    try {
      const veri = await kuyrukGetir(oturumId, seciliOncelik);
      setKuyruk(veri.kuyruk);
      setOzet(veri.ozet);
      onOzetGuncellendi(veri.ozet);
    } catch (err) {
      setMesaj({
        tur: "hata",
        yazi: err instanceof Error ? err.message : "İnceleme kuyruğu yüklenemedi.",
      });
    } finally {
      setYukleniyor(false);
    }
  }, [oturumId, seciliOncelik, onOzetGuncellendi]);

  useEffect(() => {
    yukle();
  }, [yukle]);

  const kart = kuyruk[0] ?? null;

  useEffect(() => {
    if (!kart) {
      setMetinDeger("");
      setCokluSecim([]);
      return;
    }
    const baslangic = kart.norm_deger ?? kart.ham_deger ?? "";
    setMetinDeger(baslangic);
    if (COKLU_TURLER.has(kart.soru_turu) && baslangic) {
      setCokluSecim(baslangic.split(";").map((s) => s.trim()).filter(Boolean));
    } else {
      setCokluSecim([]);
    }
  }, [kart]);

  const gonderKarar = useCallback(
    async (islem: string, sonDeger: string | null = null) => {
      if (!oturumId || !kart || kaydediliyor) return;
      setKaydediliyor(true);
      setMesaj(null);
      try {
        const veri = await kararGonder(oturumId, {
          form_id: kart.form_id,
          alan_kodu: kart.alan_kodu,
          islem,
          operator: operator.trim() || "yerel_operator",
          son_deger: sonDeger,
        });
        setOzet(veri.ozet);
        onOzetGuncellendi(veri.ozet);
        setMesaj({
          tur: "bilgi",
          yazi: `${kart.alan_kodu} kaydedildi (${islem}${sonDeger ? `: ${sonDeger}` : ""}).`,
        });
        const guncelKuyruk = await kuyrukGetir(oturumId, seciliOncelik);
        setKuyruk(guncelKuyruk.kuyruk);
      } catch (err) {
        setMesaj({
          tur: "hata",
          yazi: err instanceof Error ? err.message : "Karar kaydedilemedi.",
        });
      } finally {
        setKaydediliyor(false);
      }
    },
    [oturumId, kart, kaydediliyor, operator, onOzetGuncellendi, seciliOncelik],
  );

  const formEslesmeKarti = kart?.alan_kodu === "FORM_ESLESME";
  const secenekler = useMemo(() => {
    if (!kart || formEslesmeKarti || !SECENEKLI_TURLER.has(kart.soru_turu)) return [];
    return kart.secenekler ?? [];
  }, [kart, formEslesmeKarti]);

  const cokluMod = Boolean(kart && COKLU_TURLER.has(kart.soru_turu) && !formEslesmeKarti);

  useEffect(() => {
    function tusDinle(e: KeyboardEvent) {
      if (!kart || kaydediliyor) return;
      const hedef = e.target as HTMLElement | null;
      const yaziAlani =
        hedef?.tagName === "INPUT" || hedef?.tagName === "TEXTAREA" || hedef?.tagName === "SELECT";

      if (e.key === "Enter" && !e.shiftKey) {
        if (yaziAlani && hedef?.id === "operator-ad") return;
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

      if (!formEslesmeKarti && /^[1-9]$/.test(e.key) && secenekler.length > 0) {
        const idx = Number(e.key) - 1;
        if (idx < secenekler.length) {
          e.preventDefault();
          const kod = secenekler[idx].kod;
          if (cokluMod) {
            setCokluSecim((onceki) =>
              onceki.includes(kod) ? onceki.filter((k) => k !== kod) : [...onceki, kod],
            );
          } else {
            gonderKarar("duzelt", kod);
          }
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
  }, [kart, kaydediliyor, formEslesmeKarti, cokluMod, cokluSecim, metinDeger, secenekler, gonderKarar]);

  if (!oturumId) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
        Önce <strong>Tarama Yükle</strong> sekmesinden bir form okuyun veya mevcut bir oturum seçin.
      </div>
    );
  }

  const tamamlanan = ozet ? ozet.toplam - ozet.bekleyen : 0;
  const yuzde = ozet && ozet.toplam > 0 ? Math.round((tamamlanan / ozet.toplam) * 100) : 0;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setSeciliOncelik(null)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              seciliOncelik === null
                ? "bg-teal-700 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            Tümü ({ozet?.bekleyen ?? 0})
          </button>
          {[1, 2, 3, 4].map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setSeciliOncelik(p)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                seciliOncelik === p
                  ? "bg-teal-700 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {ONCELIK_ETIKETLERI[p]} ({ozet?.oncelik_dagilimi?.[String(p)] ?? 0})
            </button>
          ))}
        </div>

        <div className="flex items-center gap-3">
          <label htmlFor="operator-ad" className="text-xs font-medium text-slate-600">
            Operatör:
          </label>
          <input
            id="operator-ad"
            type="text"
            value={operator}
            onChange={(e) => setOperator(e.target.value)}
            className="w-36 rounded-lg border border-slate-300 px-2.5 py-1 text-xs text-slate-800"
          />
          <button
            type="button"
            onClick={yukle}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${yukleniyor ? "animate-spin" : ""}`} aria-hidden="true" />
            Yenile
          </button>
        </div>
      </div>

      {ozet && (
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3">
          <div className="mb-1.5 flex items-center justify-between text-xs font-medium text-slate-600">
            <span>
              Tamamlanan: {tamamlanan} / {ozet.toplam} alan ({ozet.bekleyen} bekliyor)
            </span>
            <span>%{yuzde}</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-teal-600 transition-all"
              style={{ width: `${yuzde}%` }}
            />
          </div>
        </div>
      )}

      {mesaj && (
        <div
          role={mesaj.tur === "hata" ? "alert" : "status"}
          aria-live="polite"
          className={`rounded-xl border px-4 py-2.5 text-sm ${
            mesaj.tur === "hata"
              ? "border-rose-200 bg-rose-50 text-rose-800"
              : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          {mesaj.yazi}
        </div>
      )}

      {!kart ? (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-8 text-center">
          <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" aria-hidden="true" />
          <h3 className="mt-3 text-lg font-semibold text-slate-900">
            {seciliOncelik ? `Öncelik ${seciliOncelik} kuyruğu tamamlandı` : "Tüm inceleme kuyruğu tamamlandı"}
          </h3>
          <p className="mt-1 text-sm text-slate-600">
            Katman A ve Katman B tablolarını inceleyip CSV olarak indirebilirsiniz.
          </p>
          <button
            type="button"
            onClick={onSonuclaraGit}
            className="mt-4 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
          >
            Sonuçlar & İndir Ekranına Geç
          </button>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-slate-900 px-2.5 py-0.5 text-xs font-semibold text-white">
                  {kart.alan_kodu}
                </span>
                <span className="rounded-md bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
                  Öncelik {kart.oncelik}
                </span>
                <span className="rounded-md bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                  Tür: {kart.soru_turu}
                </span>
              </div>
              <span className="text-xs text-slate-500">
                Form: {kart.form_id} · Sayfa: {kart.sayfa_no ?? "-"}
              </span>
            </div>

            {kart.soru_metni && (
              <p className="mb-3 rounded-lg bg-slate-50 px-3.5 py-2.5 text-sm font-medium text-slate-900">
                {kart.soru_metni}
              </p>
            )}

            <div className="mb-3 flex flex-wrap gap-3 text-xs text-slate-600">
              <span>
                <strong>Gerekçe:</strong> {gerekceMetni(kart.inceleme_gerekcesi) ?? "-"}
              </span>
              <span>
                <strong>Ham değer:</strong> {kart.ham_deger ?? "(boş)"}
              </span>
              {kart.norm_deger && (
                <span>
                  <strong>Öneri:</strong> {kart.norm_deger}
                </span>
              )}
              <span>
                <strong>Durum:</strong> {kart.durum}
              </span>
            </div>

            {kart.kirpim_url ? (
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-100 p-2">
                <img
                  src={kart.kirpim_url}
                  alt={`${kart.alan_kodu} kırpım görüntüsü`}
                  className="mx-auto max-h-96 w-full object-contain"
                />
              </div>
            ) : (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-500">
                Bu alan için kırpım görüntüsü mevcut değil ({kart.inceleme_gerekcesi ?? "görüntü yok"}).
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
            <h3 className="text-base font-semibold text-slate-900">İnsan Kararı</h3>

            {formEslesmeKarti ? (
              <div className="mt-3">
                <FormOkunmadi
                  key={oturumId}
                  oturumId={oturumId}
                  gerekce={kart.inceleme_gerekcesi}
                  onYenidenOkundu={onYenidenOkundu}
                  onSayfalaraBak={onSayfalaraBak}
                />
              </div>
            ) : secenekler.length > 0 ? (
              <div className="mt-3 space-y-3">
                <p className="text-xs text-slate-500">
                  {cokluMod
                    ? "Birden çok şık seçip Enter ile veya kaydet düğmesiyle onaylayın (kısayol: 1-9)."
                    : "Doğru şıkkı seçin (kısayol: 1-9) veya ham değeri Enter ile onaylayın."}
                </p>
                <div className="grid gap-2">
                  {secenekler.map((s, idx) => {
                    const secili = cokluMod
                      ? cokluSecim.includes(s.kod)
                      : metinDeger.trim() === s.kod;
                    return (
                      <button
                        key={s.kod}
                        type="button"
                        disabled={kaydediliyor}
                        onClick={() => {
                          if (cokluMod) {
                            setCokluSecim((onceki) =>
                              onceki.includes(s.kod)
                                ? onceki.filter((k) => k !== s.kod)
                                : [...onceki, s.kod],
                            );
                          } else {
                            gonderKarar("duzelt", s.kod);
                          }
                        }}
                        className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-left text-sm transition ${
                          secili
                            ? "border-teal-600 bg-teal-50 font-semibold text-teal-900"
                            : "border-slate-200 bg-white text-slate-800 hover:border-teal-400 hover:bg-slate-50"
                        }`}
                      >
                        <span>
                          <span className="mr-2 inline-block w-5 text-xs font-semibold text-slate-400">
                            {idx < 9 ? `[${idx + 1}]` : ""}
                          </span>
                          {s.etiket}
                        </span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                          {s.kod}
                        </span>
                      </button>
                    );
                  })}
                </div>

                {cokluMod && (
                  <button
                    type="button"
                    disabled={kaydediliyor || cokluSecim.length === 0}
                    onClick={() => gonderKarar("duzelt", cokluSecim.join(";"))}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-teal-700 px-3.5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
                  >
                    <Check className="h-4 w-4" aria-hidden="true" />
                    Seçilenleri Kaydet ({cokluSecim.join(";") || "yok"})
                  </button>
                )}

                {!cokluMod && kart.ham_deger && (
                  <button
                    type="button"
                    disabled={kaydediliyor}
                    onClick={() => gonderKarar("onayla", kart.ham_deger)}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-emerald-600 bg-emerald-50 px-3.5 py-2 text-sm font-semibold text-emerald-800 hover:bg-emerald-100"
                  >
                    <Check className="h-4 w-4" aria-hidden="true" />
                    Ham Değeri Onayla ({kart.ham_deger}) · Enter
                  </button>
                )}
              </div>
            ) : (
              <div className="mt-3 space-y-3">
                <label htmlFor="serbest-deger" className="block text-xs font-medium text-slate-700">
                  Okunan / Düzeltilen Değer
                </label>
                {kart.soru_turu === "acik_uclu" ? (
                  <textarea
                    id="serbest-deger"
                    rows={4}
                    value={metinDeger}
                    onChange={(e) => setMetinDeger(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900"
                    placeholder="El yazısı metnini girin..."
                  />
                ) : (
                  <input
                    id="serbest-deger"
                    type="text"
                    value={metinDeger}
                    onChange={(e) => setMetinDeger(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900"
                    placeholder={kart.soru_turu === "kutucuklu_sayi" ? "Örn. 2026" : "Değer girin..."}
                  />
                )}
                <div className="flex flex-wrap gap-2">
                  {kart.norm_deger && kart.norm_deger !== kart.ham_deger && (
                    <button
                      type="button"
                      disabled={kaydediliyor}
                      onClick={() => gonderKarar("duzelt", kart.norm_deger)}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-teal-600 bg-teal-50 px-3 py-2 text-xs font-semibold text-teal-900 hover:bg-teal-100"
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      Öneriyi Onayla ({kart.norm_deger})
                    </button>
                  )}
                  {kart.ham_deger && (
                    <button
                      type="button"
                      disabled={kaydediliyor}
                      onClick={() => gonderKarar("onayla", kart.ham_deger)}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-emerald-600 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      Ham Değeri Onayla
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={kaydediliyor || !metinDeger.trim()}
                    onClick={() => gonderKarar("duzelt", metinDeger.trim())}
                    className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-teal-700 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
                  >
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    Kaydet (Enter)
                  </button>
                </div>
              </div>
            )}

            {!formEslesmeKarti && (
              <div className="mt-5 border-t border-slate-200 pt-4">
                <p className="mb-2 text-xs font-medium text-slate-500">Özel Durum İşlemleri</p>
                <div className="grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    disabled={kaydediliyor}
                    onClick={() => gonderKarar("bos")}
                    className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-300 px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Slash className="h-3.5 w-3.5" aria-hidden="true" />
                    Boş (B)
                  </button>
                  <button
                    type="button"
                    disabled={kaydediliyor}
                    onClick={() => gonderKarar("okunaksiz")}
                    className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-300 px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Okunaksız (O)
                  </button>
                  <button
                    type="button"
                    disabled={kaydediliyor}
                    onClick={() => gonderKarar("goruntu_eksik")}
                    className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-300 px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <ImageOff className="h-3.5 w-3.5" aria-hidden="true" />
                    Eksik (G)
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

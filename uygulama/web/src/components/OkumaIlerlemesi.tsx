import { useEffect, useState } from "react";
import type { OkumaIlerlemesi as Ilerleme } from "../api";
import { cn } from "../lib/utils";

const ASAMA_ADLARI: Record<Ilerleme["asama"], string> = {
  hizalama: "Sayfalar hizalanıyor, işaretler okunuyor",
  el_yazisi: "El yazısı alanları okunuyor",
  kaydetme: "Sonuçlar kaydediliyor",
};

/** Tek formun içindeki ilerleme (0–1); hizalama aşamasında süre bilinmez. */
function formIci(i: Ilerleme): number | null {
  if (i.asama === "el_yazisi" && i.el_yazisi_toplam > 0) {
    return 0.1 + (0.9 * Math.min(i.el_yazisi_tamamlanan, i.el_yazisi_toplam)) / i.el_yazisi_toplam;
  }
  return null;
}

/** Kabaca yüzde: çok formda tamamlanan formlar, tek formda aşama ve el yazısı sayacı. */
function yuzde(i: Ilerleme): number | null {
  if (i.asama === "kaydetme") return 97;
  const toplam = i.form_toplam ?? 1;
  if (toplam > 1) {
    const biten = Math.min(i.form_tamamlanan ?? 0, toplam);
    return Math.min(95, Math.round((95 * (biten + (formIci(i) ?? 0))) / toplam));
  }
  const ic = formIci(i);
  return ic === null ? null : Math.round(95 * ic);
}

function gecenSure(baslangic: string, simdi: number): string {
  const sn = Math.max(0, Math.round((simdi - Date.parse(baslangic)) / 1000));
  const dk = Math.floor(sn / 60);
  return dk > 0 ? `${dk} dk ${sn % 60} sn` : `${sn} sn`;
}

/** Arka planda süren okumanın aşaması, ilerleme çubuğu ve geçen süre (#106). */
export function OkumaIlerlemesi({ ilerleme, kucuk = false }: { ilerleme: Ilerleme | undefined; kucuk?: boolean }) {
  const [simdi, setSimdi] = useState(() => Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setSimdi(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);

  const oran = ilerleme ? yuzde(ilerleme) : null;
  const etiket = ilerleme ? ASAMA_ADLARI[ilerleme.asama] : "Okuma başlatılıyor";
  const formToplam = ilerleme?.form_toplam ?? 1;
  const formSayaci =
    ilerleme && formToplam > 1 && ilerleme.asama !== "kaydetme"
      ? `Form ${Math.min((ilerleme.form_tamamlanan ?? 0) + 1, formToplam)}/${formToplam}${ilerleme.form_id ? ` (${ilerleme.form_id})` : ""} · `
      : "";
  const sayac =
    ilerleme && ilerleme.el_yazisi_toplam > 0 && ilerleme.asama === "el_yazisi"
      ? ` · ${Math.min(ilerleme.el_yazisi_tamamlanan, ilerleme.el_yazisi_toplam)}/${ilerleme.el_yazisi_toplam} alan`
      : "";

  return (
    <div className={cn("space-y-1.5", kucuk && "space-y-1")}>
      <div className={cn("flex items-center justify-between gap-2 text-muted-foreground", kucuk ? "text-[11px]" : "text-xs")}>
        <span className="truncate">
          {formSayaci}
          {etiket}
          {sayac}
        </span>
        {ilerleme && <span className="shrink-0 tabular-nums">{gecenSure(ilerleme.baslangic_utc, simdi)}</span>}
      </div>
      <div
        role="progressbar"
        aria-label={etiket}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={oran ?? undefined}
        className={cn("relative overflow-hidden rounded-full bg-muted", kucuk ? "h-1" : "h-2")}
      >
        {oran === null ? (
          <div className="absolute inset-y-0 w-1/3 animate-[ilerleme-kayan_1.4s_ease-in-out_infinite] rounded-full bg-primary/70" />
        ) : (
          <div className="h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${oran}%` }} />
        )}
      </div>
    </div>
  );
}

import { AlertTriangle, Loader2, RefreshCw } from "lucide-react";
import { useState } from "react";
import { type OturumMeta, tekKisiOlarakYenidenOku } from "../api";
import { gerekceMetni } from "../gerekceler";

interface Props {
  oturumId: string;
  gerekce: string | null;
  onYenidenOkundu: (eskiOturumId: string, yeni: OturumMeta) => void;
  /** Verilirse kullanıcı onaylamadan önce sayfalara bakabilir. */
  onSayfalaraBak?: () => void;
  /** Çok formlu oturumda yeniden okuma yapılamaz; sayfa onayı yüklemede verilir (#106). */
  cokFormlu?: boolean;
}

/** Form okunmadığında nedenini söyler; yalnız sayfa onayı eksikse onaylayıp yeniden okutur. */
export function FormOkunmadi({ oturumId, gerekce, onYenidenOkundu, onSayfalaraBak, cokFormlu = false }: Props) {
  const [okunuyor, setOkunuyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

  const yenidenOku = async () => {
    setOkunuyor(true);
    setHata(null);
    try {
      const { oturum, ozet } = await tekKisiOlarakYenidenOku(oturumId);
      onYenidenOkundu(oturumId, { ...oturum, ozet });
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Form yeniden okunamadı.");
      setOkunuyor(false);
    }
  };

  return (
    <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <p className="flex items-start gap-2">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span>
          <strong>Form okunmadı.</strong> {gerekceMetni(gerekce)}
        </span>
      </p>
      {gerekce === "belirsiz_eslesme" && cokFormlu ? (
        <p className="mt-2">
          Bu oturumda birden çok form var. Hangi sayfanın kime ait olduğunu Okuma Önizleme&apos;de kontrol
          edin. Form Bas&apos;tan numaralı basılan formlarda sayfalar kendiliğinden eşleşir.
        </p>
      ) : gerekce === "belirsiz_eslesme" ? (
        <div className="mt-3 space-y-3">
          <p>
            PDF&apos;teki bütün sayfalar tek kişinin formuysa onaylayın. Emin değilseniz önce sayfalara bakın; farklı
            kişilerin sayfaları birleşirse sonuç yanlış olur.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={yenidenOku}
              disabled={okunuyor}
              className="inline-flex items-center gap-2 rounded-lg bg-marka-700 px-4 py-2 font-semibold text-white hover:bg-marka-800 disabled:bg-slate-400"
            >
              {okunuyor ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
              )}
              {okunuyor ? "Okunuyor…" : "Evet, tek kişinin; yeniden oku"}
            </button>
            {onSayfalaraBak && (
              <button
                type="button"
                onClick={onSayfalaraBak}
                className="rounded-lg border border-amber-400 bg-white px-4 py-2 font-semibold hover:bg-amber-100"
              >
                Sayfalara bak
              </button>
            )}
          </div>
        </div>
      ) : (
        <p className="mt-2">Sorunu giderip PDF&apos;i Tara ekranından yeniden yükleyin.</p>
      )}
      {hata && <p className="mt-2 font-semibold text-rose-800">{hata}</p>}
    </div>
  );
}

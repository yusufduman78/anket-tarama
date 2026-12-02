import { Blocks, ExternalLink } from "lucide-react";
import type { EklentiTanimi } from "../api";

interface Props {
  eklenti: EklentiTanimi;
}

export function EklentiAlani({ eklenti }: Props) {
  return (
    <section className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="rounded-xl bg-teal-50 p-2.5 text-teal-700">
            <Blocks className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">{eklenti.baslik}</h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Issue #{eklenti.issue} · @{eklenti.sorumlu}
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">{eklenti.aciklama}</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
          API & Sekme Bağlantısı Hazır (#75)
        </span>
      </div>

      <div className="mt-6 grid gap-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700 sm:grid-cols-2">
        <div>
          <h3 className="font-semibold text-slate-900">Frontend Kayıt Noktası</h3>
          <p className="mt-1">
            <code>uygulama/web/src/eklentiler.ts</code> içindeki <code>{eklenti.id}</code> sekme
            kimliği üzerinden doğrudan bileşen bağlanabilir.
          </p>
        </div>
        <div>
          <h3 className="font-semibold text-slate-900">Backend API Sözleşmesi</h3>
          <p className="mt-1">
            <code>uygulama/api/sunucu.py</code> içinde <code>GET /api/saglik</code> eklenti
            listesi sunar; yeni uç noktalar <code>/api/*</code> altında FastAPI rotası olarak eklenir.
          </p>
        </div>
      </div>

      <p className="mt-4 inline-flex items-center gap-1.5 text-xs text-slate-500">
        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
        Bu alan #76 geliştirme dalı birleştirildiğinde görsel şablon düzenleyici ve form üzeri renkli kutu
        önizlemesiyle doldurulacaktır.
      </p>
    </section>
  );
}

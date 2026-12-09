import { CircleAlert, Loader2 } from "lucide-react";
import { type OturumMeta, oturumEtiketi } from "../api";
import { OkumaIlerlemesi } from "./OkumaIlerlemesi";
import { Button } from "./ui/button";

/** Okuması bitmemiş veya başarısız oturumda inceleme, sonuç ve önizleme ekranlarının yerine gösterilir (#106). */
export function OkumaBekleniyor({ oturum, onYuklemeyeDon }: { oturum: OturumMeta; onYuklemeyeDon: () => void }) {
  const suruyor = oturum.okuma_durumu === "okunuyor";
  return (
    <div className="mx-auto max-w-xl rounded-xl border border-border bg-card p-6 shadow-xs">
      <div className="mb-4 flex items-start gap-3">
        {suruyor ? (
          <Loader2 className="mt-0.5 size-5 shrink-0 animate-spin text-primary" aria-hidden="true" />
        ) : (
          <CircleAlert className="mt-0.5 size-5 shrink-0 text-destructive" aria-hidden="true" />
        )}
        <div className="min-w-0">
          <h2 className="font-semibold text-foreground">
            {suruyor ? `${oturumEtiketi(oturum)} okunuyor` : `${oturumEtiketi(oturum)} okunamadı`}
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {suruyor
              ? "Okuma bitince inceleme ve sonuçlar bu ekranda açılır. Bu sırada başka sekmelerde çalışabilirsiniz."
              : (oturum.okuma_hatasi ?? "Okuma tamamlanamadı.") +
                " Oturumu Yükle ekranından silip taramayı yeniden yükleyebilirsiniz."}
          </p>
        </div>
      </div>
      {suruyor && <OkumaIlerlemesi ilerleme={oturum.ilerleme} />}
      <Button variant="outline" size="sm" className="mt-4" onClick={onYuklemeyeDon}>
        Yükle ekranına dön
      </Button>
    </div>
  );
}

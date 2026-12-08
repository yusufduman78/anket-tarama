import type * as React from "react";
import { useEffect, useMemo, useRef } from "react";
import type { KuyrukKarti } from "../../api";
import { gerekceMetni, gerekceOnemi, ONEM_ETIKETLERI } from "../../gerekceler";
import { cn } from "../../lib/utils";
import { Badge } from "../ui/badge";

export const ONCELIK_ETIKETLERI: Record<number, string> = {
  1: "Sayfa / Form",
  2: "Ölçek / Seçenekli",
  3: "Kısa Yazı / Sayı",
  4: "Açık Uçlu",
};

/** Kuyruktaki bir alanın oturum içindeki tekil anahtarı. */
export const kartAnahtari = (k: Pick<KuyrukKarti, "form_id" | "alan_kodu">) => `${k.form_id}\u0000${k.alan_kodu}`;

interface Props {
  /** Bekleyen alanların tamamı (filtre sayıları için). */
  tumKartlar: KuyrukKarti[];
  /** Filtrelenmiş ve sıralı liste. */
  kartlar: KuyrukKarti[];
  seciliAnahtar: string | null;
  onSec: (anahtar: string) => void;
  oncelikFiltre: number | null;
  onOncelikFiltre: (p: number | null) => void;
  gerekceFiltre: string | null;
  onGerekceFiltre: (g: string | null) => void;
  /** Çok formlu oturumda form süzgeci (#106). */
  formFiltre: string | null;
  onFormFiltre: (f: string | null) => void;
}

export function AlanListesi({
  tumKartlar,
  kartlar,
  seciliAnahtar,
  onSec,
  oncelikFiltre,
  onOncelikFiltre,
  gerekceFiltre,
  onGerekceFiltre,
  formFiltre,
  onFormFiltre,
}: Props) {
  const liste = useRef<HTMLDivElement>(null);
  const formSayilari = useMemo(() => {
    const sayac = new Map<string, number>();
    for (const k of tumKartlar) sayac.set(k.form_id, (sayac.get(k.form_id) ?? 0) + 1);
    // Kuyruk önceliğe göre sıralı gelir; form listesi doğal sırayla (form-2 < form-10) gösterilir.
    return [...sayac.entries()].sort((a, b) => a[0].localeCompare(b[0], "tr", { numeric: true }));
  }, [tumKartlar]);
  const cokForm = formSayilari.length > 1;

  // Öncelik sayıları seçili formun kartlarından hesaplanır.
  const formKartlari = useMemo(
    () => (formFiltre === null ? tumKartlar : tumKartlar.filter((k) => k.form_id === formFiltre)),
    [tumKartlar, formFiltre],
  );
  const oncelikSayilari = useMemo(() => {
    const sayac: Record<number, number> = { 1: 0, 2: 0, 3: 0, 4: 0 };
    for (const k of formKartlari) sayac[k.oncelik] = (sayac[k.oncelik] ?? 0) + 1;
    return sayac;
  }, [formKartlari]);

  const gerekceler = useMemo(() => {
    const sayac = new Map<string, number>();
    for (const k of tumKartlar) {
      if (oncelikFiltre !== null && k.oncelik !== oncelikFiltre) continue;
      if (formFiltre !== null && k.form_id !== formFiltre) continue;
      const g = k.inceleme_gerekcesi ?? "";
      sayac.set(g, (sayac.get(g) ?? 0) + 1);
    }
    return [...sayac.entries()].sort((a, b) => b[1] - a[1]);
  }, [tumKartlar, oncelikFiltre, formFiltre]);

  const gruplar = useMemo(() => {
    const g = new Map<number, KuyrukKarti[]>();
    for (const k of kartlar) {
      if (!g.has(k.oncelik)) g.set(k.oncelik, []);
      g.get(k.oncelik)!.push(k);
    }
    return [...g.entries()].sort((a, b) => a[0] - b[0]);
  }, [kartlar]);

  useEffect(() => {
    liste.current?.querySelector('[aria-current="true"]')?.scrollIntoView({ block: "nearest" });
  }, [seciliAnahtar]);

  return (
    <div className="flex min-h-0 flex-col rounded-xl border border-border bg-card shadow-xs">
      <div className="space-y-2 border-b border-border p-3">
        {cokForm && (
          <select
            aria-label="Forma göre süz"
            value={formFiltre ?? ""}
            onChange={(e) => onFormFiltre(e.target.value || null)}
            className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs font-medium text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            <option value="">Tüm formlar ({formSayilari.length})</option>
            {formSayilari.map(([f, n]) => (
              <option key={f} value={f}>
                {f} · {n} alan bekliyor
              </option>
            ))}
          </select>
        )}
        <div className="flex flex-wrap gap-1" role="group" aria-label="Önceliğe göre süz">
          <FiltreDugmesi secili={oncelikFiltre === null} onClick={() => onOncelikFiltre(null)}>
            Tümü <span className="tabular-nums">{formKartlari.length}</span>
          </FiltreDugmesi>
          {[1, 2, 3, 4].map((p) =>
            oncelikSayilari[p] ? (
              <FiltreDugmesi
                key={p}
                secili={oncelikFiltre === p}
                onClick={() => onOncelikFiltre(p)}
                title={ONCELIK_ETIKETLERI[p]}
              >
                {p} · {ONCELIK_ETIKETLERI[p].split(" ")[0]} <span className="tabular-nums">{oncelikSayilari[p]}</span>
              </FiltreDugmesi>
            ) : null,
          )}
        </div>
        {gerekceler.length > 1 && (
          <select
            aria-label="Gerekçeye göre süz"
            value={gerekceFiltre ?? ""}
            onChange={(e) => onGerekceFiltre(e.target.value || null)}
            className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            <option value="">Tüm gerekçeler</option>
            {gerekceler.map(([g, n]) => (
              <option key={g} value={g}>
                {(gerekceMetni(g || null) ?? "Gerekçesiz").replace(/\.$/, "")} ({n})
              </option>
            ))}
          </select>
        )}
      </div>

      <div ref={liste} className="min-h-0 flex-1 overflow-y-auto p-2" aria-label="Bekleyen alanlar">
        {kartlar.length === 0 && (
          <p className="px-2 py-6 text-center text-xs text-muted-foreground">Bu süzgeçte bekleyen alan yok.</p>
        )}
        {gruplar.map(([p, grup]) => (
          <section key={p} className="mb-2">
            <h4 className="sticky top-0 z-10 bg-card px-2 py-1 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              {p} · {ONCELIK_ETIKETLERI[p]} ({grup.length})
            </h4>
            <ul className="space-y-1">
              {grup.map((k) => {
                const anahtar = kartAnahtari(k);
                const secili = anahtar === seciliAnahtar;
                const onem = gerekceOnemi(k.inceleme_gerekcesi);
                return (
                  <li key={anahtar}>
                    <button
                      type="button"
                      aria-current={secili}
                      onClick={() => onSec(anahtar)}
                      className={cn(
                        "w-full rounded-lg border px-2.5 py-2 text-left transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50",
                        secili
                          ? "border-primary bg-accent text-accent-foreground"
                          : "border-transparent hover:border-border hover:bg-muted",
                      )}
                    >
                      <span className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-semibold">{k.alan_kodu}</span>
                        <Badge variant={onem} className="px-1.5 py-0 text-[10px]">
                          {ONEM_ETIKETLERI[onem]}
                        </Badge>
                      </span>
                      <span
                        className="mt-0.5 block truncate text-xs text-muted-foreground"
                        title={gerekceMetni(k.inceleme_gerekcesi) ?? undefined}
                      >
                        {cokForm && formFiltre === null && <span className="font-medium text-foreground">{k.form_id} · </span>}
                        {gerekceMetni(k.inceleme_gerekcesi) ?? k.soru_metni ?? "—"}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
      <p className="border-t border-border px-3 py-2 text-[11px] text-muted-foreground">
        ↑ ↓ ile alanlar arasında gezin.
      </p>
    </div>
  );
}

function FiltreDugmesi({
  secili,
  children,
  ...props
}: React.ComponentProps<"button"> & { secili: boolean }) {
  return (
    <button
      type="button"
      aria-pressed={secili}
      className={cn(
        "inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50",
        secili ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground hover:text-foreground",
      )}
      {...props}
    >
      {children}
    </button>
  );
}

import { Check, HelpCircle, ImageOff, Slash } from "lucide-react";
import type { KuyrukKarti, SecenekTanimi } from "../../api";
import { gerekceMetni, gerekceOnemi } from "../../gerekceler";
import { cn } from "../../lib/utils";
import { Alert, AlertDescription } from "../ui/alert";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Label } from "../ui/label";

interface Props {
  kart: KuyrukKarti;
  secenekler: SecenekTanimi[];
  cokluMod: boolean;
  metinDeger: string;
  onMetinDeger: (d: string) => void;
  cokluSecim: string[];
  onCokluSecimDegistir: (kod: string) => void;
  kaydediliyor: boolean;
  onKarar: (islem: string, sonDeger?: string | null) => void;
}

const ONEM_UYARI_SINIFI = { hata: "destructive", uyari: "uyari", bilgi: "default" } as const;

export function KararPaneli({
  kart,
  secenekler,
  cokluMod,
  metinDeger,
  onMetinDeger,
  cokluSecim,
  onCokluSecimDegistir,
  kaydediliyor,
  onKarar,
}: Props) {
  const onem = gerekceOnemi(kart.inceleme_gerekcesi);
  const gerekce = gerekceMetni(kart.inceleme_gerekcesi);

  return (
    <div className="space-y-4">
      {gerekce && (
        <Alert variant={ONEM_UYARI_SINIFI[onem]}>
          <AlertDescription className={onem === "bilgi" ? undefined : "text-foreground/80"}>{gerekce}</AlertDescription>
        </Alert>
      )}

      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        <dt className="text-muted-foreground">Okunan</dt>
        <dd className="font-medium break-words">{kart.ham_deger ?? <span className="text-muted-foreground">(boş)</span>}</dd>
        {kart.norm_deger && kart.norm_deger !== kart.ham_deger && (
          <>
            <dt className="text-muted-foreground">Öneri</dt>
            <dd className="font-medium break-words">{kart.norm_deger}</dd>
          </>
        )}
        <dt className="text-muted-foreground">Durum</dt>
        <dd>{kart.durum}</dd>
      </dl>

      {secenekler.length > 0 ? (
        <div className="space-y-2">
          <p className="text-xs text-muted-foreground">
            {cokluMod
              ? "Birden çok şık seçip Enter ile kaydedin (kısayol 1–9)."
              : "Doğru şıkkı seçin (kısayol 1–9); okunan değeri Enter ile onaylayın."}
          </p>
          <div className="grid gap-1.5">
            {secenekler.map((s, idx) => {
              const secili = cokluMod ? cokluSecim.includes(s.kod) : metinDeger.trim() === s.kod;
              return (
                <button
                  key={s.kod}
                  type="button"
                  disabled={kaydediliyor}
                  onClick={() => (cokluMod ? onCokluSecimDegistir(s.kod) : onKarar("duzelt", s.kod))}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-50",
                    secili
                      ? "border-primary bg-accent font-semibold text-accent-foreground"
                      : "border-border hover:border-primary/50 hover:bg-muted",
                  )}
                >
                  <kbd className="w-4 shrink-0 font-mono text-xs text-muted-foreground">{idx < 9 ? idx + 1 : ""}</kbd>
                  <span className="min-w-0 flex-1">{s.etiket}</span>
                  {s.etiket !== s.kod && (
                    <span className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">{s.kod}</span>
                  )}
                </button>
              );
            })}
          </div>
          {cokluMod ? (
            <Button
              className="w-full"
              disabled={kaydediliyor || cokluSecim.length === 0}
              onClick={() => onKarar("duzelt", cokluSecim.join(";"))}
            >
              <Check aria-hidden="true" />
              Seçilenleri kaydet ({cokluSecim.join(";") || "yok"}) · Enter
            </Button>
          ) : (
            kart.ham_deger && (
              <Button
                variant="outline"
                className="w-full"
                disabled={kaydediliyor}
                onClick={() => onKarar("onayla", kart.ham_deger)}
              >
                <Check aria-hidden="true" />
                Okunanı onayla ({kart.ham_deger}) · Enter
              </Button>
            )
          )}
        </div>
      ) : (
        <div className="space-y-2">
          <Label htmlFor="serbest-deger" className="text-xs">
            Doğru değer
          </Label>
          {kart.soru_turu === "acik_uclu" ? (
            <textarea
              id="serbest-deger"
              rows={5}
              value={metinDeger}
              onChange={(e) => onMetinDeger(e.target.value)}
              placeholder="El yazısı metnini girin…"
              className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
            />
          ) : (
            <Input
              id="serbest-deger"
              value={metinDeger}
              onChange={(e) => onMetinDeger(e.target.value)}
              placeholder={kart.soru_turu === "kutucuklu_sayi" ? "Örn. 2026" : "Değer girin…"}
            />
          )}
          <p className="text-[11px] text-muted-foreground">Enter kaydeder, Shift + Enter yeni satır açar.</p>
          <div className="flex flex-wrap gap-2">
            <Button
              className="flex-1"
              disabled={kaydediliyor || !metinDeger.trim()}
              onClick={() => onKarar("duzelt", metinDeger.trim())}
            >
              <Check aria-hidden="true" />
              Kaydet · Enter
            </Button>
            {kart.norm_deger && kart.norm_deger !== kart.ham_deger && (
              <Button variant="outline" className="flex-1" disabled={kaydediliyor} onClick={() => onKarar("duzelt", kart.norm_deger)}>
                Öneriyi onayla
              </Button>
            )}
            {kart.ham_deger && (
              <Button variant="outline" className="flex-1" disabled={kaydediliyor} onClick={() => onKarar("onayla", kart.ham_deger)}>
                Okunanı onayla
              </Button>
            )}
          </div>
        </div>
      )}

      <div className="border-t border-border pt-3">
        <p className="mb-2 text-xs font-medium text-muted-foreground">Değer yazılamıyorsa</p>
        <div className="grid grid-cols-3 gap-1.5">
          <Button variant="outline" size="sm" disabled={kaydediliyor} onClick={() => onKarar("bos")}>
            <Slash aria-hidden="true" />
            Boş <kbd className="font-mono text-muted-foreground">B</kbd>
          </Button>
          <Button variant="outline" size="sm" disabled={kaydediliyor} onClick={() => onKarar("okunaksiz")}>
            <HelpCircle aria-hidden="true" />
            Okunaksız <kbd className="font-mono text-muted-foreground">O</kbd>
          </Button>
          <Button variant="outline" size="sm" disabled={kaydediliyor} onClick={() => onKarar("goruntu_eksik")}>
            <ImageOff aria-hidden="true" />
            Eksik <kbd className="font-mono text-muted-foreground">G</kbd>
          </Button>
        </div>
      </div>
    </div>
  );
}

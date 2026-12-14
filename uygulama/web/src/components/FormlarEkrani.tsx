import { ArrowLeft, PenLine } from "lucide-react";
import { useState } from "react";
import type { SablonBilgisi } from "../api";
import { BaskiEkrani } from "./BaskiEkrani";
import { SablonStudyosu } from "./SablonStudyosu";
import { Button } from "./ui/button";

interface Props {
  sablonlar: SablonBilgisi[];
  onSablonKaydedildi: () => void;
}

/**
 * Formlar (#103): ana iş basmak; yeni form tasarlamak ikincil.
 * İki görünüm de takılı kalır, yalnız biri gösterilir; geri dönünce stüdyonun önizlemesi yeniden hesaplanmaz.
 */
export function FormlarEkrani({ sablonlar, onSablonKaydedildi }: Props) {
  const [gorunum, setGorunum] = useState<"bas" | "tasarla">("bas");
  const [seciliForm, setSeciliForm] = useState<string | undefined>();

  return (
    <>
      <div hidden={gorunum !== "bas"} className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold tracking-tight">Formlar</h2>
          <Button variant="outline" onClick={() => setGorunum("tasarla")}>
            <PenLine aria-hidden="true" />
            Yeni form tasarla
          </Button>
        </div>
        <BaskiEkrani sablonlar={sablonlar} seciliSablonId={seciliForm} onSablonSec={setSeciliForm} />
      </div>

      <div hidden={gorunum !== "tasarla"} className="space-y-4">
        <Button variant="ghost" size="sm" className="-ml-2" onClick={() => setGorunum("bas")}>
          <ArrowLeft aria-hidden="true" />
          Formlar
        </Button>
        <SablonStudyosu
          onSablonKaydedildi={onSablonKaydedildi}
          onBas={(id) => {
            setSeciliForm(id);
            setGorunum("bas");
          }}
        />
      </div>
    </>
  );
}

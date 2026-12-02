import type { EklentiTanimi } from "./api";

export type AnaSekmeId =
  | "yukle"
  | "inceleme"
  | "sonuclar"
  | "sablon-studyosu"
  | "okuma-onizleme";

export interface SekmeTanimi {
  id: AnaSekmeId;
  etiket: string;
  rozet?: string;
}

export const ANA_SEKMELER: SekmeTanimi[] = [
  { id: "yukle", etiket: "Tarama Yükle" },
  { id: "inceleme", etiket: "İnceleme (HITL)" },
  { id: "sonuclar", etiket: "Sonuçlar & İndir" },
  { id: "sablon-studyosu", etiket: "Şablon Stüdyosu", rozet: "#76" },
  { id: "okuma-onizleme", etiket: "Okuma Önizleme", rozet: "#76" },
];

export const VARSAYILAN_EKLENTILER: EklentiTanimi[] = [
  {
    id: "sablon-studyosu",
    baslik: "Şablon Stüdyosu",
    issue: 76,
    sorumlu: "BaranMata",
    durum: "hazirlaniyor",
    aciklama: "aday-v1 ve 7 soru türü için canlı PDF + geometri.json oluşturma ve önizleme ekranı.",
  },
  {
    id: "okuma-onizleme",
    baslik: "Okuma Önizleme",
    issue: 76,
    sorumlu: "BaranMata",
    durum: "hazirlaniyor",
    aciklama: "Hizalı form görüntüsü üzerinde renkli kutular, doluluk oranları, iz ve koridor ölçümleri.",
  },
];

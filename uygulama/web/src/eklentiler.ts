export type AnaSekmeId =
  | "yukle"
  | "inceleme"
  | "sonuclar"
  | "formlar"
  | "okuma-onizleme"
  | "ayarlar"; // başlıktaki düğmeyle açılır, sekme listesinde yok

export interface SekmeTanimi {
  id: AnaSekmeId;
  etiket: string;
}

export const ANA_SEKMELER: SekmeTanimi[] = [
  { id: "yukle", etiket: "Tara" },
  { id: "inceleme", etiket: "İnceleme (HITL)" },
  { id: "sonuclar", etiket: "Sonuçlar" },
  { id: "formlar", etiket: "Formlar" },
  { id: "okuma-onizleme", etiket: "Okuma Önizleme" },
];

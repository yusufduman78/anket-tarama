export type AnaSekmeId =
  | "yukle"
  | "inceleme"
  | "sonuclar"
  | "sablon-studyosu"
  | "form-bas"
  | "okuma-onizleme"
  | "ayarlar"; // başlıktaki düğmeyle açılır, sekme listesinde yok

export interface SekmeTanimi {
  id: AnaSekmeId;
  etiket: string;
}

export const ANA_SEKMELER: SekmeTanimi[] = [
  { id: "yukle", etiket: "Tara" },
  { id: "inceleme", etiket: "İnceleme (HITL)" },
  { id: "sonuclar", etiket: "Sonuçlar & İndir" },
  { id: "sablon-studyosu", etiket: "Şablon Stüdyosu" },
  { id: "form-bas", etiket: "Form Bas" },
  { id: "okuma-onizleme", etiket: "Okuma Önizleme" },
];

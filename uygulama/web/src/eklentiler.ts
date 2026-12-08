export type AnaSekmeId =
  | "yukle"
  | "inceleme"
  | "sonuclar"
  | "sablon-studyosu"
  | "form-bas"
  | "okuma-onizleme";

export interface SekmeTanimi {
  id: AnaSekmeId;
  etiket: string;
}

export const ANA_SEKMELER: SekmeTanimi[] = [
  { id: "yukle", etiket: "Tarama Yükle" },
  { id: "inceleme", etiket: "İnceleme (HITL)" },
  { id: "sonuclar", etiket: "Sonuçlar & İndir" },
  { id: "sablon-studyosu", etiket: "Şablon Stüdyosu" },
  { id: "form-bas", etiket: "Form Bas" },
  { id: "okuma-onizleme", etiket: "Okuma Önizleme" },
];

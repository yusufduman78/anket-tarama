import type { FormTanimi, Secenek, Soru } from "./api";

export type SoruGrubu = "ust_alanlar" | "olcek_sorulari" | "acik_uclu_sorular" | "ek_sorular";

export const SORU_GRUPLARI: SoruGrubu[] = ["ust_alanlar", "olcek_sorulari", "acik_uclu_sorular", "ek_sorular"];

const KOD_ONEKLERI: Record<string, string> = {
  kisa_yazi: "UST",
  olcek: "OLCEK",
  acik_uclu: "ACIK",
  evet_hayir: "EH",
  tek_secim: "TEK",
  coklu_secim: "COKLU",
  kutucuklu_sayi: "SAYI",
};

/** Üst bilgide seçenekler tek satırda yan yana basılır. */
export const UST_BILGI_EN_COK_SECENEK = 4;

export const secenekAdi = (s: Secenek): string => (typeof s === "string" ? s : s.etiket);

export const secenekAdiYaz = <S extends Secenek>(s: S, ad: string): S => (typeof s === "string" ? ad : { ...(s as object), etiket: ad }) as S;

/** Kodlu listeye kullanılmayan ilk kodla, düz listeye metin olarak boş seçenek ekler. */
export function secenekEkle<S extends Secenek>(secenekler: S[]): S[] {
  const kodlar = new Set(secenekler.map((s, i) => (typeof s === "string" ? String(i + 1) : String(s.kod))));
  if (secenekler.every((s) => typeof s === "string")) return [...secenekler, "" as S];
  let n = 1;
  while (kodlar.has(String(n))) n += 1;
  return [...secenekler, { kod: String(n), etiket: "" } as S];
}

const secenekGecerli = (s: unknown): s is Secenek =>
  typeof s === "string" || (typeof s === "object" && s !== null && typeof (s as { etiket?: unknown }).etiket === "string");

const BOS_FORM: Omit<FormTanimi, "sablon_kodu"> = {
  sablon_surumu: "yeni-form",
  nusha_kodu: true,
  baslik: "",
  yonerge: "Her soru için size en uygun kutuyu X ile işaretleyiniz.",
  ust_alanlar: [],
  olcek_basligi: "Katılım Düzeyi",
  olcek_secenekleri: ["Kesinlikle katılıyorum", "Katılıyorum", "Fikrim yok", "Katılmıyorum", "Kesinlikle katılmıyorum"],
  olcek_sorulari: [],
  acik_uclu_gizlilik_notu: "Lütfen bu alanlara ad, soyad veya öğrenci numarası yazmayınız.",
  acik_uclu_sorular: [],
  ek_sorular_basligi: "Ek Sorular",
  ek_sorular: [],
};

/** Hazır bir tanımdan (ya da boştan) yeni adla, boş kodla taslak açar. */
export function taslakAc(kaynak: Partial<FormTanimi> | null, kod: number): FormTanimi {
  return {
    ...structuredClone(BOS_FORM),
    ...structuredClone(kaynak ?? {}),
    sablon_surumu: kaynak?.sablon_surumu ? `${kaynak.sablon_surumu}-yeni` : BOS_FORM.sablon_surumu,
    sablon_kodu: kod,
    // Yeni formlar varsayılan olarak nüsha numaralı: karışık taramalar formlara ayrılabilsin (#105, #106).
    nusha_kodu: kaynak?.nusha_kodu ?? true,
  };
}

/** Kaydedilmiş bir taslağın beklenen yapıda olup olmadığı; eski ya da bozuk kayıt ekranı çökertmesin. */
export function taslakGecerli(t: unknown): t is FormTanimi {
  if (typeof t !== "object" || t === null) return false;
  const f = t as Record<string, unknown>;
  const metinler = ["sablon_surumu", "baslik", "yonerge", "olcek_basligi", "acik_uclu_gizlilik_notu", "ek_sorular_basligi"];
  return (
    metinler.every((k) => typeof f[k] === "string") &&
    (f.acik_uclu_basligi === undefined || typeof f.acik_uclu_basligi === "string") &&
    Array.isArray(f.olcek_secenekleri) &&
    f.olcek_secenekleri.every((s) => typeof s === "string") &&
    SORU_GRUPLARI.every(
      (g) =>
        Array.isArray(f[g]) &&
        (f[g] as unknown[]).every(
          (s) =>
            typeof s === "object" && s !== null && typeof (s as Soru).alan_kodu === "string" &&
            ((s as Soru).secenekler === undefined || (Array.isArray((s as Soru).secenekler) && (s as Soru).secenekler!.every(secenekGecerli))),
        ),
    )
  );
}

/** Türün önekiyle kullanılmayan ilk alan kodu. Kod sıradan bağımsızdır; soru taşınınca değişmez. */
function bosAlanKodu(tanim: FormTanimi, tur: string): string {
  const dolu = new Set(SORU_GRUPLARI.flatMap((g) => tanim[g].map((s) => s.alan_kodu)));
  const onek = KOD_ONEKLERI[tur] ?? "SORU";
  let n = 1;
  while (dolu.has(`${onek}_${String(n).padStart(2, "0")}`)) n += 1;
  return `${onek}_${String(n).padStart(2, "0")}`;
}

export function soruEkle(tanim: FormTanimi, grup: SoruGrubu, tur: string): { tanim: FormTanimi; soru: Soru } {
  const alan_kodu = bosAlanKodu(tanim, tur);
  let soru: Soru = grup === "ust_alanlar" ? { alan_kodu, etiket: "" } : { alan_kodu, metin: "" };
  if (grup === "ust_alanlar" && tur === "tek_secim") soru = { ...soru, soru_turu: tur, secenekler: ["", ""] };
  if (grup === "ek_sorular") {
    soru = { ...soru, soru_turu: tur };
    if (tur === "evet_hayir") soru.secenekler = ["Evet", "Hayır"];
    if (tur === "tek_secim" || tur === "coklu_secim") soru.secenekler = ["", ""];
    if (tur === "kutucuklu_sayi") soru.hane_sayisi = 2;
  }
  return { tanim: { ...tanim, [grup]: [...tanim[grup], soru] }, soru };
}

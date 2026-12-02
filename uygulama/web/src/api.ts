export interface SablonBilgisi {
  id: string;
  ad: string;
  aciklama: string;
  sablon_surumu: string;
  toplam_sayfa: number | null;
  alan_sayisi: number;
}

export interface IncelemeOzeti {
  toplam: number;
  otomatik_kabul: number;
  incelemede_onaylandi: number;
  incelemede_duzeltildi: number;
  bekleyen: number;
  oncelik_dagilimi: Record<string, number>;
}

export interface OturumMeta {
  oturum_id: string;
  olusturma_zamani_utc: string;
  form_id: string;
  sablon_id: string;
  sablon_surumu: string;
  girdi_dosyasi: string;
  sayfa_gruplamasi: string | null;
  birlesik_form_sayisi: number;
  inceleme_gerekcesi: string | null;
  sayfa_sira_hatasi: boolean;
  eksik_sayfalar: number[];
  notlar: string[];
  ozet?: IncelemeOzeti;
}

export interface SecenekTanimi {
  kod: string;
  etiket: string;
}

export interface KuyrukKarti {
  oncelik: number;
  form_id: string;
  sablon_surumu: string;
  sayfa_no: number | null;
  bolum: string;
  alan_kodu: string;
  ham_deger: string | null;
  norm_deger: string | null;
  son_deger: string | null;
  durum: string;
  guven_puani: number | null;
  inceleme_karari: string;
  inceleme_gerekcesi: string | null;
  kaynak_goruntu: string;
  kirpim_referansi: string | null;
  kirpim_url: string | null;
  soru_turu: string;
  soru_metni: string;
  secenekler: SecenekTanimi[];
}

export interface SonuclarYaniti {
  oturum: OturumMeta;
  ozet: IncelemeOzeti;
  katman_b_sutunlari: string[];
  katman_b_satirlari: Record<string, string>[];
  dosyalar: string[];
}

export interface EklentiTanimi {
  id: string;
  baslik: string;
  issue: number;
  sorumlu: string;
  durum: string;
  aciklama: string;
}

export interface SaglikYaniti {
  durum: string;
  yerel_ag: string;
  cevrimdisi: boolean;
  moduller: string[];
  web_arayuz_hazir: boolean;
  eklentiler: EklentiTanimi[];
}

async function jsonIstek<T>(url: string, init?: RequestInit): Promise<T> {
  const yanit = await fetch(url, init);
  if (!yanit.ok) {
    let mesaj = `HTTP ${yanit.status}`;
    try {
      const veri = (await yanit.json()) as { detail?: string };
      if (veri.detail) mesaj = veri.detail;
    } catch {
      // JSON olmayan hata yanıtlarında HTTP kodu korunur.
    }
    throw new Error(mesaj);
  }
  return (await yanit.json()) as T;
}

export function saglikGetir(): Promise<SaglikYaniti> {
  return jsonIstek<SaglikYaniti>("/api/saglik");
}

export function sablonlariGetir(): Promise<{ sablonlar: SablonBilgisi[] }> {
  return jsonIstek<{ sablonlar: SablonBilgisi[] }>("/api/sablonlar");
}

export function oturumlariGetir(): Promise<{ oturumlar: OturumMeta[] }> {
  return jsonIstek<{ oturumlar: OturumMeta[] }>("/api/oturumlar");
}

export function taramaOku(formData: FormData): Promise<{ oturum: OturumMeta; ozet: IncelemeOzeti }> {
  return jsonIstek<{ oturum: OturumMeta; ozet: IncelemeOzeti }>("/api/oturumlar/oku", {
    method: "POST",
    body: formData,
  });
}

export function kuyrukGetir(
  oturumId: string,
  oncelik: number | null = null,
): Promise<{ kuyruk: KuyrukKarti[]; ozet: IncelemeOzeti }> {
  const q = oncelik ? `?oncelik=${oncelik}` : "";
  return jsonIstek<{ kuyruk: KuyrukKarti[]; ozet: IncelemeOzeti }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/kuyruk${q}`,
  );
}

export function kararGonder(
  oturumId: string,
  payload: {
    form_id: string;
    alan_kodu: string;
    islem: string;
    operator: string;
    son_deger: string | null;
  },
): Promise<{ satir: Record<string, unknown>; ozet: IncelemeOzeti }> {
  return jsonIstek<{ satir: Record<string, unknown>; ozet: IncelemeOzeti }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/karar`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

export function sonuclariGetir(oturumId: string): Promise<SonuclarYaniti> {
  return jsonIstek<SonuclarYaniti>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/sonuclar`,
  );
}

export function indirmeUrl(oturumId: string, dosya: string): string {
  return `/api/oturumlar/${encodeURIComponent(oturumId)}/indir/${encodeURIComponent(dosya)}`;
}

export function oturumSil(oturumId: string): Promise<{ silindi: string }> {
  return jsonIstek<{ silindi: string }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}`,
    { method: "DELETE" },
  );
}

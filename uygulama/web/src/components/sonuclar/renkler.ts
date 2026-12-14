// Ölçek renkleri: iki uç (mavi ↔ kırmızı) ve gri orta. Doğrulayıcıyla denetlendi (CVD ΔE ≥ 12).
const UC_A = ["#1f5fae", "#7aaee8"];
const UC_B = ["#f08f8f", "#c0302f"];
const NOTR = "#d4d4d4";

export function olcekRenkleri(n: number): string[] {
  const yari = Math.floor(n / 2);
  const sol = Array.from({ length: yari }, (_, i) => (yari === 1 ? UC_A[0] : UC_A[Math.round((i * (UC_A.length - 1)) / (yari - 1))]));
  const sag = Array.from({ length: yari }, (_, i) => (yari === 1 ? UC_B[1] : UC_B[Math.round((i * (UC_B.length - 1)) / (yari - 1))]));
  return n % 2 ? [...sol, NOTR, ...sag] : [...sol, ...sag];
}

// Sırasız şıklar (Cinsiyet gibi) için sabit sıralı renkler. Sekizden sonrası gri; adı ve sayısı listede yazar.
const SIRASIZ = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];

export function sirasizRenkler(n: number): string[] {
  return Array.from({ length: n }, (_, i) => SIRASIZ[i] ?? "#9ca3af");
}

/** Açık zemin üstünde koyu, koyu zemin üstünde beyaz yazı. */
export function yaziRengi(hex: string): string {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5 ? "#1a1a1a" : "#ffffff";
}

export const yuzde = (x: number) => `%${Math.round(x * 100)}`;

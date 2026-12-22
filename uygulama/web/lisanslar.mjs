import fs from "node:fs";
import path from "node:path";

// JavaScript modül listesinde görünmeyenler: CSS ile gelenler ve Vite'ın pakete kattığı yardımcı kod.
const EKLENENLER = ["tailwindcss", "@fontsource-variable/inter", "vite"];

function lisansDosyasi(dizin) {
  const ad = fs.readdirSync(dizin).find((d) => /^(licen[cs]e|copying)/i.test(d));
  return ad && path.join(dizin, ad);
}

/** Derlenen arayüze giren npm paketlerinin lisanslarını `dist/lisanslar.txt` dosyasına yazar (#173). */
export default function lisanslar() {
  let paketler;
  return {
    name: "lisanslar",
    apply: "build",
    configResolved(ayar) {
      paketler = path.join(ayar.root, "node_modules");
    },
    generateBundle(_, bundle) {
      const dizinler = new Set(EKLENENLER.map((ad) => path.join(paketler, ad)));
      for (const parca of Object.values(bundle)) {
        if (parca.type !== "chunk") continue;
        for (const [kimlik, modul] of Object.entries(parca.modules)) {
          const eslesme = /^\0?(.*\/node_modules\/(?:@[^/]+\/)?[^/]+)\//.exec(kimlik.replaceAll("\\", "/"));
          if (eslesme && modul.renderedLength > 0) dizinler.add(path.normalize(eslesme[1]));
        }
      }
      const bolumler = [...dizinler].map((dizin) => {
        const { name, version, license } = JSON.parse(fs.readFileSync(path.join(dizin, "package.json"), "utf-8"));
        const dosya = lisansDosyasi(dizin);
        if (!dosya) this.error(`${name} paketinde lisans metni yok; lisanslar.mjs içinde ele alın.`);
        return { name, metin: `${name} ${version} (${license})\n\n${fs.readFileSync(dosya, "utf-8").trim()}\n` };
      });
      bolumler.sort((a, b) => (a.name < b.name ? -1 : 1));
      const cizgi = `\n${"=".repeat(80)}\n`;
      const giris = "Anket Tarama web arayüzüne giren üçüncü taraf paketler ve lisansları\n";
      this.emitFile({
        type: "asset",
        fileName: "lisanslar.txt",
        source: giris + bolumler.map((b) => cizgi + b.metin).join(""),
      });
    },
  };
}

"""Kısa el yazısı alanları için hazır sözlükler.

`UST_UYRUK` alanına yazılan uyruk, model çıktısı bu listeyle eşleştirilerek öneriye çevrilir
(`okuyucu.sozluk_eslestir`). Eşleşen değer yalnız öneridir (`norm_deger`); ham okuma korunur ve
alan yine operatör onayına gider.

Ülke adları Türkçe yaygın yazımlarıyla verilmiştir. "Nijeryalı" gibi sıfat biçimleri benzerlikle
ülke adına bağlanır; "Türk", "T.C." gibi kısaltmalar `okuyucu.VARSAYILAN_KISALTMALAR` içindedir.
`Bölümü` ve `Programı` için kurumun resmî listesi gelince aynı biçimde eklenebilir (#14).
"""

from __future__ import annotations

ULKELER: tuple[str, ...] = (
    "Afganistan", "Almanya", "Amerika Birleşik Devletleri", "Andorra", "Angola",
    "Antigua ve Barbuda", "Arjantin", "Arnavutluk", "Avustralya", "Avusturya",
    "Azerbaycan", "Bahamalar", "Bahreyn", "Bangladeş", "Barbados",
    "Belarus", "Belçika", "Belize", "Benin", "Bhutan",
    "Birleşik Arap Emirlikleri", "Birleşik Krallık", "Bolivya", "Bosna-Hersek", "Botsvana",
    "Brezilya", "Brunei", "Bulgaristan", "Burkina Faso", "Burundi",
    "Cabo Verde", "Cezayir", "Cibuti", "Çad", "Çekya",
    "Çin", "Danimarka", "Doğu Timor", "Dominik Cumhuriyeti", "Dominika",
    "Ekvador", "Ekvator Ginesi", "El Salvador", "Endonezya", "Eritre",
    "Ermenistan", "Estonya", "Esvatini", "Etiyopya", "Fas",
    "Fiji", "Fildişi Sahili", "Filipinler", "Filistin", "Finlandiya",
    "Fransa", "Gabon", "Gambiya", "Gana", "Gine",
    "Gine-Bissau", "Grenada", "Guatemala", "Guyana", "Güney Afrika",
    "Güney Kore", "Güney Sudan", "Gürcistan", "Haiti", "Hırvatistan",
    "Hindistan", "Hollanda", "Honduras", "Irak", "İran",
    "İrlanda", "İspanya", "İsrail", "İsveç", "İsviçre",
    "İtalya", "İzlanda", "Jamaika", "Japonya", "Kamboçya",
    "Kamerun", "Kanada", "Karadağ", "Katar", "Kazakistan",
    "Kenya", "Kırgızistan", "Kiribati", "Kolombiya", "Komorlar",
    "Kongo", "Kongo Demokratik Cumhuriyeti", "Kosova", "Kosta Rika", "Kuveyt",
    "Kuzey Kıbrıs Türk Cumhuriyeti", "Kuzey Kore", "Kuzey Makedonya", "Küba", "Laos",
    "Lesotho", "Letonya", "Liberya", "Libya", "Lihtenştayn",
    "Litvanya", "Lübnan", "Lüksemburg", "Macaristan", "Madagaskar",
    "Malavi", "Maldivler", "Malezya", "Mali", "Malta",
    "Marshall Adaları", "Mauritius", "Meksika", "Mısır", "Mikronezya",
    "Moğolistan", "Moldova", "Monako", "Moritanya", "Mozambik",
    "Myanmar", "Namibya", "Nauru", "Nepal", "Nijer",
    "Nijerya", "Nikaragua", "Norveç", "Orta Afrika Cumhuriyeti", "Özbekistan",
    "Pakistan", "Palau", "Panama", "Papua Yeni Gine", "Paraguay",
    "Peru", "Polonya", "Portekiz", "Romanya", "Ruanda",
    "Rusya", "Saint Kitts ve Nevis", "Saint Lucia", "Saint Vincent ve Grenadinler", "Samoa",
    "San Marino", "Sao Tome ve Principe", "Senegal", "Seyşeller", "Sırbistan",
    "Sierra Leone", "Singapur", "Slovakya", "Slovenya", "Solomon Adaları",
    "Somali", "Sri Lanka", "Sudan", "Surinam", "Suriye",
    "Suudi Arabistan", "Şili", "Tacikistan", "Tanzanya", "Tayland",
    "Tayvan", "Togo", "Tonga", "Trinidad ve Tobago", "Tunus",
    "Tuvalu", "Türkiye", "Türkmenistan", "Uganda", "Ukrayna",
    "Umman", "Uruguay", "Ürdün", "Vanuatu", "Vatikan",
    "Venezuela", "Vietnam", "Yemen", "Yeni Zelanda", "Yunanistan",
    "Zambiya", "Zimbabve",
)

# Uyruk alanında sık görülen, benzerlikle bulunamayacak kadar farklı kısaltma ve adlar.
UYRUK_KISALTMALARI: dict[str, str] = {
    "abd": "Amerika Birleşik Devletleri",
    "usa": "Amerika Birleşik Devletleri",
    "amerika": "Amerika Birleşik Devletleri",
    "amerikalı": "Amerika Birleşik Devletleri",
    "ingiltere": "Birleşik Krallık",
    "ingiliz": "Birleşik Krallık",
    "ıngiltere": "Birleşik Krallık",
    "ıngiliz": "Birleşik Krallık",
    "gürcü": "Gürcistan",
    "hint": "Hindistan",
    "uk": "Birleşik Krallık",
    "bae": "Birleşik Arap Emirlikleri",
    "t c": "Türkiye",
    "kktc": "Kuzey Kıbrıs Türk Cumhuriyeti",
    "kıbrıs": "Kuzey Kıbrıs Türk Cumhuriyeti",
    "alman": "Almanya",
    "fransız": "Fransa",
    "rus": "Rusya",
    "yunan": "Yunanistan",
    "arap": "Suudi Arabistan",
    "suudi": "Suudi Arabistan",
    "iranlı": "İran",
    "afgan": "Afganistan",
    "azeri": "Azerbaycan",
    "özbek": "Özbekistan",
    "kazak": "Kazakistan",
    "türkmen": "Türkmenistan",
    "kırgız": "Kırgızistan",
    "tacik": "Tacikistan",
    "çinli": "Çin",
    "japon": "Japonya",
    "mısırlı": "Mısır",
    "çek cumhuriyeti": "Çekya",
    "hollandalı": "Hollanda",
    "fildişi": "Fildişi Sahili",
    "bosna hersek": "Bosna-Hersek",
    "bosna": "Bosna-Hersek",
    "makedonya": "Kuzey Makedonya",
    "beyaz rusya": "Belarus",
    "svaziland": "Esvatini",
    "yeşil burun adaları": "Cabo Verde",
    "kore": "Güney Kore",
}


def varsayilan_sozlukler() -> dict[str, list[str]]:
    """Okuyucuya verilecek alan sözlükleri (alan kodu → aday değerler)."""
    return {"UST_UYRUK": list(ULKELER)}

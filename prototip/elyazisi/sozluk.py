"""Kısa el yazısı alanları için hazır sözlükler.

`Uyruk`, `Bölümü` ve `Programı` alanlarında model çıktısı buradaki listelerle eşleştirilerek öneriye
çevrilir (`okuyucu.sozluk_eslestir`). Eşleşen değer yalnız öneridir (`norm_deger`); ham okuma korunur ve
alan yine operatör onayına gider.

Ülke adları Türkçe yaygın yazımlarıyla verilmiştir. "Nijeryalı" gibi sıfat biçimleri benzerlikle
ülke adına bağlanır; "Türk", "T.C." gibi kısaltmalar `okuyucu.VARSAYILAN_KISALTMALAR` içindedir.

Bölüm ve programlar Gazi Üniversitesi Bilişim ve Sağlık Bilimleri enstitülerinin 29 Aralık 2026'daki
sayfalarından alındı (#184): https://be.gazi.edu.tr/ ve
https://saglikb.gazi.edu.tr/view/page/290433/anabilimbilim-dallari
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

# Uyruğunu İngilizce yazanlar için ülke ve uyruk adları (#175). Yalnız birebir yazım eşleşir.
# "Korean" ve "Guinean" gibi birden çok ülkeye uyan adlar bilerek yoktur.
INGILIZCE_UYRUKLAR: dict[str, tuple[str, ...]] = {
    "Almanya": ("germany", "german",),
    "Amerika Birleşik Devletleri": ("united states", "united states of america", "american", "us",),
    "Arnavutluk": ("albania", "albanian",),
    "Avustralya": ("australia", "australian",),
    "Avusturya": ("austria", "austrian",),
    "Azerbaycan": ("azerbaijan", "azerbaijani",),
    "Afganistan": ("afghanistan", "afghan",),
    "Bangladeş": ("bangladesh", "bangladeshi",),
    "Belçika": ("belgium", "belgian",),
    "Birleşik Krallık": ("united kingdom", "england", "english", "british", "great britain",),
    "Birleşik Arap Emirlikleri": ("united arab emirates", "uae", "emirati",),
    "Bosna-Hersek": ("bosnia", "bosnian", "bosnia and herzegovina",),
    "Brezilya": ("brazil", "brazilian",),
    "Bulgaristan": ("bulgaria", "bulgarian",),
    "Cezayir": ("algeria", "algerian",),
    "Çad": ("chad", "chadian",),
    "Çekya": ("czechia", "czech", "czech republic",),
    "Çin": ("china", "chinese",),
    "Danimarka": ("denmark", "danish",),
    "Cibuti": ("djibouti", "djiboutian",),
    "Endonezya": ("indonesia", "indonesian",),
    "Ermenistan": ("armenia", "armenian",),
    "Etiyopya": ("ethiopia", "ethiopian",),
    "Fas": ("morocco", "moroccan",),
    "Fildişi Sahili": ("ivory coast", "ivorian", "cote d ivoire",),
    "Filipinler": ("philippines", "filipino",),
    "Filistin": ("palestine", "palestinian",),
    "Finlandiya": ("finland", "finnish",),
    "Fransa": ("france", "french",),
    "Gambiya": ("gambia", "gambian",),
    "Gana": ("ghana", "ghanaian",),
    "Güney Afrika": ("south africa", "south african",),
    "Güney Kore": ("south korea", "south korean",),
    "Gürcistan": ("georgia", "georgian",),
    "Hindistan": ("india", "indian",),
    "Hırvatistan": ("croatia", "croatian",),
    "Hollanda": ("netherlands", "the netherlands", "dutch", "holland",),
    "Irak": ("iraq", "iraqi",),
    "İran": ("iranian", "persian",),
    "İrlanda": ("ireland", "irish",),
    "İspanya": ("spain", "spanish",),
    "İsveç": ("sweden", "swedish",),
    "İsviçre": ("switzerland", "swiss",),
    "İtalya": ("italy", "italian",),
    "Japonya": ("japan", "japanese",),
    "Kamerun": ("cameroon", "cameroonian",),
    "Kanada": ("canada", "canadian",),
    "Karadağ": ("montenegro", "montenegrin",),
    "Katar": ("qatar", "qatari",),
    "Kazakistan": ("kazakhstan", "kazakh",),
    "Kenya": ("kenyan",),
    "Kırgızistan": ("kyrgyzstan", "kyrgyz",),
    "Kosova": ("kosovo", "kosovar",),
    "Kuveyt": ("kuwait", "kuwaiti",),
    "Kuzey Makedonya": ("north macedonia", "macedonia", "macedonian",),
    "Libya": ("libyan",),
    "Lübnan": ("lebanon", "lebanese",),
    "Macaristan": ("hungary", "hungarian",),
    "Malezya": ("malaysia", "malaysian",),
    "Meksika": ("mexico", "mexican",),
    "Mısır": ("egypt", "egyptian",),
    "Moğolistan": ("mongolia", "mongolian",),
    "Moritanya": ("mauritania", "mauritanian",),
    "Nepal": ("nepali", "nepalese",),
    "Nijer": ("niger", "nigerien",),
    "Nijerya": ("nigeria", "nigerian",),
    "Norveç": ("norway", "norwegian",),
    "Özbekistan": ("uzbekistan", "uzbek",),
    "Pakistan": ("pakistani",),
    "Polonya": ("poland", "polish",),
    "Portekiz": ("portugal", "portuguese",),
    "Romanya": ("romania", "romanian",),
    "Ruanda": ("rwanda", "rwandan",),
    "Rusya": ("russia", "russian",),
    "Senegal": ("senegalese",),
    "Sırbistan": ("serbia", "serbian",),
    "Somali": ("somalia", "somalian",),
    "Sudan": ("sudanese",),
    "Suriye": ("syria", "syrian",),
    "Suudi Arabistan": ("saudi arabia", "saudi", "saudi arabian",),
    "Tacikistan": ("tajikistan", "tajik",),
    "Tanzanya": ("tanzania", "tanzanian",),
    "Tayland": ("thailand", "thai",),
    "Tunus": ("tunisia", "tunisian",),
    "Türkiye": ("turkey", "turkish",),
    "Türkmenistan": ("turkmenistan", "turkmen",),
    "Uganda": ("ugandan",),
    "Ukrayna": ("ukraine", "ukrainian",),
    "Umman": ("oman", "omani",),
    "Ürdün": ("jordan", "jordanian",),
    "Vietnam": ("vietnamese",),
    "Yemen": ("yemeni",),
    "Yunanistan": ("greece", "greek",),
    "Zambiya": ("zambia", "zambian",),
    "Zimbabve": ("zimbabwe", "zimbabwean",),
}

# Uyruk alanında sık görülen, benzerlikle bulunamayacak kadar farklı kısaltma ve adlar.
UYRUK_KISALTMALARI: dict[str, str] = {
    **{ad: ulke for ulke, adlar in INGILIZCE_UYRUKLAR.items() for ad in adlar},
    "abd": "Amerika Birleşik Devletleri",
    "a b d": "Amerika Birleşik Devletleri",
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
}


BOLUMLER: tuple[str, ...] = (
    # Bilişim Enstitüsü
    "Adli Bilişim", "Bilgisayar Bilimleri", "Bilişim Sistemleri", "Oyun Teknolojileri",
    "Sağlık Bilişimi", "Yönetim Bilişim Sistemleri",
    # Sağlık Bilimleri Enstitüsü: Diş Hekimliği
    "Ağız Diş ve Çene Cerrahisi", "Ağız Diş ve Çene Radyolojisi", "Çocuk Diş Hekimliği", "Endodonti",
    "Oral Patoloji", "Ortodonti", "Periodontoloji", "Protetik Diş Tedavisi", "Restoratif Diş Tedavisi",
    # Eczacılık
    "Analitik Kimya", "Besin Analizleri ve Beslenme", "Biyokimya (Ecz)", "Farmakognozi",
    "Farmakoloji (Ecz)", "Farmasötik Kimya", "Farmasötik Mikrobiyoloji", "Farmasötik Teknoloji",
    "Farmasötik Toksikoloji",
    # Tıp
    "Acil Yardım ve Rehabilitasyon", "Anatomi", "Biyofizik", "Fizyoloji", "Halk Sağlığı",
    "Histoloji-Embriyoloji", "İmmünoloji", "Tıbbi Biyokimya", "Tıbbi Biyoloji ve Genetik",
    "Tıbbi Farmakoloji", "Tıbbi Mikrobiyoloji", "Tıp Etiği ve Tıp Tarihi",
    # Hemşirelik
    "Cerrahi Hastalıkları Hemşireliği", "Doğum-Kadın Sağlığı ve Hastalıkları Hemşireliği",
    "Halk Sağlığı Hemşireliği", "Hemşirelik",
    # Sağlık Bilimleri ve Spor Bilimleri
    "Antrenörlük Eğitimi", "Beden Eğitimi ve Spor", "Beslenme ve Diyetetik",
    "Fizyoterapi ve Rehabilitasyon", "Rekreasyon", "Sosyal Hizmet", "Spor Yöneticiliği",
    # Disiplinlerarası
    "İş Sağlığı ve Güvenliği", "Kazaların Demografisi ve Epidemiyolojisi", "Nörobilim",
    "Tıp Eğitimi", "Toksikoloji",
)

PROGRAM_TURLERI: tuple[str, ...] = (
    "Tezli Yüksek Lisans", "Tezsiz Yüksek Lisans", "Uzaktan Öğretim Tezsiz Yüksek Lisans", "Doktora",
    # Türü yazılmamış cevap; listede olmazsa "Tezli Yüksek Lisans"a bağlanırdı.
    "Yüksek Lisans",
)

# Sağlık Bilimleri Enstitüsü'nde ana bilim dalından ayrı adı olan programlar.
AYRI_PROGRAMLAR: tuple[str, ...] = (
    "Adli Eczacılık", "Antrenman ve Hareket Bilimleri", "Çocuk Sağlığı ve Hastalıkları Hemşireliği",
    "Endüstriyel Eczacılık", "Fitoterapi", "Hemşirelik Esasları", "Hemşirelikte Yönetim",
    "İç Hastalıkları Hemşireliği", "KBB Odyoloji ve Konuşma Ses Bozuklukları", "Kozmetoloji",
    "Psikiyatri Hemşireliği", "Sosyal Pediatri", "Spor Eczacılığı", "Spor ve Sağlık Bilimleri",
    "Spor Yönetim Bilimleri", "Sporda Psiko-Sosyal Alanlar",
)

BOLUM_KISALTMALARI: dict[str, str] = {
    "ybs": "Yönetim Bilişim Sistemleri",
    "yönetim bilişim": "Yönetim Bilişim Sistemleri",
    "ftr": "Fizyoterapi ve Rehabilitasyon",
    "isg": "İş Sağlığı ve Güvenliği",
    "ısg": "İş Sağlığı ve Güvenliği",
}

PROGRAM_KISALTMALARI: dict[str, str] = {
    "tezli": "Tezli Yüksek Lisans",
    "tezli yl": "Tezli Yüksek Lisans",
    "tezli y l": "Tezli Yüksek Lisans",
    "tezsiz": "Tezsiz Yüksek Lisans",
    "tezsiz yl": "Tezsiz Yüksek Lisans",
    "tezsiz y l": "Tezsiz Yüksek Lisans",
    "örgün tezsiz": "Tezsiz Yüksek Lisans",
    "örgün tezsiz yl": "Tezsiz Yüksek Lisans",
    "örgün tezsiz yüksek lisans": "Tezsiz Yüksek Lisans",
    "online tezsiz": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "online tezsiz yl": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "online tezsiz yüksek lisans": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "tezsiz online": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "tezsiz uzaktan": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan öğretim": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan tezsiz": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan tezsiz yl": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan tezsiz yüksek lisans": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan öğretim tezsiz": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
    "uzaktan öğretim tezsiz yl": "Uzaktan Öğretim Tezsiz Yüksek Lisans",
}


def varsayilan_sozlukler() -> dict[str, list[str]]:
    """Okuyucuya verilecek alan sözlükleri (alan kodu → aday değerler)."""
    return {
        "UST_UYRUK": list(ULKELER),
        "UST_BOLUM": list(BOLUMLER),
        # Programı alanına bölümün adı da yazılabiliyor.
        "UST_PROGRAM": [*PROGRAM_TURLERI, *AYRI_PROGRAMLAR, *BOLUMLER],
    }

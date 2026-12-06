# /eni-seo-rapor — Google ve yapay zeka görünürlük raporu

Bir firmanın internette nasıl bulunduğunu ölçen ve bunu **hiç teknik bilgisi olmayan birinin anlayacağı** dille anlatan
Claude skill'i. Endify'ın müşteri adaylarına gönderdiği ön analiz için hazırlandı.

Bir alan adı verirsiniz; skill şunları yapar:

1. Firmanın **web sitesini** tarar (15 temel kontrol + Google'ın hız ölçümü).
2. Müşterinin yazacağı **Google aramalarını** yapar ve sitenin kaçıncı sırada çıktığına bakar.
3. **Google Haritalar** kaydına, **puanına ve yorumlarına** bakar.
4. **Yapay zeka asistanlarına** (Google AI Modu, isteğe bağlı ChatGPT) "bana bir firma öner" diye sorar ve firmanın anılıp
   anılmadığına bakar.
5. Aynı ölçüyü **3 rakibe** uygular ve her başlıkta 0-100 kıyas çıkarır.
6. Endify logolu, **grafikli 6 sayfalık PDF rapor**, kısa bir **ilk temas e-postası** ve PDF'le gidecek **ikinci e-postayı** hazırlar.

Ücretli hiçbir araç kullanılmaz.

![Rapor kapağı](docs/sayfa-1.png)

---

## Raporun içinde neler var?

| Sayfa | Başlık | Ne anlatır |
|---|---|---|
| 1 | **Kapak** | Genel puan (0-100) ve rakip ortalaması, 5 başlığın puan tablosu, hazırlayan |
| 2 | **Bir bakışta** | Radar grafik ve "Siz / Rakip ortalaması / İyi seviye" çubukları; her başlık için tek cümlelik özet ve trafik ışığı |
| 3 | **Google aramaları** | Aranan her ifadede sitenin sırası (1. sayfa / 2. sayfa / yok) grafiği, sizden önce çıkan siteler, en görünür rakipler |
| 4 | **Google Haritalar ve yorumlar** | Puan, yorum sayısı, son yorum tarihi, yorumlara yanıt oranı; haritadaki rakiplerle yorum grafiği |
| 4 | **Yapay zeka asistanları** | Sorulan sorular, adınız geçti mi, onun yerine kimler önerildi (grafik); marka sorulduğunda doğru tanıtılıyor mu |
| 5 | **Web sitesinin sağlığı** | 15 kontrol (güvenli bağlantı, Google başlığı ve tanıtım cümlesi, telefona uyum, işletme kimliği bilgisi, site haritası, Google ve yapay zeka erişimi, görsel açıklamaları, sertifika, iletişim kolaylığı, paylaşım önizlemesi...) ve rakip sitelerle kıyas |
| 5 | **Hız ve telefonda görünüm** | Google'ın telefon hız puanı, ana içeriğin kaç saniyede göründüğü, rakiplerle kıyas |
| 6 | **Önce ne yapılmalı?** | En çok etki edecek 3 başlık; ücretsiz 30 dakikalık görüşme için randevu bağlantısı; Ayça Nilay Laskan'ın iletişim bilgileri; Endify künyesi (adres, e-posta, MERSİS, KEP; telefon numarası yazılmaz) |

Puanlar: **75 ve üstü İyi · 50-74 Geliştirilebilir · 50 altı Zayıf.** Her başlık yalnızca rakipler için de ölçülebilen bilgiyle
puanlanır, böylece kıyas adil olur. Ayrıntı: [puanlama.md](skills/eni-seo-rapor/references/puanlama.md).

| | | |
|---|---|---|
| ![Bir bakışta](docs/sayfa-2.png) | ![Google aramaları](docs/sayfa-3.png) | ![Haritalar ve yapay zeka](docs/sayfa-4.png) |
| ![Site sağlığı ve hız](docs/sayfa-5.png) | ![Öncelikler ve iletişim](docs/sayfa-6.png) | |

**Örnek çıktılar** (endify.com.tr üzerinde gerçek ölçüm, 7 Aralık 2026):
[PDF rapor](ornekler/endify-com-tr/endify-com-tr-google-gorunurluk-raporu.pdf) ·
[İlk e-posta](ornekler/endify-com-tr/eposta-ilk.txt) ·
[Rapor e-postası](ornekler/endify-com-tr/eposta-rapor.txt) ·
[Toplanan veri](ornekler/endify-com-tr/gozlem.json) ·
[Puan özeti](ornekler/endify-com-tr/ozet.json)

---

## Kurulum (bir kez, 5 dakika)

**Gerekenler:** Claude masaüstü uygulaması (Claude Code), Chrome'da **Claude in Chrome** eklentisi, Google Chrome, Python 3
(Mac'te hazır gelir). E-postalar için Claude'a bağlı **Outlook** (Microsoft 365) bağlantısı.

Claude Code'a şu mesajı yapıştırın:

```
github.com/enisakarsu/eni-seo-rapor adresindeki /eni-seo-rapor skill'ini global olarak kur.
npx skills add enisakarsu/eni-seo-rapor -g komutunu çalıştır, ardından
python3 ~/.claude/skills/eni-seo-rapor/scripts/site_tara.py endify.com.tr --psi-yok ile çalıştığını kontrol et.
```

Ya da Terminal'de:

```bash
npx skills add enisakarsu/eni-seo-rapor -g
```

**İsteğe bağlı, önerilir:** Google'ın hız ölçümü anahtarsız da çalışır ama ortak kota çabuk dolar. Ücretsiz anahtar alıp
şu dosyaya yazın: `~/.config/eni-seo-rapor/psi_api_key` (adımlar: [puanlama.md](skills/eni-seo-rapor/references/puanlama.md)).

İmza ve şirket bilgileri [`config/gonderen.json`](skills/eni-seo-rapor/config/gonderen.json) dosyasında: Ayça Nilay Laskan,
İş Geliştirme Uzmanı, nilay@endify.com.tr; Endify künyesi ve randevu bağlantısı. Bir şey değişirse yalnız bu dosya düzenlenir.

---

## Kullanım

### 1. Tek firma için rapor

Claude'a yazın:

```
/eni-seo-rapor ornekfirma.com
```

Şehir, sektör ya da yetkili adını biliyorsanız ekleyin: `/eni-seo-rapor ornekdis.com, Kadıköy diş kliniği, yetkili Dr. Ayşe Yılmaz, info@ornekdis.com`

Claude yaklaşık 10-15 dakika Chrome'u kullanır (arama, harita, yapay zeka soruları). Bu sırada Chrome'a dokunmayın.
Google robot doğrulaması çıkarsa Claude durur ve sizden çözmenizi ister; çözüp **tamam** yazın.

Sonunda klasör: `~/Endify-SEO-Rapor/ornekfirma.com/<tarih>/`. İçinde PDF ve iki e-posta metni bulunur. İlk e-posta
Outlook'ta **taslak** olarak açılır; okuyup siz gönderirsiniz.

### 2. Liste ile çalışmak

`~/Endify-SEO-Rapor/liste.csv` dosyasını oluşturun ([örnek](ornekler/liste.csv)):

```
alan_adi,firma,sehir,sektor,yetkili,eposta,durum,not
ornekdis.com,Örnek Diş Kliniği,"Kadıköy, İstanbul",diş kliniği,Dr. Ayşe Yılmaz,info@ornekdis.com,,
```

Claude'a: `/eni-seo-rapor liste.csv'deki yeni firmaları işle`. `durum` sütunu boş olan satırlar işlenir, sonra
`taslak-hazir` olarak işaretlenir.

### 3. Müşteri "raporu gönderin" dediğinde

Claude'a: `/eni-seo-rapor ornekfirma.com raporu istedi, gönderelim`. Claude aynı yazışmaya yanıt taslağı hazırlar ve PDF'i
ekler (Outlook bağlantısı ek desteklemiyorsa PDF'in yerini söyler, siz eklersiniz). "İstemiyorum" yanıtı gelen firmaya bir
daha yazılmaz.

### 4. Rutine eklemek (otomatik)

Claude uygulamasında **Scheduled** → **New task**, örneğin her iş günü 10:00. Talimat:

```
/eni-seo-rapor B modu: ~/Endify-SEO-Rapor/liste.csv dosyasında durumu boş olan en fazla 10 firmayı sırayla işle.
Her biri için raporu üret ve ilk e-postayı Outlook'ta taslak olarak oluştur (gönderme).
Ayrıca Outlook gelen kutusunda son 24 saatte bu e-postalara gelen yanıtları kontrol et:
raporu isteyenler için PDF ekli yanıt taslağı hazırla, "istemiyorum" diyenleri listede işaretle.
Sonunda firma, genel puan, rakip ortalaması ve durum tablosunu yaz.
```

E-postaların otomatik gitmesini istiyorsanız talimattaki "gönderme" yerine "gönder" yazın. Önerimiz ilk haftalarda taslakla
çalışmak ve günde 20'yi geçmemek (yeni e-posta adresinin itibarı için). Rutin, uygulama açıkken çalışır. İlk seferde
"Run now" ile bir kez elle çalıştırıp istenen izinleri onaylayın; sonraki çalışmalarda soru sormaz.

---

## Sık sorulanlar

**Sıralar neden benim gördüğümden farklı olabilir?** Google sonuçları kişiye, konuma ve zamana göre biraz değişir. Skill
kişiselleştirmeyi kapatarak ve Türkiye konumuyla arar; raporda bu not yazar.

**Firmanın hesaplarına erişiyor mu?** Hayır. Yalnız herkesin görebildiği bilgilere bakar. Rakip karşılaştırması da öyle.

**Haritada firmayı bulamazsa?** "Kayıt bulunamadı" yazar ve bunu öncelikli bulgu yapar. Benzer adlı başka bir işletmeyi
firmanınmış gibi yazmaz.

**Yasal durum?** İlk e-postada ret satırı bulunur ve ret gelen firmaya bir daha yazılmaz. Tacir olmayan kişilere onaysız
ticari e-posta gönderilmez. Ayrıntı: [eposta.md](skills/eni-seo-rapor/references/eposta.md). Bu bilgi hukuki görüş değildir.

---

## Dosyalar

```
skills/eni-seo-rapor/
  SKILL.md                    Claude'un izlediği akış (3 mod)
  config/gonderen.json        İmza, Endify künyesi, randevu bağlantısı
  scripts/site_tara.py        Site taraması (yalnız Python standart kitaplığı)
  scripts/rapor_yap.py        Puanlama, kıyas, grafikler, PDF ve e-posta metinleri
  scripts/oneri.py            Google arama önerileri (aranan ifadeyi doğrulamak için)
  references/                 Arama protokolü, veri şeması, puanlama, e-posta kuralları
  assets/                     Endify logoları ve gömülü yazı tipleri (Poppins, Open Sans; SIL OFL)
ornekler/                     endify.com.tr için gerçek örnek çıktı, liste.csv örneği
docs/                         Rapor sayfalarının önizlemeleri
```

Hazırlayan: Endify Teknoloji ve Danışmanlık A.Ş. · [endify.com.tr](https://endify.com.tr) · Lisans: MIT

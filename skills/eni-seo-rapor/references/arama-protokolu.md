# Arama protokolü

## 1. Aramaları seçmek

- **Marka:** firmanın kendi adı, sitede ve tabelada geçtiği gibi (örn. `endify`).
- **Hizmet (3 tane):** müşterinin hizmeti bulmak için yazacağı dil. Firmanın ana işinden üç farklı açı seç; yerel bir işse ilçe ya
  da şehir ekle. Örnekler:
  - Diş kliniği (Kadıköy): `diş kliniği kadıköy`, `implant kadıköy`, `diş beyazlatma kadıköy`
  - Muhasebe bürosu (Bursa): `mali müşavir bursa`, `şirket kuruluşu bursa`, `e-fatura muhasebe bursa`
  - B2B yazılım (İstanbul): `özel yazılım firması istanbul`, `yazılım bakım ve teknik destek hizmeti`, `outsource yazılım`
- `python3 scripts/oneri.py "<ifade>" ...` ile Google önerilerine bak. Önerilerde hiç çıkmayan ifade az aranıyordur; yakın
  ve önerilerde çıkan ifadeyle değiştir. "fiyatları", "firmaları", "en iyi" gibi ekler gerçek aramalarda sık geçer.
- İş ilanı ya da kurum girişi arayan ifadelerden uzak dur ("... uzmanı iş ilanları", "... portalı giriş").

## 2. Google aramasını okumak (Claude in Chrome)

Yeni sekme aç, her arama için:

1. `https://www.google.com/search?q=<arama>&hl=tr&gl=tr&pws=0` → 3 sn bekle
2. Şu JavaScript ile ilk sayfanın organik sonuçlarını oku (reklamlar `#search` içinde değildir):
   ```js
   [...document.querySelectorAll('#search a h3')].map(h => new URL(h.closest('a').href).hostname.replace('www.','')).join(' ').replaceAll('.','_')
   ```
   (Noktalar `_` yapılır, çünkü bazı araçlar noktalı uzun metni gizler; `gozlem.json`'a geri noktayla yaz.)
3. Harita kutusu: `/\nYerler\n/.test(document.body.innerText)` true ise sayfada harita kutusu var; kutudaki üç işletmenin adına
   ekrandan bak, firma aralarında mı not et.
4. Aynısını `&start=10` ile 2. sayfa için yap. İki listeyi birleştir → `ilk20` (en fazla 20 alan adı, sırayla, tekrarlar dahil).
5. Google "olağan dışı trafik" ya da robot doğrulaması gösterirse dur ve kullanıcıdan çözmesini iste. Asla kendin çözme.

Kişiselleştirme ve konum sırayı biraz değiştirir; `pws=0` ve `gl=tr` bunu azaltır. Raporda bu not zaten yazıyor.

## 3. Google Haritalar

1. `https://www.google.com/maps/search/<firma adı> <ilçe veya şehir>?hl=tr`
2. Sol listede firma varsa tıkla; detay panelinden oku:
   - Puan (ör. 4,6) ve yorum sayısı
   - **Yorumlar** sekmesi → "En yeni" sırala → ilk yorumun tarihi ("2 hafta önce" → `son_yorum_gun: 14`)
   - Son 10 yorumda "Sahibinin yanıtı" kaç tanesinde var → `son10_yanitlanan`
   - Web sitesi düğmesi var mı ve firmanın sitesine mi gidiyor → `web_sitesi_bagli`
   - "Bu işletmenin sahibi misiniz?" bağlantısı görünüyorsa → `dogrulanmamis: true`
3. Kayıt yoksa ya da yalnız benzer adlı başka işletmeler çıkıyorsa → `"bulundu": false`. Adaş işletmeyi firmanınmış gibi yazma.
4. Rakipler: `https://www.google.com/maps/search/<hizmet> <ilçe veya şehir>?hl=tr` → şu kod listedeki ilk işletmeleri verir:
   ```js
   [...document.querySelectorAll('div[role=feed] > div')].map(d => d.innerText.split('\n').slice(0,3).join(' / ')).filter(x => x.trim()).slice(0,6).join('\n')
   ```
   Firmanın kendisi hariç ilk 3 işletmenin adı, puanı, yorum sayısı → `rakipler`.

## 4. Yapay zeka asistanları

Soru kalıpları (müşterinin ağzından, Türkçe):

| Tür | Kalıp | Örnek |
|---|---|---|
| öneri | `<şehir>'da/de <hizmet> için hangi firmayı önerirsin?` | İstanbul'da özel yazılım geliştiren firmalar hangileri? |
| öneri | `<ihtiyaç cümlesi>, bir firma önerir misin?` | IT departmanı olmayan şirketim için yazılım ve teknik destek verecek bir firma önerir misin? |
| marka | `<firma adı> ne iş yapar?` ya da `<firma adı> güvenilir mi?` | Endify Teknoloji ne iş yapar? |

- **Google AI Modu:** `https://www.google.com/search?udm=50&hl=tr&q=<soru>`, 10-15 sn bekle. Cevaptaki kaynak alan adları:
  ```js
  /FIRMA_ADI/i.test(document.body.innerText) + ' | ' + [...new Set([...document.querySelectorAll('a[href^=http]')].map(a => new URL(a.href).hostname.replace('www.','')).filter(h => !/google|gstatic|youtube/.test(h)))].slice(0,8).join(' ').replaceAll('.','_')
  ```
- **ChatGPT (isteğe bağlı):** `https://chatgpt.com/?hints=search&q=<soru>`. Giriş penceresi çıkarsa kapatma, giriş yapma; o motoru
  "veri yok" say.
- **Marka sorusunda** cevabın ilk paragrafını oku: firmanın sitesinde anlattığı işle uyuşuyor mu → `dogru_tanim: true/false`,
  uyuşmuyorsa `not` alanına neyi yanlış anlattığını tek cümleyle yaz ("Eğitim teknolojisi şirketi olarak anlatıyor").
- Her cevaptan yalnız şunu kaydet: firma geçiyor mu, önerilen işletmelerin alan adları. Cevap metnini rapora kopyalama.

## 5. Rakip siteleri seçmek

Hizmet aramalarının `ilk20` listelerinde en üstte ve en sık çıkan **işletme** siteleri. Şunları rakip sayma: dizin ve liste
siteleri (clutch, sortlist, armut, dijitalajanslar, edvido...), sosyal medya, forum, Ekşi Sözlük, Vikipedi, haber siteleri,
firmanın kendi sosyal hesapları. Betik arama rakiplerini kendi de seçer; site taraması için 3 tanesini sen seçersin.

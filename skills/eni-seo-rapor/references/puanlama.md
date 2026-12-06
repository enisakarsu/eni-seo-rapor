# Puanlama ve kıyas

Her başlık 0-100. **75 ve üstü İyi · 50-74 Geliştirilebilir · 50 altı Zayıf.** Kıyas ilkesi: bir başlık yalnız rakipler için de
herkese açık ölçülebilen veriyle puanlanır; böylece "Siz" ile "Rakip ortalaması" aynı ölçüyle karşılaştırılır. Diğer bilgiler
(yorum yanıtı, marka araması, sertifika süresi...) puana girmez, bulgu olarak yazılır.

| Başlık | Ağırlık | Puan | Rakip ortalaması |
|---|---|---|---|
| Google aramaları | 30 | Hizmet aramalarının ortalaması; her arama: 1-3. sıra 100, 4-10 75, 11-20 35, yok 0 | Aynı aramalarda en görünür 3 işletme sitesinin aynı hesapla puanı |
| Haritalar ve yorumlar | 25 | Puan (3,0→0, 4,9→50) + yorum sayısı (logaritmik, 200 yorum→50). Kayıt yoksa 0 | Haritada aynı aramada çıkan ilk 3 işletme |
| Web sitesinin sağlığı | 20 | 15 temel kontrolün ağırlıklı yüzdesi (güvenli bağlantı, başlık, tanıtım cümlesi, telefona uyum, işletme kimliği, site haritası, Google ve yapay zeka erişimi...) | 3 rakip siteye aynı 15 kontrol |
| Yapay zeka asistanları | 15 | Öneri sorularında adınızın geçme oranı × 100 | Cevaplarda en çok anılan 3 işletmenin anılma oranı |
| Hız ve telefonda görünüm | 10 | Google PageSpeed mobil puanı | 3 rakip sitenin PageSpeed mobil puanı |

**Genel puan:** ölçülen başlıkların ağırlıklı ortalaması. Kapaktaki rakip genel ortalaması, her iki tarafta da ölçülebilen
başlıklardan hesaplanır. Ölçülemeyen başlık genel puana katılmaz.

**Öncelikler (son sayfa):** olumsuz bulgular önem (1-5) × başlık ağırlığına göre sıralanır; her başlıktan en fazla bir tane,
toplam üç.

Eşikler ve ağırlıklar `scripts/rapor_yap.py` başındaki `AGIRLIK` ve fonksiyonlarda. Değiştirirsen daha önce üretilmiş raporlarla
karşılaştırma bozulur; değişikliği README'ye yaz.

PageSpeed anahtarsız da çalışır ama Google'ın ortak kotası çabuk dolar. Ücretsiz anahtar: Google Cloud Console → API'ler →
"PageSpeed Insights API" etkinleştir → Kimlik bilgileri → API anahtarı. Dosyaya yaz:
`mkdir -p ~/.config/eni-seo-rapor && echo ANAHTAR > ~/.config/eni-seo-rapor/psi_api_key`

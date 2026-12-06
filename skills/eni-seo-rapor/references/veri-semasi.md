# gozlem.json şeması

Claude'un tarayıcıdan topladığı her şey bu dosyaya yazılır. Bilinmeyen alan `null` ya da hiç yazılmaz; betik "ölçülemedi" der.

```json
{
 "firma": "Örnek Diş Kliniği",
 "alan_adi": "ornekdis.com",
 "sektor": "diş kliniği",
 "sehir": "Kadıköy, İstanbul",
 "yetkili": "Dr. Ayşe Yılmaz",
 "eposta": "info@ornekdis.com",
 "tarih": "2026-12-07",

 "aramalar": [
  {"sorgu": "örnek diş kliniği", "tur": "marka", "ilk20": ["ornekdis.com", "instagram.com", "..."]},
  {"sorgu": "diş kliniği kadıköy", "tur": "hizmet", "ilk20": ["rakip1.com", "rakip2.com", "..."],
   "harita_paketi_var": true, "harita_paketi": false}
 ],

 "isletme_profili": {
  "bulundu": true, "puan": 4.6, "yorum_sayisi": 38, "son_yorum": "3 hafta önce", "son_yorum_gun": 21,
  "son10_yanitlanan": 2, "web_sitesi_bagli": true, "dogrulanmamis": false
 },

 "rakipler": [
  {"ad": "Rakip Diş", "puan": 4.8, "yorum_sayisi": 212},
  {"ad": "Başka Klinik", "puan": 4.7, "yorum_sayisi": 96},
  {"ad": "Üçüncü Klinik", "puan": 4.5, "yorum_sayisi": 61}
 ],

 "yapay_zeka": [
  {"motor": "Google AI Modu", "soru": "Kadıköy'de iyi bir diş kliniği önerir misin?", "tur": "oneri",
   "firma_geciyor": false, "onerilenler": ["rakip1.com", "rakip2.com"]},
  {"motor": "Google AI Modu", "soru": "Örnek Diş Kliniği güvenilir mi?", "tur": "marka", "dogru_tanim": true}
 ]
}
```

| Alan | Açıklama |
|---|---|
| `aramalar[].ilk20` | Google'daki ilk 20 organik sonucun alan adları, sırayla. Sıra buradan hesaplanır. Yoksa `sira` (sayı ya da null) yazılabilir |
| `aramalar[].tur` | `marka` ya da `hizmet`. Puan yalnız hizmet aramalarından hesaplanır; marka sonucu bulgu olarak yazılır |
| `harita_paketi_var / harita_paketi` | Aramada harita kutusu var mı / firma o kutuda mı |
| `isletme_profili.bulundu` | Haritada firmanın kendi kaydı bulundu mu. `false` ise diğer alanlar yazılmaz |
| `son_yorum` | Rapora aynen yazılan metin ("3 hafta önce"); `son_yorum_gun` gün sayısı |
| `rakipler` | Haritada hizmet aramasında çıkan ilk 3 işletme (firma hariç) |
| `yapay_zeka[].onerilenler` | Cevapta önerilen işletmelerin alan adları |
| `yapay_zeka[].dogru_tanim` | Yalnız marka sorusunda: tanım firmanın sitesindeki işle uyuşuyor mu. `not` ile neden |

Tam örnek: depo içindeki `ornekler/endify-com-tr/gozlem.json`.

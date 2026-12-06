#!/usr/bin/env python3
"""site.json + gozlem.json (+ rakip-*.json) → puanlar, kıyas değerleri, grafikli PDF rapor ve iki e-posta metni.

Kullanım: python3 rapor_yap.py <firma-klasörü>
Klasörde: site.json (site_tara.py), gozlem.json (Claude'un tarayıcıdan topladıkları), rakip-<alan>.json (rakip siteler, site_tara.py)
Çıktılar aynı klasöre: rapor.html, <alan>-google-gorunurluk-raporu.pdf, eposta-ilk.txt, eposta-rapor.txt, ozet.json

Puanlar 0-100: 75+ İyi · 50-74 Geliştirilebilir · 50 altı Zayıf. Her başlık rakipler için de ölçülebilen veriyle
puanlanır; böylece "Siz" ile "Rakip ortalaması" aynı ölçüyle karşılaştırılır (kurallar: references/puanlama.md).
"""
import base64, html, json, math, os, re, shutil, subprocess, sys, tempfile
from datetime import date, datetime
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
AGIRLIK = {'arama': 30, 'harita': 25, 'site': 20, 'yz': 15, 'hiz': 10}
AD = {'arama': 'Google aramaları', 'harita': 'Haritalar ve yorumlar', 'site': 'Web sitesinin sağlığı', 'yz': 'Yapay zeka asistanları', 'hiz': 'Hız ve telefonda görünüm'}
KISA = {'arama': 'Aramalar', 'harita': 'Haritalar', 'site': 'Site sağlığı', 'yz': 'Yapay zeka', 'hiz': 'Hız'}
IYI = 75
MAVI, GRI, KOYU = '#2f74be', '#9aa8b6', '#1c2733'
RENK = {'yesil': '#16a34a', 'sari': '#f59e0b', 'kirmizi': '#dc2626', 'gri': '#cbd5e1'}
AYLAR = 'Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık'.split()
e = lambda s: html.escape(str(s if s is not None else ''))
ort = lambda l: round(sum(l) / len(l)) if l else None
virgul = lambda x: str(x).replace('.', ',')


def etiket(p):
    if p is None: return ('Ölçülemedi', 'gri')
    return ('İyi', 'yesil') if p >= 75 else ('Geliştirilebilir', 'sari') if p >= 50 else ('Zayıf', 'kirmizi')


def tarih_tr(t):
    try: d = datetime.strptime((t or '')[:10], '%Y-%m-%d')
    except Exception: d = datetime.now()
    return f'{d.day} {AYLAR[d.month - 1]} {d.year}'


def kok_alan(a): return re.sub(r'^(www\.|tr\.|m\.)', '', (a or '').lower().strip())


# ================= puanlama (her alan: puan, bulgular) =================
def sira(a, alan):
    """Aramada alan adının sırası: ilk20 listesi varsa oradan, yoksa elle yazılan 'sira'."""
    if a.get('ilk20'):
        for i, d in enumerate(a['ilk20'], 1):
            if kok_alan(d) == kok_alan(alan) or kok_alan(d).endswith('.' + kok_alan(alan)): return i
        return None
    return a.get('sira')


def sira_puani(s):
    if not s: return 0
    return 100 if s <= 3 else 75 if s <= 10 else 35 if s <= 20 else 10


def arama_puani(aramalar, alan):
    h = [a for a in aramalar if a.get('tur') != 'marka']
    return ort([sira_puani(sira(a, alan)) for a in h]) if h else None


def harita_puani(puan, yorum):
    """Yalnız puan ve yorum sayısı: rakipler için de görülebilen iki bilgi."""
    if puan is None: return 0
    pp = 0 if not puan else max(0, min(50, (puan - 3.0) / 1.9 * 50))
    yp = min(50, math.log10(1 + (yorum or 0)) / math.log10(201) * 50)
    return round(pp + yp)


def site_kontrolleri(site):
    k = site.get('robots_kapali') or {}
    ai_acik = not any(k.get(b) for b in ('GPTBot', 'OAI-SearchBot', 'ClaudeBot', 'PerplexityBot', 'Google-Extended'))
    tur = set(site.get('yapisal_veri') or [])
    kimlik = bool(tur & {'Organization', 'LocalBusiness', 'ProfessionalService', 'Store', 'Restaurant', 'MedicalBusiness', 'Dentist', 'LegalService', 'Corporation'}) or any('Business' in t for t in tur)
    g = site.get('gorsel_sayisi') or 0
    return [  # (ağırlık, geçti, iyi metni, kötü metni)
        (12, site.get('https') and site.get('http_yonleniyor'), 'Siteniz güvenli bağlantıyla (kilit simgesi) açılıyor.', 'Siteniz her durumda güvenli bağlantıyla açılmıyor; tarayıcı “güvenli değil” uyarısı gösterebilir.'),
        (10, 10 <= (site.get('baslik_uzunluk') or 0) <= 65, 'Google’da görünen sayfa başlığınız uygun uzunlukta.', 'Google’da görünen sayfa başlığınız eksik ya da çok uzun.'),
        (8, 70 <= (site.get('aciklama_uzunluk') or 0) <= 165, 'Google’da başlığın altında çıkan tanıtım cümleniz hazır.', 'Google’da başlığın altında çıkan tanıtım cümleniz yok ya da uygun değil; Google bunu sayfadan kendisi seçiyor.'),
        (6, site.get('h1_sayisi') == 1, 'Sayfanın ana başlığı net.', 'Sayfanın ana başlığı eksik ya da birden fazla.'),
        (10, site.get('mobil_uyumlu_etiket'), 'Siteniz telefon ekranına göre ölçekleniyor.', 'Siteniz telefon ekranına göre ölçeklenmiyor olabilir.'),
        (8, kimlik, 'Google ve yapay zekanın okuyabileceği “işletme kimliği” bilgisi sitede var.', 'Sitede Google ve yapay zekanın okuyabileceği “işletme kimliği” bilgisi (adres, telefon, çalışma alanı) yok.'),
        (8, (site.get('site_haritasi') or {}).get('var'), 'Google’a sayfalarınızı gösteren liste (site haritası) var.', 'Google’a sayfalarınızı gösteren liste (site haritası) yok.'),
        (8, not k.get('Googlebot') and not site.get('noindex'), 'Google sitenizi okuyabiliyor.', 'Siteniz Google’ın okumasına kapalı görünüyor.'),
        (6, ai_acik, 'Yapay zeka asistanları sitenizi okuyabiliyor.', 'Siteniz ChatGPT gibi yapay zeka asistanlarının okumasına kapalı; sizi önermeleri zorlaşır.'),
        (6, g == 0 or (site.get('gorsel_aciklamasiz') or 0) / g <= .2, 'Görsellerin çoğunda açıklama var.', 'Görsellerin çoğunda açıklama yok; Google görselin ne olduğunu anlayamıyor.'),
        (6, (site.get('ssl_kalan_gun') if site.get('ssl_kalan_gun') is not None else 99) > 14, 'Güvenlik sertifikanız güncel.', f'Güvenlik sertifikanızın süresi {site.get("ssl_kalan_gun")} gün içinde doluyor.'),
        (6, site.get('telefon_linki') or site.get('whatsapp_linki') or site.get('form_var'), 'Siteden tek dokunuşla arama, WhatsApp ya da form ile ulaşılabiliyor.', 'Siteden tek dokunuşla arama ya da WhatsApp ile ulaşılamıyor.'),
        (4, site.get('paylasim_onizleme'), 'Site linki paylaşıldığında görselli önizleme çıkıyor.', 'Site linki WhatsApp’ta ya da LinkedIn’de paylaşıldığında görselli önizleme çıkmıyor.'),
        (4, (site.get('kelime_sayisi') or 0) >= 300, 'Ana sayfada yeterince açıklayıcı metin var.', 'Ana sayfada çok az metin var; Google ne yaptığınızı anlamakta zorlanıyor.'),
        (4, site.get('telif_yili') is None or site['telif_yili'] >= date.today().year - 1, 'Site güncel görünüyor.', f'Sitenin alt kısmında {site.get("telif_yili")} yılı yazıyor; site eski görünebilir.'),
    ]


def site_puani(site):
    if not site or not site.get('acildi'): return 0 if site else None
    kt = site_kontrolleri(site)
    return round(sum(a for a, ok, *_ in kt if ok) / sum(a for a, *_ in kt) * 100)


def hiz_puani(site):
    h = (site or {}).get('hiz') or {}
    return h.get('mobil_puan') if h.get('olculdu') else None


def puanla(site, g, rakip_siteler):
    alan = site.get('alan_adi'); firma = g.get('firma') or alan
    p, kiyas, bulgu = {}, {}, {k: [] for k in AGIRLIK}  # bulgu: (iyi_mi, metin, önem 1-5)
    kaynak = {}

    # --- 1) Google aramaları ---
    ar = g.get('aramalar') or []
    hz = [a for a in ar if a.get('tur') != 'marka']
    p['arama'] = arama_puani(ar, alan)
    rakip_alan = {}
    for a in hz:
        for d in a.get('ilk20') or []:
            d = kok_alan(d)
            if d != kok_alan(alan) and not re.search(r'(linkedin|instagram|facebook|youtube|eksisozluk|reddit|medium|wikipedia|donanimhaber|sikayetvar|armut|clutch|sortlist|dijitalajanslar|edvido)\.', d + '.'):
                rakip_alan[d] = rakip_alan.get(d, 0) + sira_puani(sira(a, d))
    eniyi = sorted(rakip_alan, key=lambda d: -rakip_alan[d])[:3]
    if eniyi:
        kiyas['arama'] = ort([arama_puani(ar, d) for d in eniyi]); kaynak['arama'] = 'Aynı aramalarda en üstte çıkan 3 işletme: ' + ', '.join(eniyi)
    for a in ar:
        s = sira(a, alan)
        if a.get('tur') == 'marka':
            if s == 1: bulgu['arama'].append((True, 'Adınız arandığında siteniz ilk sırada çıkıyor.', 1))
            elif s: bulgu['arama'].append((False, f'Adınız arandığında siteniz {s}. sırada; ilk sırada olması beklenir.', 3))
            else: bulgu['arama'].append((False, 'Adınız arandığında siteniz ilk 20 sonuçta görünmüyor.', 5))
    if hz:
        ilk = [a for a in hz if (sira(a, alan) or 99) <= 10]
        if not ilk: bulgu['arama'].append((False, f'Müşterilerin hizmetinizi aradığı {len(hz)} aramanın hiçbirinde ilk sayfada değilsiniz (örnek: “{hz[0]["sorgu"]}”).', 5))
        else: bulgu['arama'].append((len(ilk) == len(hz), f'{len(hz)} hizmet aramasının {len(ilk)} tanesinde ilk sayfadasınız.', 2 if len(ilk) == len(hz) else 3))
        if any(a.get('harita_paketi_var') for a in hz) and not any(a.get('harita_paketi') for a in hz):
            bulgu['arama'].append((False, 'Bazı aramalarda Google en üstte bir harita kutusu gösteriyor; siz o kutuda yoksunuz.', 4))

    # --- 2) Haritalar ve yorumlar ---
    ip = g.get('isletme_profili') or {}; rk = [r for r in (g.get('rakipler') or []) if r.get('puan') is not None]
    if ip:
        if not ip.get('bulundu'):
            p['harita'] = 0
            bulgu['harita'].append((False, 'Google Haritalar’da işletmenize ait bir kayıt bulamadık; yakınınızdan arayan müşteri sizi haritada göremiyor.', 5))
        else:
            puan, yorum, gun, yan = ip.get('puan'), ip.get('yorum_sayisi') or 0, ip.get('son_yorum_gun'), ip.get('son10_yanitlanan')
            p['harita'] = harita_puani(puan, yorum)
            if puan: bulgu['harita'].append((puan >= 4.4, f'Google’daki puanınız {virgul(puan)} ({yorum} yorum).', 2 if puan >= 4.4 else 4))
            if yorum < 20: bulgu['harita'].append((False, f'Yorum sayınız az ({yorum}). Müşteriler karar verirken çok yorumu olan işletmeye yöneliyor.', 4))
            if gun is not None: bulgu['harita'].append((gun <= 90, f'Son yorum {"yaklaşık " + str(round(gun / 30)) + " ay" if gun > 45 else str(gun) + " gün"} önce yazılmış.' + ('' if gun <= 90 else ' Profil hareketsiz görünüyor.'), 1 if gun <= 90 else 3))
            if yan is not None: bulgu['harita'].append((yan >= 7, f'Son 10 yorumun {yan} tanesine yanıt verilmiş.' + ('' if yan >= 7 else ' Yanıtlanan yorumlar yeni müşteriye güven verir.'), 1 if yan >= 7 else 3))
            if ip.get('web_sitesi_bagli') is False: bulgu['harita'].append((False, 'Haritadaki kaydınızda web siteniz bağlı değil.', 3))
            if ip.get('dogrulanmamis'): bulgu['harita'].append((False, 'Haritadaki kayıt sahiplenilmemiş görünüyor; bilgileri başkası değiştirebilir.', 4))
    else:
        p['harita'] = None
    if rk:
        kiyas['harita'] = ort([harita_puani(r['puan'], r.get('yorum_sayisi')) for r in rk[:3]]); kaynak['harita'] = 'Haritada aynı aramada çıkan ilk 3 işletme'
        if ip.get('bulundu'):
            ust = max(rk, key=lambda r: r.get('yorum_sayisi') or 0)
            if (ust.get('yorum_sayisi') or 0) >= 2 * max(1, ip.get('yorum_sayisi') or 0):
                bulgu['harita'].append((False, f'Haritada sizinle aynı aramada çıkan bir işletmenin {ust["yorum_sayisi"]} yorumu var.', 3))

    # --- 3) Yapay zeka asistanları ---
    yz = g.get('yapay_zeka') or []; on = [y for y in yz if y.get('tur') != 'marka']
    if on:
        p['yz'] = round(sum(1 for y in on if y.get('firma_geciyor')) / len(on) * 100)
        say = {}
        for y in on:
            for d in y.get('onerilenler') or []: say[d] = say.get(d, 0) + 1
        en = sorted(say, key=lambda d: -say[d])[:3]
        if en: kiyas['yz'] = ort([say[d] / len(on) * 100 for d in en]); kaynak['yz'] = 'Cevaplarda en çok anılan 3 işletme'
        gecen = sum(1 for y in on if y.get('firma_geciyor'))
        bulgu['yz'].append((gecen > 0, (f'Yapay zekaya hizmetinizle ilgili öneri sorduğumuz {len(on)} sorunun {gecen} tanesinde adınız geçti.' if gecen else f'Yapay zekaya hizmetinizle ilgili öneri sorduğumuz {len(on)} sorunun hiçbirinde adınız geçmedi.') + (f' Onun yerine önerilenler: {", ".join(en)}.' if not gecen and en else ''), 2 if gecen else 4))
    else:
        p['yz'] = None
    for y in [y for y in yz if y.get('tur') == 'marka']:
        if y.get('dogru_tanim') is False: bulgu['yz'].append((False, f'“{firma}” diye sorulduğunda yapay zeka sizi yanlış ya da eksik tanıtıyor' + (f' ({y["not"].rstrip(".")}).' if y.get('not') else '.'), 4))
        elif y.get('dogru_tanim'): bulgu['yz'].append((True, 'Adınız sorulduğunda yapay zeka sizi doğru tanıtıyor.', 1))

    # --- 4) Site sağlığı ---
    p['site'] = site_puani(site)
    if not site.get('acildi'): bulgu['site'].append((False, 'Web siteniz incelediğimiz sırada açılmadı.', 5))
    else:
        for a, ok, iyi, kotu in site_kontrolleri(site): bulgu['site'].append((bool(ok), iyi if ok else kotu, 1 if ok else (4 if a >= 10 else 3 if a >= 8 else 2)))
    rs = [x for x in (site_puani(r) for r in rakip_siteler) if x is not None]
    if rs: kiyas['site'] = ort(rs); kaynak['site'] = 'Rakip siteler: ' + ', '.join(r['alan_adi'] for r in rakip_siteler)

    # --- 5) Hız ---
    p['hiz'] = hiz_puani(site); h = site.get('hiz') or {}
    if p['hiz'] is not None:
        bulgu['hiz'].append((p['hiz'] >= 75, f'Telefonda hız puanınız 100 üzerinden {p["hiz"]}.', 1 if p['hiz'] >= 75 else 4 if p['hiz'] < 50 else 3))
        lcp = h.get('saha_lcp_sn') or h.get('lcp_sn')
        if lcp: bulgu['hiz'].append((lcp <= 2.5, f'Sayfanın ana içeriği telefonda yaklaşık {virgul(lcp)} saniyede görünüyor' + ('.' if lcp <= 2.5 else '; 2,5 saniyenin üstü ziyaretçi kaybettirir.'), 1 if lcp <= 2.5 else 3))
    rh = [x for x in (hiz_puani(r) for r in rakip_siteler) if x is not None]
    if rh: kiyas['hiz'] = ort(rh); kaynak['hiz'] = kaynak.get('site', '').replace('Rakip siteler', 'Rakip siteler')

    def genel(d):
        o = {k: v for k, v in d.items() if v is not None and k in AGIRLIK}
        return round(sum(v * AGIRLIK[k] for k, v in o.items()) / sum(AGIRLIK[k] for k in o)) if o else None
    ortak = [k for k in AGIRLIK if p.get(k) is not None and kiyas.get(k) is not None]
    return p, kiyas, kaynak, genel(p), genel({k: kiyas[k] for k in ortak}), genel({k: p[k] for k in ortak}), bulgu


NE_YAPILIR = {'arama': 'Hizmet ve şehir adınızla aranan sayfaları güçlendirmek', 'harita': 'Google Haritalar kaydını tamamlamak ve düzenli yorum almak',
              'site': 'Sitenin Google’ın ve yapay zekanın okuduğu temel ayarlarını tamamlamak', 'yz': 'Yapay zeka asistanlarının sizi tanıyıp önermesini sağlayacak bilgileri yayınlamak', 'hiz': 'Siteyi telefonda hızlandırmak'}


def oncelikler(bulgu, n=3):
    aday = sorted(((o * AGIRLIK[k], k, m) for k, l in bulgu.items() for iy, m, o in l if not iy), key=lambda x: -x[0])
    secili, alan = [], set()
    for _, k, m in aday:
        if k not in alan: secili.append((k, m)); alan.add(k)
        if len(secili) == n: break
    return secili


# ================= grafikler (saf SVG) =================
def gosterge(p, kiyas):
    r, c = 52, 2 * math.pi * 52; renk = {'yesil': '#4ade80', 'sari': '#fbbf24', 'kirmizi': '#f87171', 'gri': '#94a3b8'}[etiket(p)[1]]
    s = f'<svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="{r}" fill="none" stroke="rgba(255,255,255,.15)" stroke-width="9"/><circle cx="60" cy="60" r="{r}" fill="none" stroke="{renk}" stroke-width="9" stroke-linecap="round" stroke-dasharray="{c * (p or 0) / 100:.1f} {c:.1f}" transform="rotate(-90 60 60)"/>'
    if kiyas is not None:
        a = math.radians(kiyas / 100 * 360 - 90); x1, y1, x2, y2 = 60 + 45 * math.cos(a), 60 + 45 * math.sin(a), 60 + 59 * math.cos(a), 60 + 59 * math.sin(a)
        s += f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#fff" stroke-width="2.2"/>'
    return s + '</svg>'


def radar(p, kiyas, w=260):
    k = list(AGIRLIK); n, cx, cy, R = len(k), w / 2, w / 2 + 6, w * .34
    nok = lambda i, v: (cx + R * v / 100 * math.cos(math.radians(-90 + 360 * i / n)), cy + R * v / 100 * math.sin(math.radians(-90 + 360 * i / n)))
    s = f'<svg viewBox="0 0 {w} {w + 14}" font-family="Open Sans,Arial" font-size="12">'
    kesik = 'stroke-dasharray="4 3"'
    for v in (25, 50, 75, 100):
        s += f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in (nok(i, v) for i in range(n)))}" fill="none" stroke="{"#2f74be" if v == 75 else "#e1e7ee"}" stroke-width="{1.2 if v == 75 else 1}" {kesik if v == 75 else ""}/>'
    for i in range(n):
        x, y = nok(i, 100); s += f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="#e1e7ee"/>'
        lx, ly = nok(i, 122); s += f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" fill="#46566a" font-weight="600">{KISA[k[i]]}</text>'
    for d, renk, op in ((kiyas, GRI, .18), (p, MAVI, .25)):
        pts = [nok(i, d.get(k[i]) or 0) for i in range(n)]
        s += f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{renk}" fill-opacity="{op}" stroke="{renk}" stroke-width="2"/>'
    return s + '</svg>'


def kiyas_cubuk(p, kiyas, w=400):
    satir = [k for k in AGIRLIK]; h = 26 + len(satir) * 44; x0, x1 = 92, w - 30; X = lambda v: x0 + (x1 - x0) * v / 100
    s = f'<svg viewBox="0 0 {w} {h}" font-family="Open Sans,Arial" font-size="11">'
    for v in (0, 25, 50, 75, 100): s += f'<text x="{X(v):.0f}" y="12" text-anchor="middle" fill="#8593a1" font-size="9.5">{v}</text>'
    s += f'<line x1="{X(IYI):.1f}" y1="16" x2="{X(IYI):.1f}" y2="{h - 4}" stroke="{MAVI}" stroke-dasharray="4 3"/>'
    for i, k in enumerate(satir):
        y = 22 + i * 44
        s += f'<text x="0" y="{y + 17}" fill="{KOYU}" font-weight="600" font-size="12">{KISA[k]}</text>'
        for j, (v, renk) in enumerate(((p.get(k), MAVI), (kiyas.get(k), GRI))):
            yy = y + 4 + j * 15
            s += f'<rect x="{x0}" y="{yy}" width="{x1 - x0}" height="11" rx="5" fill="#f1f4f8"/>'
            if v is not None: s += f'<rect x="{x0}" y="{yy}" width="{max(3, X(v) - x0):.1f}" height="11" rx="5" fill="{renk}"/><text x="{X(v) + 5:.1f}" y="{yy + 9.5}" fill="{KOYU}" font-size="10" font-weight="700">{v}</text>'
            else: s += f'<text x="{x0 + 5}" y="{yy + 9.5}" fill="#8593a1" font-size="9.5">ölçülemedi</text>'
    return s + '</svg>'


def sira_grafik(ar, alan, w=460):
    h = 30 + len(ar) * 34; x0, x1 = 190, w - 20; X = lambda s: x0 + (x1 - x0) * (s - 1) / 20
    s = f'<svg viewBox="0 0 {w} {h}" font-family="Open Sans,Arial" font-size="11.5">'
    s += f'<rect x="{x0}" y="18" width="{X(10.5) - x0:.0f}" height="{h - 22}" fill="#eef6ee"/><text x="{(x0 + X(10.5)) / 2:.0f}" y="12" text-anchor="middle" fill="#15803d" font-size="9.5" font-weight="600">1. sayfa</text>'
    s += f'<text x="{(X(10.5) + X(20.5)) / 2:.0f}" y="12" text-anchor="middle" fill="#8593a1" font-size="9.5">2. sayfa</text><text x="{x1 - 2}" y="12" text-anchor="end" fill="#b91c1c" font-size="9.5">yok</text>'
    for i, a in enumerate(ar):
        y = 34 + i * 34; sr = sira(a, alan)
        s += f'<text x="0" y="{y + 4}" fill="{KOYU}">{e(a["sorgu"][:30])}</text><line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="#e1e7ee" stroke-width="6" stroke-linecap="round"/>'
        cx = X(sr) if sr else x1
        s += f'<circle cx="{cx:.1f}" cy="{y}" r="8" fill="{RENK[etiket(sira_puani(sr))[1]]}"/><text x="{cx:.1f}" y="{y + 3.5}" text-anchor="middle" fill="#fff" font-size="9" font-weight="700">{sr or "–"}</text>'
    return s + '</svg>'


def cubuk_liste(satirlar, w=460, birim=''):
    """satirlar: [(etiket, değer, vurgulu_mu, sağ_not)]"""
    m = max([v for _, v, *_ in satirlar if v] or [1]); h = 8 + len(satirlar) * 26; x0, x1 = 170, w - 66
    s = f'<svg viewBox="0 0 {w} {h}" font-family="Open Sans,Arial" font-size="11.5">'
    for i, (et, v, vurgu, notu) in enumerate(satirlar):
        y = 6 + i * 26
        s += f'<text x="0" y="{y + 12}" fill="{KOYU}" font-weight="{700 if vurgu else 400}">{e(et[:30])}</text><rect x="{x0}" y="{y + 2}" width="{x1 - x0}" height="13" rx="6" fill="#f1f4f8"/>'
        if v: s += f'<rect x="{x0}" y="{y + 2}" width="{max(3, (x1 - x0) * v / m):.1f}" height="13" rx="6" fill="{MAVI if vurgu else GRI}"/>'
        s += f'<text x="{x1 + 6}" y="{y + 12.5}" fill="{KOYU}" font-weight="700">{e(notu if notu is not None else (str(v) + birim if v else "0"))}</text>'
    return s + '</svg>'


# ================= HTML =================
CSS = '''@page{size:A4;margin:0}*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Open Sans',Arial,sans-serif;color:#1c2733;font-size:11.5pt;line-height:1.5;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.s{width:210mm;height:297mm;padding:16mm 16mm 26mm;position:relative;overflow:hidden;page-break-after:always;background:#fff}.s:last-child{page-break-after:auto}
h1,h2,h3,.p{font-family:Poppins,Arial,sans-serif}h2{font-size:20pt;line-height:1.2;margin:0 0 3mm;letter-spacing:-.3px}h3{font-size:12.5pt;margin:0 0 2mm}
.ust{display:flex;justify-content:space-between;align-items:center;margin-bottom:8mm}.ust img{height:8mm}.ust span{font-size:8.5pt;color:#6b7a89}
.alt{position:absolute;left:16mm;right:16mm;bottom:9mm;display:flex;justify-content:space-between;gap:6mm;font-size:8pt;color:#8593a1;border-top:1px solid #e3e9ef;padding-top:2.5mm}
.giris{font-size:11.5pt;color:#46566a;margin-bottom:5mm}
.kapak{background:linear-gradient(160deg,#1c2733 0%,#22364d 60%,#2f74be 140%);color:#fff;padding:20mm}
.kapak .logo{height:12mm}.kapak h1{font-size:28pt;line-height:1.15;margin:20mm 0 4mm;letter-spacing:-.6px}.kapak .alt-b{font-size:12.5pt;color:#c6d6e6}
.kapak .firma{margin-top:11mm;font-size:18pt;font-weight:600}.kapak .firma small{display:block;font-size:11.5pt;color:#a8c4df;font-weight:400}
.kgrid{display:grid;grid-template-columns:64mm 1fr;gap:10mm;align-items:center;margin-top:11mm}
.halka{position:relative;width:64mm;height:64mm}.halka svg{width:100%;height:100%}.halka b{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:Poppins,Arial,sans-serif;font-size:34pt;line-height:1}.halka b small{font-size:9.5pt;font-weight:500;color:#c6d6e6;margin-top:2mm}
.kmini{display:grid;gap:2.6mm}.kmini div{display:grid;grid-template-columns:1fr 14mm 14mm;font-size:10.5pt;color:#dbe6f1;border-bottom:1px solid rgba(255,255,255,.12);padding-bottom:2mm}.kmini b{text-align:right;color:#fff}.kmini i{text-align:right;font-style:normal;color:#a8c4df}.kmini .bas{font-size:8.5pt;color:#a8c4df;text-transform:uppercase;letter-spacing:.4px}
.kapak .hazir{position:absolute;left:20mm;right:20mm;bottom:16mm;font-size:10pt;color:#c6d6e6;border-top:1px solid rgba(255,255,255,.2);padding-top:4mm;display:flex;justify-content:space-between}.kapak .hazir b{color:#fff}
.lejant{display:flex;gap:6mm;font-size:9.5pt;color:#46566a;margin:1mm 0 3mm}.lejant span::before{content:"";display:inline-block;width:3mm;height:3mm;border-radius:1mm;margin-right:1.5mm;vertical-align:-.3mm;background:var(--r)}.lejant .h::before{background:none;border-top:1.5px dashed #2f74be;height:0;width:5mm;border-radius:0;vertical-align:.8mm}
.iki{display:grid;grid-template-columns:70mm 1fr;gap:6mm;align-items:center}
.alanlar{display:grid;gap:2.5mm;margin-top:4mm}.alan{display:grid;grid-template-columns:40mm 1fr 30mm;gap:4mm;align-items:center;border:1px solid #e3e9ef;border-radius:3mm;padding:3mm 4mm}
.alan h3{margin:0;font-size:10.5pt}.alan p{font-size:9.8pt;color:#46566a;line-height:1.4}.puan{text-align:right;font-family:Poppins,Arial,sans-serif;font-size:15pt;font-weight:700;line-height:1.1}.puan small{display:block;font-size:8.5pt;font-weight:600;color:#6b7a89}
.yesil{color:#15803d}.sari{color:#b45309}.kirmizi{color:#b91c1c}.gri{color:#8593a1}
.isik{display:inline-block;width:3mm;height:3mm;border-radius:50%;margin-right:2mm;vertical-align:middle}.isik.yesil{background:#16a34a}.isik.sari{background:#f59e0b}.isik.kirmizi{background:#dc2626}.isik.gri{background:#cbd5e1}
.bas2{display:flex;align-items:baseline;justify-content:space-between;gap:4mm;margin:5mm 0 2mm}.bas2 h2{margin:0}.skor{font-family:Poppins,Arial,sans-serif;font-size:11pt;color:#46566a}.skor b{font-size:15pt}
table{width:100%;border-collapse:collapse;font-size:9.8pt;margin:2mm 0 3mm}th{text-align:left;font-size:8.5pt;color:#6b7a89;font-weight:600;padding:2mm 2.5mm;border-bottom:1.5px solid #d5dee8;text-transform:uppercase}td{padding:2.2mm 2.5mm;border-bottom:1px solid #e9eef3;vertical-align:top}td.k{font-weight:600}
.liste{list-style:none;display:grid;gap:1.8mm}.liste li{display:grid;grid-template-columns:5.5mm 1fr;font-size:10.5pt;line-height:1.42}.liste li i{font-style:normal;font-weight:700}
.kart{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm;margin:2mm 0 4mm}.kart div{border:1px solid #e3e9ef;border-radius:3mm;padding:3mm}.kart b{display:block;font-family:Poppins,Arial,sans-serif;font-size:16pt;line-height:1.1}.kart span{font-size:8.8pt;color:#6b7a89}
.graf{margin:1mm 0 3mm}.graf svg{width:100%;height:auto;display:block}.not{font-size:8.8pt;color:#6b7a89;margin-top:2mm}
.oncelik{counter-reset:o;list-style:none;display:grid;gap:3mm;margin:2mm 0 6mm}.oncelik li{counter-increment:o;display:grid;grid-template-columns:9mm 1fr;gap:3mm;border:1px solid #e3e9ef;border-radius:3mm;padding:4mm}.oncelik li::before{content:counter(o);font-family:Poppins,Arial,sans-serif;font-weight:700;font-size:14pt;color:#2f74be}.oncelik b{display:block;margin-bottom:.5mm}.oncelik span{font-size:10pt;color:#46566a}
.cta{background:#1c2733;color:#fff;border-radius:4mm;padding:6mm 7mm;display:grid;grid-template-columns:1fr auto;gap:5mm;align-items:center}.cta h3{font-size:14pt;margin-bottom:1.5mm}.cta p{font-size:10.5pt;color:#c6d6e6}
.cta a.btn{background:#2f74be;color:#fff;text-decoration:none;font-family:Poppins,Arial,sans-serif;font-weight:600;font-size:11.5pt;padding:3.5mm 6mm;border-radius:2.5mm;white-space:nowrap}.cta .link{grid-column:1/-1;font-size:9pt;color:#a8c4df;word-break:break-all}.cta .link a{color:#a8c4df}
.imza{display:grid;grid-template-columns:1fr 1.25fr;gap:7mm;margin-top:7mm;font-size:10pt;color:#33414f;line-height:1.55}.imza b{font-size:11.5pt;color:#1c2733}.imza a{color:#2f74be;text-decoration:none}.kunye{font-size:9pt;color:#46566a}
.iki-sut{grid-template-columns:1fr 1fr;column-gap:6mm}.iki-sut li{font-size:9.6pt}.kutu{background:#f2f6fa;border-radius:3mm;padding:4mm 5mm;margin-top:4mm;font-size:10pt;color:#33414f}.kutu ul{margin:1mm 0 0 5mm}'''


def fontlar():
    """Yazı tipleri skill'in içinde: rapor internet bağlantısı olmadan da aynı görünür."""
    d = KOK / 'assets' / 'fonts'; css = (d / 'fonts.css').read_text(encoding='utf-8')
    return re.sub(r'url\(([^)]+\.woff2)\)', lambda m: "url(data:font/woff2;base64," + base64.b64encode((d / m.group(1)).read_bytes()).decode() + ")", css)


def uret(klasor):
    k = Path(klasor); site = json.load(open(k / 'site.json', encoding='utf-8')); g = json.load(open(k / 'gozlem.json', encoding='utf-8'))
    rakip = [json.load(open(f, encoding='utf-8')) for f in sorted(k.glob('rakip-*.json'))]
    cfg = json.load(open(KOK / 'config' / 'gonderen.json', encoding='utf-8')); ki, sr = cfg['kisi'], cfg['sirket']
    p, kiyas, kaynak, genel, genel_k, genel_ortak, bulgu = puanla(site, g, rakip)
    onc = oncelikler(bulgu); alan = site['alan_adi']; firma = g.get('firma') or alan; tarih = tarih_tr(g.get('tarih') or site.get('tarih'))
    b64 = lambda f: 'data:image/png;base64,' + base64.b64encode((KOK / 'assets' / f).read_bytes()).decode()
    logo, logo_b = b64('endify-logo.png'), b64('endify-logo-beyaz.png'); web = sr['web'].replace('https://', '')
    ust = f'<div class="ust"><img src="{logo}" alt="Endify"><span>{e(firma)} · Google ve yapay zeka görünürlük raporu</span></div>'
    alt = lambda n: f'<div class="alt"><span>{e(sr["unvan"])} · {e(web)} · {e(ki["ad"])}, {e(ki["eposta"])}</span><span>{e(tarih)} · {n}/6</span></div>'
    lej = f'<div class="lejant"><span style="--r:{MAVI}">{e(firma)}</span><span style="--r:{GRI}">Rakip ortalaması</span><span class="h">İyi seviye ({IYI})</span></div>'
    lst = lambda kk: ''.join(f'<li><i class="{"yesil" if iy else "kirmizi"}">{"✓" if iy else "!"}</i><span>{e(m)}</span></li>' for iy, m, _ in sorted(bulgu[kk], key=lambda x: (x[0], -x[2])))
    skor = lambda kk: f'<span class="skor">Siz <b class="{etiket(p[kk])[1]}">{p[kk] if p[kk] is not None else "–"}</b> · Rakip ort. <b>{kiyas.get(kk, "–")}</b> · İyi seviye <b>{IYI}</b></span>'
    ozet = {}
    for kk in AGIRLIK:
        l = sorted(bulgu[kk], key=lambda x: (x[0], -x[2])); ozet[kk] = l[0][1] if l else 'Bu alan bu incelemede ölçülemedi.'
    S = []
    # 1 Kapak
    mini = '<div class="bas"><span>Başlık</span><i>Siz</i><i>Rakip</i></div>' + ''.join(f'<div><span>{AD[kk]}</span><b>{p[kk] if p[kk] is not None else "–"}</b><i>{kiyas.get(kk, "–")}</i></div>' for kk in AGIRLIK)
    S.append(f'''<div class="s kapak"><img class="logo" src="{logo_b}" alt="Endify"><h1>Google ve yapay zeka<br>görünürlük raporu</h1>
<p class="alt-b">İşletmenizin internette nasıl bulunduğunu, rakiplerinizle karşılaştırarak sade bir dille anlatan inceleme.</p>
<p class="firma">{e(firma)}<small>{e(alan)} · {e(tarih)}</small></p>
<div class="kgrid"><div class="halka">{gosterge(genel, genel_k)}<b>{genel if genel is not None else "–"}<small>100 üzerinden · {etiket(genel)[0]}</small></b></div>
<div class="kmini">{mini}<div style="border:0"><span>Genel puan</span><b>{genel if genel is not None else "–"}</b><i>{genel_k if genel_k is not None else "–"}</i></div><p style="font-size:9pt;color:#a8c4df;margin-top:1mm">Halkadaki beyaz çizgi rakiplerinizin ortalamasını gösterir. 75 ve üstü iyi seviyedir.</p></div></div>
<div class="hazir"><span>Hazırlayan: <b>{e(ki["ad"])}</b>, {e(ki["unvan"])} · {e(ki["eposta"])}</span><span>{e(web)}</span></div></div>''')
    # 2 Bir bakışta
    satir = ''.join(f'<div class="alan"><h3><span class="isik {etiket(p[kk])[1]}"></span>{AD[kk]}</h3><p>{e(ozet[kk])}</p><div class="puan {etiket(p[kk])[1]}">{p[kk] if p[kk] is not None else "–"}<small>Rakip ort. {kiyas.get(kk, "–")}</small></div></div>' for kk in AGIRLIK)
    fark = (genel_ortak - genel_k) if genel_ortak is not None and genel_k is not None else None
    fcum = '' if fark is None else (f'Karşılaştırılabilen başlıklarda rakiplerinizin ortalamasının {abs(fark)} puan {"üstündesiniz" if fark > 0 else "gerisindesiniz"}.' if fark else 'Karşılaştırılabilen başlıklarda rakiplerinizle aynı seviyedesiniz.')
    S.append(f'''<div class="s">{ust}<h2>Bir bakışta</h2><p class="giris">Beş başlığa baktık ve her birini 100 üzerinden puanladık. Aynı ölçüyü rakiplerinize de uyguladık. Genel puanınız <b>{genel}</b>, rakip ortalaması <b>{genel_k if genel_k is not None else "–"}</b>. {fcum}</p>
{lej}<div class="iki"><div class="graf">{radar(p, kiyas)}</div><div class="graf">{kiyas_cubuk(p, kiyas)}</div></div>
<div class="alanlar">{satir}</div>
<p class="not">Puanlar: 75 ve üstü iyi, 50-74 geliştirilebilir, 50 altı zayıf. Rakip ortalaması, aynı aramalarda ve haritada öne çıkan işletmelerin herkese açık bilgileriyle hesaplandı.</p>{alt(2)}</div>''')
    # 3 Aramalar
    ar = g.get('aramalar') or []
    tab = ''.join(f'<tr><td class="k">{e(a["sorgu"])}</td><td>{"Firma adı" if a.get("tur") == "marka" else "Hizmet"}</td><td class="{etiket(sira_puani(sira(a, alan)))[1]}">{(str(sira(a, alan)) + ". sıra") if sira(a, alan) else "İlk 20’de yok"}</td><td>{"— (en üstte sizsiniz)" if sira(a, alan) == 1 else e(next((d for d in (a.get("ilk20") or []) if kok_alan(d) != kok_alan(alan)), a.get("ilk_sirada") or ""))}</td></tr>' for a in ar)
    rk_ar = ''.join(f'<li><i class="gri">·</i><span>{e(d)}</span></li>' for d in (kaynak.get("arama", "").split(": ")[1].split(", ") if kaynak.get("arama") else []))
    S.append(f'''<div class="s">{ust}<div class="bas2"><h2>Google aramaları</h2>{skor("arama")}</div>
<p class="giris">Müşterilerinizin yazabileceği aramaları Google’da yaptık ve sitenizin kaçıncı sırada çıktığına baktık. Arayanlar çoğunlukla ilk sayfadaki sonuçlara tıklar; yeşil alan ilk sayfayı gösteriyor.</p>
<div class="graf">{sira_grafik(ar, alan)}</div>
<table><tr><th>Arama</th><th>Tür</th><th>Sizin sıranız</th><th>Sizden önce çıkan ilk site</th></tr>{tab or "<tr><td colspan=4>Arama yapılamadı.</td></tr>"}</table>
<ul class="liste">{lst("arama")}</ul>
{f'<div class="kutu"><b>Bu aramalarda en görünür rakipler</b><ul class="liste" style="margin-top:2mm">{rk_ar}</ul></div>' if rk_ar else ''}{alt(3)}</div>''')
    # 4 Haritalar + yapay zeka
    ip = g.get('isletme_profili') or {}; rk = (g.get('rakipler') or [])[:3]
    kart = f'''<div class="kart"><div><b>{virgul(ip.get("puan") or "–")}</b><span>Google puanı</span></div><div><b>{ip.get("yorum_sayisi") or 0}</b><span>yorum</span></div><div><b>{e(ip.get("son_yorum") or "–")}</b><span>son yorum</span></div><div><b>{ip.get("son10_yanitlanan") if ip.get("son10_yanitlanan") is not None else "–"}/10</b><span>yanıtlanan yorum</span></div></div>''' if ip.get('bulundu') else ''
    yrum = [(firma, ip.get('yorum_sayisi') or 0, True, (f'{ip.get("yorum_sayisi") or 0} · {virgul(ip.get("puan"))}★' if ip.get('bulundu') else 'kayıt yok'))] + [(r['ad'], r.get('yorum_sayisi') or 0, False, f'{r.get("yorum_sayisi") or 0} · {virgul(r.get("puan"))}★') for r in rk]
    yz = g.get('yapay_zeka') or []; on = [y for y in yz if y.get('tur') != 'marka']; say = {}
    for y in on:
        for d in y.get('onerilenler') or []: say[d] = say.get(d, 0) + 1
    yzs = [(firma, sum(1 for y in on if y.get('firma_geciyor')), True, f'{sum(1 for y in on if y.get("firma_geciyor"))}/{len(on)}')] + [(d, n, False, f'{n}/{len(on)}') for d, n in sorted(say.items(), key=lambda x: -x[1])[:4]]
    yt = ''.join(f'<tr><td class="k">{e(y["soru"])}</td><td class="{"yesil" if (y.get("firma_geciyor") if y.get("tur") != "marka" else y.get("dogru_tanim")) else "kirmizi"}">{("Evet" if y.get("firma_geciyor") else "Hayır") if y.get("tur") != "marka" else ("Doğru" if y.get("dogru_tanim") else "Yanlış / eksik")}</td></tr>' for y in yz)
    S.append(f'''<div class="s">{ust}<div class="bas2"><h2 style="font-size:17pt">Google Haritalar ve yorumlar</h2>{skor("harita")}</div>
<p class="giris" style="margin-bottom:3mm">“Yakınımdaki ...” diye arayan müşteri önce haritaya ve yıldızlara bakar. Sizi, aynı aramada haritada çıkan işletmelerle karşılaştırdık.</p>
{kart}<div class="graf">{cubuk_liste(yrum)}</div><ul class="liste">{lst("harita")}</ul>
<div class="bas2" style="margin-top:7mm"><h2 style="font-size:17pt">Yapay zeka asistanları</h2>{skor("yz")}</div>
<p class="giris" style="margin-bottom:3mm">Müşterinin soracağı gibi soruları Google’ın yapay zeka asistanına sorduk. Grafik, cevaplarda kimin kaç kez önerildiğini gösteriyor.</p>
<div class="graf">{cubuk_liste(yzs) if on else ""}</div><table><tr><th>Sorduğumuz soru</th><th>Adınız geçti mi?</th></tr>{yt}</table><ul class="liste">{lst("yz")}</ul>{alt(4)}</div>''')
    # 5 Site + hız
    sitev = [(firma, p.get('site') or 0, True, None)] + [(r['alan_adi'], site_puani(r) or 0, False, None) for r in rakip]
    hizv = [(firma, p.get('hiz'), True, None if p.get('hiz') is not None else 'ölçülemedi')] + [(r['alan_adi'], hiz_puani(r), False, None if hiz_puani(r) is not None else 'ölçülemedi') for r in rakip]
    S.append(f'''<div class="s">{ust}<div class="bas2"><h2>Web sitesinin sağlığı</h2>{skor("site")}</div>
<p class="giris" style="margin-bottom:3mm">Google’ın ve yapay zeka asistanlarının sitenizi doğru okuyabilmesi için gereken 15 temel ayara baktık. Aynı kontrolü rakip sitelere de yaptık.</p>
<div class="graf">{cubuk_liste(sitev)}</div><ul class="liste iki-sut">{lst("site")}</ul>
<div class="bas2" style="margin-top:6mm"><h2 style="font-size:17pt">Hız ve telefonda görünüm</h2>{skor("hiz")}</div>
<p class="giris" style="margin-bottom:3mm">Google’ın kendi ölçüm aracıyla sitenin telefonda ne kadar hızlı açıldığına baktık. Yavaş açılan siteden ziyaretçi beklemeden çıkar.</p>
<div class="graf">{cubuk_liste(hizv)}</div><ul class="liste">{lst("hiz") or '<li><i class="gri">–</i><span>Hız ölçümü bu incelemede yapılamadı.</span></li>'}</ul>{alt(5)}</div>''')
    # 6 Öncelikler + iletişim
    ol = ''.join(f'<li><div><b>{e(NE_YAPILIR[kk])}</b><span>Neden: {e(m)}</span></div></li>' for kk, m in onc)
    S.append(f'''<div class="s">{ust}<h2>Önce ne yapılmalı?</h2><p class="giris">Bulduklarımızın içinden, müşteri kazanmanıza en çok etki edecek üç başlık:</p><ol class="oncelik">{ol}</ol>
<div class="cta"><div><h3>Ücretsiz 30 dakikalık görüşme</h3><p>Raporu birlikte açalım; hangi adımın sizin için en hızlı sonuç vereceğini konuşalım. Detaylı bilgi ve destek için takvimden size uygun saati seçebilirsiniz.</p></div><a class="btn" href="{e(sr["randevu"])}">Randevu oluşturun</a><span class="link">Randevu bağlantısı: <a href="{e(sr["randevu"])}">{e(sr["randevu"])}</a></span></div>
<div class="imza"><div><b>{e(ki["ad"])}</b><br>{e(ki["unvan"])}, {e(sr["ad"])}<br>E-posta: <a href="mailto:{e(ki["eposta"])}">{e(ki["eposta"])}</a><br>Web: <a href="{e(sr["web"])}">{e(web)}</a></div>
<div class="kunye"><b style="font-size:10.5pt;color:#1c2733">{e(sr["unvan"])}</b><br>{e(sr["adres"])}<br>Telefon: {e(sr["telefon"])} · {e(sr["eposta"])}<br>MERSİS No: {e(sr["mersis"])}<br>KEP: {e(sr["kep"])}</div></div>
<p class="not" style="margin-top:7mm">Bu rapor {e(tarih)} tarihinde, herkesin görebildiği bilgilerle hazırlanmıştır; sitenize ya da hesaplarınıza erişilmemiştir. Sıralama ve yapay zeka cevapları kişiye, konuma ve zamana göre değişebilir. Rakip karşılaştırması yalnız herkese açık bilgilerle yapılmıştır.</p>{alt(6)}</div>''')

    h = f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>{e(firma)} · Google ve yapay zeka görünürlük raporu</title><style>{fontlar()}{CSS}</style></head><body>{"".join(S)}</body></html>'
    (k / 'rapor.html').write_text(h, encoding='utf-8')
    pdf = k / f'{re.sub(r"[^a-z0-9]+", "-", alan.lower()).strip("-")}-google-gorunurluk-raporu.pdf'
    bas(k / 'rapor.html', pdf)
    eposta(k, g, site, firma, alan, genel, genel_k, bulgu, onc, ki, sr, web)
    oz = {'firma': firma, 'alan_adi': alan, 'tarih': g.get('tarih'), 'genel_puan': genel, 'rakip_ortalamasi': genel_k, 'genel_etiket': etiket(genel)[0],
          'alanlar': p, 'kiyas': kiyas, 'kiyas_kaynagi': kaynak, 'oncelikler': [m for _, m in onc], 'pdf': pdf.name}
    (k / 'ozet.json').write_text(json.dumps(oz, ensure_ascii=False, indent=1), encoding='utf-8'); print(json.dumps(oz, ensure_ascii=False, indent=1))


def eposta(k, g, site, firma, alan, genel, genel_k, bulgu, onc, ki, sr, web):
    selam = f'Merhaba {g["yetkili"]},' if g.get('yetkili') else f'Merhaba {firma} ekibi,'
    iyi = next((m for kk in ('harita', 'arama', 'hiz', 'site', 'yz') for iy, m, _ in bulgu[kk] if iy), None)
    madde = ([f'• {iyi}'] if iyi else []) + [f'• {m}' for _, m in onc[:2]]
    kar = f' Aynı ölçüyle rakiplerinizin ortalaması {genel_k}.' if genel_k is not None else ''
    imza = f'Saygılarımla,\n{ki["ad"]}\n{ki["unvan"]} | {sr["ad"]}\n{ki["eposta"]} · {web}'
    (k / 'eposta-ilk.txt').write_text(f'''Konu: {firma} Google’da nasıl görünüyor? Kısa bir not

{selam}

{alan} sitesine ve {firma} adının Google’daki görünümüne kısaca baktık. 100 üzerinden {genel} puan çıktı.{kar} Dikkatimizi çekenler:

{chr(10).join(madde)}

Bunların ne anlama geldiğini grafiklerle ve sade bir dille anlatan 6 sayfalık ücretsiz bir rapor hazırladık. Göndermemi ister misiniz? Bu e-postaya “evet” yazmanız yeterli.

{imza}

Bu tür e-postaları almak istemezseniz yanıt olarak belirtmeniz yeterli; size bir daha yazmayız.
''', encoding='utf-8')
    (k / 'eposta-rapor.txt').write_text(f'''Konu: Re: {firma} Google’da nasıl görünüyor? Raporunuz ekte

{selam}

İlginiz için teşekkürler. {firma} için hazırladığımız raporu ekte bulabilirsiniz. Genel puanınız 100 üzerinden {genel}{f", rakiplerinizin ortalaması {genel_k}" if genel_k is not None else ""}. En çok fark yaratacak üç başlığı son sayfada sıraladık.

Raporu birlikte açmak isterseniz 30 dakikalık ücretsiz bir görüşme yapabiliriz. Size uygun saati buradan seçebilirsiniz:
{sr["randevu"]}

{imza}
''', encoding='utf-8')


def bas(html_yol, pdf_yol):
    """Önce Playwright (kuruluysa), yoksa Chrome'un kendi PDF basıcısı."""
    html_yol, pdf_yol = Path(html_yol).resolve(), Path(pdf_yol).resolve()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            for kanal in ('chrome', None):
                try: tb = pw.chromium.launch(channel=kanal) if kanal else pw.chromium.launch(); break
                except Exception: tb = None
            if tb:
                s = tb.new_page(); s.goto(html_yol.as_uri(), wait_until='networkidle', timeout=60000); s.evaluate('document.fonts.ready')
                s.pdf(path=str(pdf_yol), format='A4', print_background=True, margin={'top': '0', 'right': '0', 'bottom': '0', 'left': '0'}); tb.close()
                print(f'PDF hazır: {pdf_yol}'); return
    except ImportError:
        pass
    adaylar = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
               'google-chrome', 'chromium', r'C:\Program Files\Google\Chrome\Application\chrome.exe']
    t = next((a if os.path.isfile(a) else shutil.which(a) for a in adaylar if os.path.isfile(a) or shutil.which(a)), None)
    if not t: sys.exit('Chrome bulunamadı: PDF için Google Chrome gerekli. rapor.html hazır; tarayıcıda açıp PDF olarak kaydedebilirsiniz.')
    import time
    if pdf_yol.exists(): pdf_yol.unlink()
    with tempfile.TemporaryDirectory() as prof:
        # Chrome bazen PDF'i yazdıktan sonra kapanmıyor: dosya boyutu sabitlenince süreci biz kapatırız
        pr = subprocess.Popen([t, '--headless=new', '--disable-gpu', '--no-first-run', '--no-pdf-header-footer', f'--user-data-dir={prof}',
                               f'--print-to-pdf={pdf_yol}', html_yol.as_uri()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        son, sabit, bas_t = -1, 0, time.time()
        while time.time() - bas_t < 180:
            time.sleep(1)
            if pr.poll() is not None and pdf_yol.exists(): break
            boy = pdf_yol.stat().st_size if pdf_yol.exists() else -1
            sabit = sabit + 1 if boy > 0 and boy == son else 0; son = boy
            if sabit >= 3: break
        if pr.poll() is None: pr.terminate()
        try: pr.wait(10)
        except Exception: pr.kill()
    if not pdf_yol.exists(): sys.exit('PDF oluşturulamadı. rapor.html hazır; tarayıcıda açıp PDF olarak kaydedebilirsiniz.')
    print(f'PDF hazır: {pdf_yol}')


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    uret(sys.argv[1])

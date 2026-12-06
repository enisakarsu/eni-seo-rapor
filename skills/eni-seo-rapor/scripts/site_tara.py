#!/usr/bin/env python3
"""Bir web sitesinin ana sayfasını tarar ve temel SEO/GEO sağlığını JSON olarak yazar. Yalnız Python standart kitaplığı.

Kullanım: python3 site_tara.py ornek.com [-o site.json] [--psi-yok]
PageSpeed (hız) ölçümü için isteğe bağlı anahtar: PSI_API_KEY ortam değişkeni ya da ~/.config/eni-seo-rapor/psi_api_key
"""
import argparse, json, os, re, socket, ssl, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 eni-seo-rapor'
AI_BOTLAR = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-User', 'PerplexityBot', 'Google-Extended', 'Bingbot']


def getir(url, zaman=20, yontem='GET'):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'tr-TR,tr;q=0.9'}, method=yontem)
    t = time.time()
    try:
        r = urllib.request.urlopen(req, timeout=zaman, context=ssl.create_default_context())
        govde = r.read(3_000_000) if yontem == 'GET' else b''
        return {'durum': r.status, 'son_adres': r.geturl(), 'sure_ms': int((time.time() - t) * 1000), 'govde': govde, 'basliklar': dict(r.headers)}
    except urllib.error.HTTPError as e:
        return {'durum': e.code, 'son_adres': url, 'sure_ms': int((time.time() - t) * 1000), 'govde': e.read(500_000) if yontem == 'GET' else b'', 'basliklar': dict(e.headers or {})}
    except Exception as e:
        return {'durum': None, 'hata': f'{type(e).__name__}: {e}'[:200], 'son_adres': url, 'sure_ms': int((time.time() - t) * 1000), 'govde': b'', 'basliklar': {}}


def coz(b, basliklar):
    m = re.search(r'charset=([\w-]+)', basliklar.get('Content-Type', '') or '')
    for kod in ([m.group(1)] if m else []) + ['utf-8', 'windows-1254', 'latin-1']:
        try:
            return b.decode(kod)
        except Exception:
            pass
    return b.decode('utf-8', 'replace')


class Ayristir(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.meta, self.h1, self.ld, self.linkler, self.img, self.img_altsiz = '', {}, [], [], [], 0, 0
        self.lang, self.canonical, self._yer, self._buf, self.metin = '', '', None, '', []
        self.gizli = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or '') for k, v in attrs}
        if tag == 'html': self.lang = a.get('lang', '')
        elif tag == 'meta':
            k = (a.get('name') or a.get('property') or a.get('http-equiv') or '').lower()
            if k: self.meta.setdefault(k, a.get('content', ''))
        elif tag == 'link' and 'canonical' in a.get('rel', '').lower(): self.canonical = a.get('href', '')
        elif tag == 'a': self.linkler.append(a.get('href', ''))
        elif tag == 'img':
            self.img += 1
            if 'alt' not in a: self.img_altsiz += 1  # alt="" süs görselinde doğrudur; yalnız hiç alt olmayanlar sayılır
        elif tag == 'script' and 'ld+json' in a.get('type', ''): self._yer, self._buf = 'ld', ''
        elif tag in ('title', 'h1'): self._yer, self._buf = tag, ''
        if tag in ('script', 'style', 'noscript', 'svg'): self.gizli += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript', 'svg') and self.gizli: self.gizli -= 1
        if self._yer == 'ld' and tag == 'script': self.ld.append(self._buf); self._yer = None
        elif self._yer == tag == 'title': self.title = self.title or self._buf.strip(); self._yer = None
        elif self._yer == tag == 'h1': self.h1.append(re.sub(r'\s+', ' ', self._buf).strip()); self._yer = None

    def handle_data(self, d):
        if self._yer: self._buf += d
        if not self.gizli and d.strip(): self.metin.append(d.strip())


def ld_turleri(bloklar):
    turler = set()
    def gez(x):
        if isinstance(x, dict):
            t = x.get('@type')
            for v in (t if isinstance(t, list) else [t]):
                if isinstance(v, str): turler.add(v)
            for v in x.values(): gez(v)
        elif isinstance(x, list):
            for v in x: gez(v)
    for b in bloklar:
        try: gez(json.loads(b))
        except Exception: pass
    return sorted(turler)


def robots_analiz(metin):
    """Her bot için tüm siteyi (Disallow: /) kapatıyor mu?"""
    gruplar, ajanlar, kurallar = [], [], []
    for satir in metin.splitlines():
        satir = satir.split('#')[0].strip()
        if ':' not in satir: continue
        k, v = [x.strip() for x in satir.split(':', 1)]
        k = k.lower()
        if k == 'user-agent':
            if kurallar: gruplar.append((ajanlar, kurallar)); ajanlar, kurallar = [], []
            ajanlar.append(v.lower())
        elif k in ('disallow', 'allow'): kurallar.append((k, v))
    if ajanlar: gruplar.append((ajanlar, kurallar))
    def kapali(bot):
        b = bot.lower()
        uyan = [g for g in gruplar if b in g[0]] or [g for g in gruplar if '*' in g[0]]
        for _, kr in uyan:
            if ('disallow', '/') in kr and ('allow', '/') not in kr: return True
        return False
    return {b: kapali(b) for b in ['Googlebot'] + AI_BOTLAR}


def site_haritasi(kok, robots_metin):
    adresler = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', robots_metin) or [kok + '/sitemap.xml', kok + '/sitemap_index.xml']
    for u in adresler[:3]:
        r = getir(u, 20)
        if r['durum'] == 200 and b'<loc' in r['govde']:
            g = r['govde'].decode('utf-8', 'replace'); locs = re.findall(r'<loc>\s*([^<]+?)\s*</loc>', g)
            if '<sitemapindex' in g:
                toplam = 0
                for alt in locs[:15]:
                    a = getir(alt, 20)
                    toplam += len(re.findall(rb'<url>', a['govde'])) if a['durum'] == 200 else 0
                return {'var': True, 'adres': u, 'sayfa_sayisi': toplam, 'dizin': True}
            return {'var': True, 'adres': u, 'sayfa_sayisi': len(locs)}
    return {'var': False}


def ssl_gun(alan):
    try:
        with socket.create_connection((alan, 443), timeout=10) as s:
            with ssl.create_default_context().wrap_socket(s, server_hostname=alan) as t:
                bitis = datetime.strptime(t.getpeercert()['notAfter'], '%b %d %H:%M:%S %Y %Z').replace(tzinfo=timezone.utc)
                return (bitis - datetime.now(timezone.utc)).days
    except Exception:
        return None


def hiz(url):
    anahtar = os.environ.get('PSI_API_KEY') or (open(os.path.expanduser('~/.config/eni-seo-rapor/psi_api_key')).read().strip() if os.path.exists(os.path.expanduser('~/.config/eni-seo-rapor/psi_api_key')) else '')
    q = {'url': url, 'strategy': 'mobile', 'category': 'performance', 'locale': 'tr'}
    if anahtar: q['key'] = anahtar
    try:
        r = urllib.request.urlopen('https://www.googleapis.com/pagespeedonline/v5/runPagespeed?' + urllib.parse.urlencode(q), timeout=120)
        d = json.load(r)
    except Exception as e:
        return {'olculdu': False, 'neden': ('Google kotası doldu; anahtar ekleyin' if '429' in str(e) else str(e)[:120])}
    lh = d.get('lighthouseResult', {}); au = lh.get('audits', {})
    saha = d.get('loadingExperience', {}).get('metrics', {})
    return {'olculdu': True, 'mobil_puan': round((lh.get('categories', {}).get('performance', {}).get('score') or 0) * 100),
            'lcp_sn': round(au.get('largest-contentful-paint', {}).get('numericValue', 0) / 1000, 1),
            'cls': round(au.get('cumulative-layout-shift', {}).get('numericValue', 0), 3),
            'saha_lcp_sn': round(saha['LARGEST_CONTENTFUL_PAINT_MS']['percentile'] / 1000, 1) if 'LARGEST_CONTENTFUL_PAINT_MS' in saha else None}


def tara(girdi, psi=True):
    alan = re.sub(r'^https?://', '', girdi.strip()).split('/')[0].lower()
    ana = getir(f'https://{alan}/')
    if ana['durum'] is None and not alan.startswith('www.'):
        alan2 = 'www.' + alan; ana2 = getir(f'https://{alan2}/')
        if ana2['durum']: alan, ana = alan2, ana2
    son = ana['son_adres']; kok = '{0.scheme}://{0.netloc}'.format(urllib.parse.urlparse(son))
    http = getir(f'http://{alan}/', 15)
    html = coz(ana['govde'], ana['basliklar']); p = Ayristir()
    try: p.feed(html)
    except Exception: pass
    metin = ' '.join(p.metin); kelime = len(re.findall(r'\w+', metin))
    yil = [int(y) for y in re.findall(r'(?:©|&copy;|telif|copyright)\D{0,12}((?:19|20)\d\d)', html, re.I)]
    rob = getir(kok + '/robots.txt', 15); rob_m = coz(rob['govde'], rob['basliklar']) if rob['durum'] == 200 else ''
    linkler = [l for l in p.linkler if l]
    ic = [l for l in linkler if l.startswith('/') or urllib.parse.urlparse(l).netloc.endswith(alan.removeprefix('www.'))]
    sonuc = {
        'tarih': datetime.now().strftime('%Y-%m-%d %H:%M'), 'alan_adi': alan.removeprefix('www.'), 'adres': son,
        'acildi': ana['durum'] == 200, 'durum_kodu': ana['durum'], 'hata': ana.get('hata'),
        'sure_ms': ana['sure_ms'], 'sayfa_kb': round(len(ana['govde']) / 1024),
        'https': son.startswith('https://'), 'http_yonleniyor': (http['son_adres'] or '').startswith('https://'),
        'ssl_kalan_gun': ssl_gun(urllib.parse.urlparse(son).hostname or alan),
        'baslik': p.title, 'baslik_uzunluk': len(p.title),
        'aciklama': p.meta.get('description', ''), 'aciklama_uzunluk': len(p.meta.get('description', '')),
        'h1': p.h1[:5], 'h1_sayisi': len(p.h1), 'dil': p.lang, 'mobil_uyumlu_etiket': 'width=device-width' in p.meta.get('viewport', ''),
        'canonical': p.canonical, 'noindex': 'noindex' in p.meta.get('robots', '').lower(),
        'paylasim_onizleme': bool(p.meta.get('og:title') and p.meta.get('og:image')),
        'yapisal_veri': ld_turleri(p.ld), 'gorsel_sayisi': p.img, 'gorsel_aciklamasiz': p.img_altsiz,
        'kelime_sayisi': kelime, 'ic_link_sayisi': len(ic),
        'telefon_linki': any(l.startswith('tel:') for l in linkler), 'whatsapp_linki': any('wa.me' in l or 'whatsapp' in l.lower() for l in linkler),
        'form_var': '<form' in html.lower(), 'blog_var': any(re.search(r'/(blog|haber|makale|yazilar|icerik)', l, re.I) for l in ic),
        'altyapi': p.meta.get('generator', '') or ('WordPress' if 'wp-content' in html else 'Wix' if 'wix.com' in html else 'Shopify' if 'cdn.shopify' in html else 'İkas' if 'ikas' in html.lower() else ''),
        'telif_yili': max(yil) if yil else None,
        'robots_var': rob['durum'] == 200, 'robots_kapali': robots_analiz(rob_m),
        'site_haritasi': site_haritasi(kok, rob_m), 'llms_txt': getir(kok + '/llms.txt', 10)['durum'] == 200,
        'metin_ornegi': metin[:1500],
    }
    sonuc['hiz'] = hiz(son) if psi and sonuc['acildi'] else {'olculdu': False, 'neden': 'atlandı'}
    return sonuc


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('site'); ap.add_argument('-o', '--cikti'); ap.add_argument('--psi-yok', action='store_true')
    a = ap.parse_args(); s = tara(a.site, not a.psi_yok)
    j = json.dumps(s, ensure_ascii=False, indent=1)
    if a.cikti: open(a.cikti, 'w', encoding='utf-8').write(j); print(f"site.json yazıldı: {a.cikti} (açıldı: {s['acildi']}, hız: {s['hiz'].get('mobil_puan', '-')})")
    else: print(j)

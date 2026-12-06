#!/usr/bin/env python3
"""Google'ın arama önerilerini getirir: bir ifadenin gerçekten aranıp aranmadığını görmek için.
Kullanım: python3 oneri.py "diş kliniği kadıköy" "implant fiyatları" ..."""
import json, sys, urllib.parse, urllib.request
for k in sys.argv[1:]:
    u = 'https://suggestqueries.google.com/complete/search?client=firefox&hl=tr&gl=tr&q=' + urllib.parse.quote(k)
    try: o = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=15).read().decode('utf-8', 'replace'))[1]
    except Exception as e: o = [f'hata: {e}']
    print(f'{k} → ' + (' · '.join(o) if o else '(öneri yok: az aranıyor olabilir)'))

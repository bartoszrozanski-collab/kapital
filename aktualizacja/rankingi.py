#!/usr/bin/env python3
"""Tworzy podstrony z rankingami (lokaty, kredyty gotówkowe, hipoteki), sitemap.xml i robots.txt
na podstawie danych ofert zapisanych w index.html.

Użycie:  python3 aktualizacja/rankingi.py index.html
Adres strony: z pliku CNAME (własna domena w GitHub Pages), zmiennej SITE_URL albo domyślnie adres GitHub Pages.
Strony powstają obok index.html: najlepsze-lokaty/, kredyty-gotowkowe/, kredyty-hipoteczne/.
Wszystkie liczby pochodzą z danych ofert; nic nie jest dopisywane z pamięci.
"""
import datetime, html, json, math, os, re, sys, zoneinfo

MARK = '<script id="dane-ofert" type="application/json">'
SITE = (os.environ.get('SITE_URL') or 'https://bartoszrozanski-collab.github.io/kapital/').rstrip('/') + '/'
MIES = ['styczeń', 'luty', 'marzec', 'kwiecień', 'maj', 'czerwiec', 'lipiec', 'sierpień', 'wrzesień',
        'październik', 'listopad', 'grudzień']
MIES_W = ['styczniu', 'lutym', 'marcu', 'kwietniu', 'maju', 'czerwcu', 'lipcu', 'sierpniu', 'wrześniu',
          'październiku', 'listopadzie', 'grudniu']
KWOTA_LOK = 10000
DZIS = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Warsaw')).date().isoformat()
e = lambda s: html.escape(str(s if s is not None else ''), quote=True)


# ---------- liczby po polsku ----------
def r2(x):
    return math.floor(x * 100 + 0.5 + 1e-9) / 100


def pct(v):
    return f'{v:.2f}'.replace('.', ',') + '%'


def zl(v, grosze=False):
    if v is None:
        return '—'
    s = f'{v:,.2f}' if grosze else f'{round(v):,}'
    return s.replace(',', ' ').replace('.', ',') + ' zł'


def okres(m):
    if not m:
        return ''
    m = round(m)
    if m % 12 == 0 and m >= 12:
        l = m // 12
        return f'{l} {"rok" if l == 1 else "lata" if 2 <= l % 10 <= 4 and not 12 <= l % 100 <= 14 else "lat"}'
    return f'{m} mies.'


def data_pl(iso):
    try:
        return datetime.date.fromisoformat(iso).strftime('%d.%m.%Y')
    except (TypeError, ValueError):
        return ''


# ---------- obliczenia (te same zasady co w kalkulatorze na stronie) ----------
def cap_from(txt):
    t = (txt or '').lower()
    return 12 if 'mies' in t else 4 if 'kwart' in t else 1 if 'rocz' in t else 0


def zysk_lokaty(o, K=KWOTA_LOK):
    if o.get('proc') is None or not o.get('okres_mies'):
        return None
    if o.get('min') and K < o['min']:
        return None
    kk = min(K, o['max']) if o.get('max') else K
    r, mies, m = o['proc'] / 100, max(1, round(o['okres_mies'])), cap_from(o.get('kapitalizacja'))
    belka = 0.25 if re.search('austriack', o.get('warunki') or '', re.I) else 0.19
    saldo = kk

    def wyplata(ods):
        nonlocal saldo
        ods = r2(ods); saldo = r2(saldo + ods - r2(ods * belka))
    if m == 0:
        wyplata(kk * r * mies / 12)
    else:
        step = 12 / m; full = math.floor(mies / step)
        for _ in range(full):
            wyplata(saldo * r / m)
        rest = mies - full * step
        if rest > 0:
            wyplata(saldo * r * rest / 12)
    return r2(saldo - kk)


def zysk_konta(o, K=KWOTA_LOK):
    """Zysk na rękę przez 12 mies. (jak na stronie): stawka promocyjna do limitu i przez okres promocji, potem standardowa."""
    if o.get('proc') is None or (o.get('min') and K < o['min']):
        return None
    lim = min(K, o['max']) if o.get('max') else K
    p = min(12, round(o['okres_promocji_mies'])) if o.get('okres_promocji_mies') else 12
    po = o.get('proc_po') or 0
    b = 0.25 if re.search('austriack', o.get('warunki') or '', re.I) else 0.19
    s1, s2 = lim, K - lim
    for m in range(1, 13):
        o1 = r2(s1 * (o['proc'] if m <= p else po) / 1200); o2 = r2(s2 * po / 1200)
        s1 = r2(s1 + o1 - r2(o1 * b)); s2 = r2(s2 + o2 - r2(o2 * b))
    return r2(s1 + s2 - K)


def zysk_obligacji(o, K=KWOTA_LOK):
    """Zysk na rękę w pierwszym roku albo do wykupu, gdy obligacja jest krótsza (obligacja kosztuje 100 zł)."""
    if o.get('proc') is None or not o.get('okres_mies'):
        return None
    k = K // 100 * 100
    ods = r2(k * o['proc'] / 100 * min(12, o['okres_mies']) / 12)
    return r2(ods - r2(ods * 0.19))


def rata(o):
    if None in (o.get('kwota'), o.get('okres_mies'), o.get('proc')):
        return None
    K = o['kwota'] * (1 + (o.get('prowizja') or 0) / 100); i = o['proc'] / 1200; n = o['okres_mies']
    return r2(K / n if i == 0 else K * i / (1 - (1 + i) ** -n))


# ---------- wygląd ----------
ZNAK = ('<svg class="kmark" viewBox="0 0 100 100" aria-hidden="true"><g transform="translate(-2 0)">'
        '<rect x="20" y="12" width="14" height="76" rx="2" fill="currentColor"/>'
        '<path d="M37 39 V30 H46 V21 H55 V12 H84 L37 59 Z" fill="var(--mint)"/>'
        '<path d="M37 59 L46 50 L84 88 H55 V79 H46 V70 H37 Z" fill="var(--gold)"/></g></svg>')

CSS = """
:root{--bg:#eef2f8;--surface:#fff;--fg:#0f1b3d;--muted:#4a5675;--line:#d9e0ec;--accent:#12235a;--soft:#e3e9f5;
--hero:#12235a;--mint:#3ee0b0;--gold:#f2b705;--good:#0f9d6b;--warn:#b45309;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0b1226;--surface:#131d3a;--fg:#e7ecf7;--muted:#9aa6c4;
--line:#26335a;--accent:#8fb4ff;--soft:#1c2b55;--hero:#0a1430;--good:#3ee0b0;--warn:#f5a524;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#0b1226;--surface:#131d3a;--fg:#e7ecf7;--muted:#9aa6c4;--line:#26335a;--accent:#8fb4ff;
--soft:#1c2b55;--hero:#0a1430;--good:#3ee0b0;--warn:#f5a524;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 Manrope,system-ui,sans-serif}
a{color:var(--accent)}
.top{background:var(--hero);color:#fff}
.top .in{max-width:980px;margin:0 auto;padding:14px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:10px 22px}
.wm{color:#fff;text-decoration:none;font-size:26px;line-height:1;white-space:nowrap;display:inline-flex;align-items:center}
.kmark{width:1.46em;height:1.46em;margin-right:.18em;overflow:visible}
.wm b{font-family:Unbounded,Manrope,sans-serif;font-weight:700;text-transform:uppercase;font-size:.76em;letter-spacing:.02em}
.top nav{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:15px}
@media (max-width:700px){.top nav{flex-wrap:nowrap;overflow-x:auto;white-space:nowrap;width:100%;scrollbar-width:none;padding-bottom:2px}.top nav::-webkit-scrollbar{display:none}}
.top nav a{color:#c7d0ea;text-decoration:none}.top nav a:hover,.top nav a[aria-current]{color:#fff;text-decoration:underline}
main{max-width:980px;margin:0 auto;padding:22px 16px 48px}
.crumb{font-size:14px;color:var(--muted)}.crumb a{color:var(--muted)}
h1{font-size:clamp(26px,4.5vw,38px);line-height:1.15;margin:8px 0 10px}
h2{font-size:22px;margin:34px 0 12px}
.lead{font-size:17px;color:var(--muted);max-width:70ch;margin:0 0 6px}
.stamp{display:inline-block;background:var(--soft);border-radius:999px;padding:4px 12px;font-size:14px;margin:8px 0 4px}
.box{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:16px 0}
.top3{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0}
.top3 .box{margin:0}
ol.list{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;display:grid;
grid-template-columns:auto 1fr auto;gap:4px 14px;align-items:start}
.nr{font:700 15px "JetBrains Mono",monospace;color:var(--muted);padding-top:3px}
.bank{font-weight:800}.name{color:var(--muted);font-size:15px}
.big{font:700 24px "JetBrains Mono",monospace;color:var(--good);text-align:right;white-space:nowrap}
.big small{display:block;font:600 12px Manrope,sans-serif;color:var(--muted)}
.meta{grid-column:2/4;font-size:14px;color:var(--muted);display:flex;flex-wrap:wrap;column-gap:6px}
.meta span+span:before{content:"· ";margin-right:0}
.cond{grid-column:2/4;font-size:14px;margin:2px 0 0}
.warn{color:var(--warn)}
.links{grid-column:2/4;display:flex;flex-wrap:wrap;gap:6px 16px;font-size:14px;margin-top:4px}
.links .zglos{opacity:.7;font-size:13px}
.bank a.banklink{color:inherit;text-decoration:none}.bank a.banklink:hover{text-decoration:underline}
@media (max-width:560px){.card{grid-template-columns:auto 1fr}.big{grid-column:2;text-align:left}
.meta,.cond,.links{grid-column:1/3}}
details{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:8px 0}
summary{font-weight:700;cursor:pointer}
.note{font-size:14px;color:var(--muted)}
footer{border-top:1px solid var(--line);margin-top:40px;padding-top:22px;font-size:14px;color:var(--muted)}
.fcols{display:grid;grid-template-columns:minmax(0,1.4fr) repeat(3,minmax(0,1fr));gap:20px;margin-bottom:16px}
.fcols b{display:block;color:var(--fg);margin-bottom:6px}
.fcols nav{display:flex;flex-direction:column;gap:5px}
.fcols a{color:var(--muted);text-decoration:none}.fcols a:hover{color:var(--accent);text-decoration:underline}
.fbrand b{font-family:Unbounded,Manrope,sans-serif;text-transform:uppercase;letter-spacing:.02em;font-size:14px}
.fnote{font-size:13px;margin:0}
@media (max-width:760px){.fcols{grid-template-columns:1fr 1fr}.fbrand{grid-column:1/-1}}
.prose{max-width:72ch}.prose p,.prose li{margin:0 0 10px}.prose h2{scroll-margin-top:16px}
.cta{display:inline-block;background:var(--hero);color:#fff;text-decoration:none;font-weight:700;border-radius:10px;padding:10px 16px;margin-top:8px}
"""

STRONY = [('najlepsze-lokaty', 'Lokaty'), ('najlepsze-konta-oszczednosciowe', 'Konta oszczędnościowe'), ('obligacje-skarbowe', 'Obligacje skarbowe'),
          ('kredyty-gotowkowe', 'Kredyty gotówkowe'), ('kredyty-hipoteczne', 'Kredyty hipoteczne'), ('kredyty-konsolidacyjne', 'Kredyty konsolidacyjne')]
NAZWY_RANK = {'najlepsze-lokaty': 'Najlepsze lokaty', 'najlepsze-konta-oszczednosciowe': 'Konta oszczędnościowe',
              'obligacje-skarbowe': 'Obligacje skarbowe', 'kredyty-gotowkowe': 'Kredyty gotówkowe',
              'kredyty-hipoteczne': 'Kredyty hipoteczne', 'kredyty-konsolidacyjne': 'Kredyty konsolidacyjne'}
REPO = 'https://github.com/bartoszrozanski-collab/kapital'


ROOT = ''
WSPARCIE = {}  # linki do buycoffee.to i Patronite (wsparcie.txt); puste = brak przycisków
SUP_CSS = ('.fsup{border:1px solid var(--line);border-radius:12px;padding:14px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px}'
           '.fsup p{margin:0;flex:1 1 320px;font-size:13.5px}.fsup .sb{display:flex;flex-wrap:wrap;gap:8px}'
           '.supbtn{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:8px 16px;font-weight:700;font-size:14px;text-decoration:none;'
           'border:1px solid var(--line);color:inherit;background:transparent}.supbtn.kawa{background:#ffdd00;border-color:#ffdd00;color:#1b1b1b}')
CSS += SUP_CSS


def wsparcie_html():
    """Przyciski „Postaw kawę” i „Zostań patronem” (zwykłe linki, bez skryptów i obrazków z zewnątrz)."""
    b = []
    if WSPARCIE.get('buycoffee'):
        b.append(f'<a class="supbtn kawa" href="{e(WSPARCIE["buycoffee"])}" target="_blank" rel="noopener">☕ Postaw kawę</a>')
    if WSPARCIE.get('patronite'):
        b.append(f'<a class="supbtn" href="{e(WSPARCIE["patronite"])}" target="_blank" rel="noopener">Zostań patronem</a>')
    if not b:
        return ''
    return ('<div class="fsup"><p><b>Wspieraj niezależność.</b> kapitał nie ma reklam, prowizji od banków ani płatnych miejsc w rankingach. '
            f'Utrzymuje się z dobrowolnych wpłat czytelników.</p><div class="sb">{"".join(b)}</div></div>')


def wsparcie_w_index(h):
    """Wstawia (albo chowa) przyciski wsparcia w stopce index.html, zależnie od wsparcie.txt."""
    return re.sub(r'<!--wsparcie-->.*?<!--/wsparcie-->', lambda m: '<!--wsparcie-->' + wsparcie_html() + '<!--/wsparcie-->', h, count=1, flags=re.S)


def stopka(b, brak=''):
    """Wspólna stopka; b to prefiks ścieżek do katalogu głównego strony (np. '../')."""
    rank = ''.join(f'<a href="{b}{s}/">{e(NAZWY_RANK[s])}</a>' for s, _ in STRONY)
    return f"""<footer>
<div class="fcols">
<div class="fbrand"><b>kapitał</b><p class="fnote">Niezależne porównanie lokat, kont, obligacji i kredytów. Bez prowizji od banków: stawki prosto z ich stron, sprawdzane co tydzień.</p></div>
<nav aria-label="Kalkulatory"><b>Kalkulatory</b><a href="{b}#oferty">Lokata, konto czy obligacje?</a><a href="{b}#lokata">Lokata</a><a href="{b}#nadplata-czy-lokata">Nadpłacić czy oszczędzać?</a><a href="{b}#kredyt">Rata, koszt i RRSO</a><a href="{b}test-zdolnosci-kredytowej/">Test zdolności kredytowej</a></nav>
<nav aria-label="Rankingi"><b>Rankingi miesiąca</b>{rank}<a href="{b}zmiany-w-ofertach/">Zmiany w tym tygodniu</a><a href="{b}banki/">Oferty według banków</a></nav>
<nav aria-label="Informacje"><b>Informacje</b><a href="{b}poradniki/">Poradniki</a><a href="{b}o-serwisie/">O serwisie i metodologia</a><a href="{b}widget-na-strone/">Widget na Twoją stronę</a><a href="{b}nota-prawna/">Nota prawna</a><a href="{b}regulamin/">Regulamin</a><a href="{b}polityka-prywatnosci/">Polityka prywatności i cookies</a><a href="{b}licencje/">Licencje</a></nav>
</div>
{wsparcie_html()}
<p class="fnote">Dane pochodzą z oficjalnych stron banków i są sprawdzane automatycznie co tydzień. Rankingi i wyliczenia nie są poradą ani rekomendacją:
przed decyzją sprawdź aktualne warunki na stronie banku. Kolejność zależy wyłącznie od liczb, nikt za nią nie płaci.{brak} © {datetime.date.today().year} kapitał. Wszelkie prawa zastrzeżone.</p>
</footer>"""


def naglowek(b, slug=''):
    cur = ' aria-current="page"'
    return (f'<header class="top"><div class="in">\n<a class="wm" href="{b}" aria-label="kapitał – strona główna">{ZNAK}<b>kapitał</b></a>\n'
            f'<nav aria-label="Menu"><a href="{b}">Kalkulatory</a><a href="{b}#oferty">Oferty banków</a>'
            f'<a href="{b}rankingi/"{cur if slug == "rankingi" or slug in NAZWY_RANK else ""}>Rankingi</a>'
            f'<a href="{b}test-zdolnosci-kredytowej/"{cur if slug == "test-zdolnosci-kredytowej" else ""}>Test zdolności</a>'
            f'<a href="{b}poradniki/"{cur if slug == "poradniki" else ""}>Poradniki</a>'
            f'<a href="{b}o-serwisie/"{cur if slug == "o-serwisie" else ""}>O serwisie</a></nav>\n</div></header>')


STAT_URL = ''  # licznik GoatCounter (statystyki.txt); pusty = brak statystyk


def statystyki_html():
    """Licznik odwiedzin bez cookies i bez zewnętrznego skryptu: jedno zapytanie-obrazek do GoatCounter.
    Pomija podgląd lokalny i strony osadzone w ramce (widget)."""
    if not STAT_URL:
        return ''
    return ("<script>(function(){try{if(location.protocol!=='https:'||window.top!==window.self)return;"
            "var q='p='+encodeURIComponent(location.pathname)+'&t='+encodeURIComponent(document.title)"
            "+'&r='+encodeURIComponent(document.referrer)+'&s='+screen.width+','+screen.height+','+(window.devicePixelRatio||1)"
            "+'&b='+(navigator.webdriver?150:0)+'&rnd='+Math.random().toString(36).slice(2);"
            f"new Image().src='{STAT_URL}?'+q}}catch(e){{}}}})()</script>")


def statystyki_w_index(h):
    return re.sub(r'<!--statystyki-->.*?<!--/statystyki-->', lambda m: '<!--statystyki-->' + statystyki_html() + '<!--/statystyki-->', h, count=1, flags=re.S)


def glowa(title, desc, url, b, typ='article', extra='', obraz=''):
    if len(desc) > 160:  # wyszukiwarki i tak ucinają dłuższe opisy
        desc = desc[:157].rsplit(' ', 1)[0].rstrip(',;:–-') + '…'
    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{f'<link rel="canonical" href="{e(url)}">' if url else '<meta name="robots" content="noindex">'}
<meta property="og:type" content="{typ}">
<meta property="og:locale" content="pl_PL">
<meta property="og:site_name" content="kapitał">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
{f'<meta property="og:url" content="{e(url)}">' if url else ''}
<meta property="og:image" content="{e(obraz or SITE + "logo/kapital-udostepnianie-1200x630.png")}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#12235a">
<link rel="icon" href="{b}logo/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{b}logo/kapital-ikona-180px.png">
<link rel="preload" href="{b}fonts/Manrope-latin-3.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{b}fonts/fonts.css">
<script>try{{var t=localStorage.getItem('kapital-motyw');if(t==='light'||t==='dark')document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}</script>
<style>{CSS}</style>
{extra}{statystyki_html()}</head>"""


ALERT_URL = ''  # link do formularza zapisu na alerty (alerty.txt); pusty = brak przycisku
ALERT_SLUGI = {'najlepsze-lokaty', 'najlepsze-konta-oszczednosciowe', 'obligacje-skarbowe'}


def alert_box():
    if not ALERT_URL:
        return ''
    return (f'<p class="box alertbox">🔔 <b>Alert o stawkach</b>: dostaniesz e-mail, gdy pojawi się lokata albo konto powyżej Twojego progu '
            f'lub zmieni się oprocentowanie obligacji. Za darmo, wypisanie jednym kliknięciem. '
            f'<a href="{e(ALERT_URL)}" rel="noopener">Zapisz się na alerty</a></p>')


def szablon(slug, title, desc, h1, lead, stan, tresc, faq, d):
    url = SITE + slug + '/'
    ld = [{'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Kapitał', 'item': SITE},
        {'@type': 'ListItem', 'position': 2, 'name': h1, 'item': url}]}]
    try:
        iso = datetime.datetime.strptime(stan, '%d.%m.%Y').date().isoformat()
        ld.append({'@context': 'https://schema.org', '@type': 'WebPage', 'name': h1, 'url': url, 'inLanguage': 'pl', 'dateModified': iso,
                   'isPartOf': {'@type': 'WebSite', 'name': 'kapitał', 'url': SITE}})
    except (ValueError, TypeError):
        pass
    if faq:
        ld.append({'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': re.sub('<[^>]+>', '', a)}}
            for q, a in faq]})
    faq_html = ''.join(f'<details><summary>{e(q)}</summary><p>{a}</p></details>' for q, a in faq)
    brak = ', '.join(b['bank'] for b in d.get('brak_danych') or [])
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    return f"""{glowa(title, desc, url, '../', extra=ldj)}
<body>
{naglowek('../', slug)}
<main>
<div class="crumb"><a href="../">Kapitał</a> › {e(h1)}</div>
<h1>{e(h1)}</h1>
<p class="lead">{lead}</p>
<span class="stamp">Dane ze stron banków z dnia {e(stan)} · ranking odświeżany co tydzień</span>
{alert_box() if slug in ALERT_SLUGI else ''}
{tresc}
{'<h2>Najczęstsze pytania</h2>' + faq_html if faq else ''}
<p><a class="cta" href="../#oferty">Porównaj wszystkie oferty i przelicz w kalkulatorze</a></p>
{stopka('../', (' Bez danych: ' + e(brak) + '.') if brak else '')}
</main>
</body>
</html>
"""


def karta_lokaty(i, o):
    z = zysk_lokaty(o)
    meta = [f'<span>{okres(o.get("okres_mies"))}</span>' if o.get('okres_mies') else '',
            f'<span>zysk na rękę z {zl(KWOTA_LOK)}: <b>{zl(z, True)}</b></span>' if z is not None else
            (f'<span>minimalna kwota {zl(o["min"])}</span>' if o.get('min') else ''),
            f'<span>kwota do {zl(o["max"])}</span>' if o.get('max') else '',
            f'<span>promocja do {data_pl(o["koniec"])}</span>' if o.get('koniec') else '']
    return karta(i, o, pct(o['proc']), 'oprocentowanie', meta, '../#lokata')


def karta_konta(i, o):
    z = zysk_konta(o)
    meta = [f'<span>{"limit " + zl(o["max"]) if o.get("max") else "bez limitu kwoty"}</span>',
            f'<span>promocja przez {okres(o["okres_promocji_mies"])}</span>' if o.get('okres_promocji_mies') else '',
            f'<span>potem lub ponad limit {pct(o["proc_po"])}</span>' if o.get('proc_po') is not None else '',
            f'<span>zysk przez 12 mies. z {zl(KWOTA_LOK)}: <b>{zl(z, True)}</b></span>' if z is not None else '',
            f'<span>promocja do {data_pl(o["koniec"])}</span>' if o.get('koniec') else '']
    return karta(i, o, pct(o['proc']), 'oprocentowanie', meta, '../#oferty')


def karta_obligacji(i, o):
    z = zysk_obligacji(o)
    meta = [f'<span>{okres(o.get("okres_mies"))} do wykupu</span>' if o.get('okres_mies') else '',
            f'<span>dalej: {e(o["oprocentowanie_dalej"])}</span>' if o.get('oprocentowanie_dalej') else '',
            f'<span>odsetki {e(o["odsetki"])}</span>' if o.get('odsetki') else '',
            f'<span>wcześniejszy wykup {str(o["oplata"]).replace(".", ",")} zł za szt.</span>' if o.get('oplata') is not None else '',
            f'<span>zysk w 1. roku z {zl(KWOTA_LOK)}: <b>{zl(z, True)}</b></span>' if z is not None else '']
    return karta(i, o, pct(o['proc']), 'w 1. okresie', meta, '../#oferty', 'Strona emitenta')


def karta_kredytu(i, o, hip=False):
    rt = rata(o)
    meta = [f'<span>oprocentowanie {pct(o["proc"])}</span>' if o.get('proc') is not None else '',
            f'<span>prowizja {pct(o["prowizja"])}</span>' if o.get('prowizja') is not None else '',
            f'<span>marża {pct(o["marza"])}</span>' if hip and o.get('marza') is not None else '',
            f'<span>przykład: {zl(o["kwota"])} na {okres(o.get("okres_mies"))}</span>' if o.get('kwota') else '',
            f'<span>rata ok. {zl(rt, True)}</span>' if rt and not hip else '',
            f'<span>do zapłaty {zl(o["do_zaplaty"], True)}</span>' if o.get('do_zaplaty') else '',
            f'<span>promocja do {data_pl(o["koniec"])}</span>' if o.get('koniec') else '']
    if hip and o.get('rodzaj'):
        meta.insert(0, f'<span>{e(o["rodzaj"][:90])}</span>')
    return karta(i, o, pct(o['rrso']), 'RRSO', meta, '../#kredyt')


KONTAKT = ''  # e-mail operatora (dane-operatora.txt) do linku „Zgłoś błąd”; pusty = brak linku


def zglos_link(o, kind=''):
    """mailto z wypełnionym tematem i treścią: bank, oferta, źródło i data danych."""
    if not KONTAKT:
        return ''
    from urllib.parse import quote
    temat = f'Błąd w ofercie: {o.get("bank", "")} – {o.get("nazwa") or ""}'[:150]
    tresc = (f'Bank: {o.get("bank", "")}\nOferta: {o.get("nazwa") or ""}\n' + (f'Rodzaj: {kind}\n' if kind else '')
             + f'Źródło: {o.get("url") or ""}\nDane z dnia: {o.get("pobrano") or ""}\n\nCo się nie zgadza (np. inne oprocentowanie na stronie banku):\n')
    return f'<a class="zglos" href="mailto:{e(KONTAKT)}?subject={e(quote(temat))}&amp;body={e(quote(tresc))}" rel="nofollow">Zgłoś błąd</a>'


def ld_org():
    """Dane strukturalne serwisu (WebSite + Organization) dla strony głównej."""
    org = {'@type': 'Organization', '@id': SITE + '#org', 'name': 'kapitał', 'url': SITE, 'logo': SITE + 'logo/kapital-ikona-180px.png'}
    if KONTAKT:
        org['email'] = KONTAKT
    ld = {'@context': 'https://schema.org', '@graph': [org, {'@type': 'WebSite', '@id': SITE + '#www', 'name': 'kapitał', 'url': SITE,
          'inLanguage': 'pl', 'publisher': {'@id': SITE + '#org'}}]}
    return '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>'


def kontakt_w_index(h):
    h = re.sub(r'<!--ld-org-->.*?<!--/ld-org-->', lambda m: '<!--ld-org-->' + ld_org() + '<!--/ld-org-->', h, count=1, flags=re.S)
    return re.sub(r'(<meta name="kapital-kontakt" content=")[^"]*(")', lambda m: m.group(1) + e(KONTAKT) + m.group(2), h, count=1)


BANKI_STRONY = set()  # banki z własną stroną /banki/<bank>/ (ustawiane w main)


def bank_link(bank):
    if bank not in BANKI_STRONY:
        return e(bank)
    import banki
    return f'<a class="banklink" href="../banki/{banki.slug(bank)}/">{e(bank)}</a>'


def karta(i, o, wartosc, podpis, meta, kalk, zrodlo='Strona banku'):
    war = (o.get('warunki') or '').strip()
    if len(war) > 260:
        war = war[:257].rsplit(' ', 1)[0] + '…'
    ostr = f'<p class="cond warn">{e(o["ostrzezenie"])}</p>' if o.get('ostrzezenie') else ''
    zr = f'<a href="{e(o["url"])}" rel="nofollow noopener" target="_blank">{zrodlo} ↗</a>' if o.get('url') else ''
    return f"""<li class="card"><span class="nr">{i}.</span>
<div><div class="bank">{bank_link(o['bank'])}</div><div class="name">{e(o.get('nazwa'))}</div></div>
<div class="big">{wartosc}<small>{podpis}</small></div>
<div class="meta">{''.join(m for m in meta if m)}</div>
{f'<p class="cond">Warunki: {e(war)}</p>' if war else ''}{ostr}
<div class="links">{zr}<a href="{kalk}">Przelicz w kalkulatorze</a>{zglos_link(o)}</div></li>"""


def lista(oferty, f):
    return '<ol class="list">' + ''.join(f(i, o) for i, o in enumerate(oferty, 1)) + '</ol>'


def strona_o_serwisie(d, stan, operator=''):
    banki = sorted({o['bank'] for k in ('lokaty', 'konta', 'hipoteczne', 'gotowkowe', 'konsolidacyjne') for o in d['oferty'].get(k, [])}, key=str.lower)
    brak = d.get('brak_danych') or []
    url = SITE + 'o-serwisie/'
    title = 'O serwisie i metodologia | kapitał'
    desc = ('Skąd pochodzą dane o lokatach i kredytach w serwisie kapitał, jak je sprawdzamy, jak liczymy ratę, RRSO i zysk z lokaty '
            'oraz jak dbamy o prywatność.')
    brak_html = ('<p>Nie porównujemy:</p><ul>' + ''.join(f'<li><b>{e(b["bank"])}</b>: {e(b.get("powod") or "")}.</li>' for b in brak)
                 + '</ul><p>Zabezpieczeń stron przed automatami nie obchodzimy.</p>') if brak else ''
    tresc = f"""<div class="prose">
<p class="lead">kapitał to niezależna porównywarka dla oszczędzających i kredytobiorców: lokaty, konta oszczędnościowe, obligacje skarbowe i kredyty w jednym miejscu, policzone w złotówkach na rękę. Bez rejestracji, bez reklam i bez śledzenia.</p>
<h2 id="dlaczego">Dlaczego kapitał</h2>
<ul>
<li><b>Nikt nie płaci za miejsce w rankingu.</b> Nie bierzemy prowizji od banków za klientów ani za wyróżnienie oferty. Kolejność wynika wyłącznie z liczb.</li>
<li><b>Każdą liczbę da się sprawdzić.</b> Stawki pobieramy tylko z oficjalnych stron banków i Ministerstwa Finansów. Liczba trafia do serwisu, tylko jeśli dosłownie występuje na stronie źródłowej, a przy każdej ofercie jest link do źródła.</li>
<li><b>Lokata, konto czy obligacje, dla Twojej kwoty.</b> Porównujemy różne sposoby oszczędzania obok siebie, po podatku i z uwzględnieniem limitów, okresów promocji i opłat za wcześniejszy wykup.</li>
<li><b>Prywatność.</b> Bez plików cookie, analityki i reklam. Obliczenia wykonuje Twoja przeglądarka.</li>
</ul>
<h2 id="dane">Skąd pochodzą dane</h2>
<p>Oferty pobieramy wyłącznie z oficjalnych stron banków (obecnie {len(banki)}: {e(", ".join(banki))}). Dane o obligacjach skarbowych pochodzą z oficjalnego serwisu Ministerstwa Finansów (obligacjeskarbowe.pl). Nie korzystamy z porównywarek ani pośredników.</p>
<p>Raz w tygodniu automat odwiedza strony z ofertami, a model językowy odczytuje z nich oprocentowanie, RRSO, prowizję, okres i warunki.
Każda odczytana liczba jest następnie sprawdzana: musi dosłownie występować w treści strony banku. Jeśli jej tam nie ma, oferta nie trafia do serwisu.
Jeśli strona banku chwilowo nie działa, zostawiamy poprzednie dane i oznaczamy ich datę.</p>
{brak_html}
<p>Ostatnia aktualizacja: <b>{e(stan)}</b>. Mimo kontroli mogą zdarzyć się błędy, dlatego przy każdej ofercie jest link do strony banku.</p>
<h2 id="metodologia">Jak liczymy</h2>
<ul>
<li><b>Rata kredytu</b>: wzór na raty równe (annuitetowe) albo malejące, odsetki naliczane co miesiąc od pozostałego długu, kwoty zaokrąglane do grosza jak w banku.</li>
<li><b>RRSO</b>: stopa, przy której wartość bieżąca wszystkich rat i opłat równa się wypłaconej kwocie, tak jak wymaga ustawa o kredycie konsumenckim.</li>
<li><b>Zysk z lokaty</b>: odsetki z uwzględnieniem kapitalizacji podanej przez bank, pomniejszone o podatek Belki 19% (25% przy lokatach, dla których bank podaje podatek austriacki).</li>
<li><b>Rankingi</b>: lokaty według oprocentowania, kredyty według RRSO. Kolejność zależy wyłącznie od liczb, nikt za nią nie płaci.
Zakończone promocje pomijamy.</li>
</ul>
<h2 id="prywatnosc">Prywatność</h2>
<p>Nie używamy plików cookie, narzędzi analitycznych ani reklam. Wszystkie obliczenia wykonuje Twoja przeglądarka, a wpisane kwoty nigdzie nie są wysyłane.
Szczegóły i Twoje prawa (RODO) opisuje <a href="../polityka-prywatnosci/">polityka prywatności i cookies</a>.</p>
<h2 id="zastrzezenia">Zastrzeżenia</h2>
<p>Wyliczenia mają charakter poglądowy. Serwis nie jest doradcą finansowym ani pośrednikiem kredytowym i nie przedstawia ofert w rozumieniu prawa.
Ostateczne warunki zależą od banku i Twojej sytuacji: przed podpisaniem umowy sprawdź je u źródła. Więcej w <a href="../nota-prawna/">nocie prawnej</a>
i <a href="../regulamin/">regulaminie</a>.</p>
{('<h2 id="wsparcie">Wesprzyj kapitał</h2><p>Serwis nie zarabia na bankach: nie ma reklam, linków partnerskich ani płatnych miejsc w rankingach, '
  'dzięki czemu kolejność ofert zależy tylko od liczb. Koszty utrzymania (domena, automatyczne pobieranie danych) pokrywają dobrowolne wpłaty czytelników. '
  'Wpłata nie daje wpływu na treść ani rankingi.</p>' + wsparcie_html()) if wsparcie_html() else ''}
<h2 id="kontakt">Kontakt i błędy w danych</h2>
<p>Operator serwisu: {operator}.</p>
<p>Jeśli zauważysz nieaktualną albo błędną ofertę, napisz do nas albo zgłoś ją w <a href="{REPO}/issues" rel="noopener">zgłoszeniach projektu na GitHubie</a>.
Kod i treści są chronione prawem autorskim, szczegóły na stronie <a href="../licencje/">Licencje</a>.</p>
<p><a class="cta" href="../">Przejdź do kalkulatorów</a></p>
</div>"""
    ld = {'@context': 'https://schema.org', '@type': 'AboutPage', 'name': 'O serwisie kapitał', 'url': url, 'inLanguage': 'pl'}
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    return f"""{glowa(title, desc, url, '../', 'website', ldj)}
<body>
{naglowek('../', 'o-serwisie')}
<main>
<div class="crumb"><a href="../">Kapitał</a> › O serwisie</div>
<h1>O serwisie i metodologia</h1>
{tresc}
{stopka('../')}
</main>
</body>
</html>
"""


def strona_rankingow(d, stan, mies, sa):
    of = d['oferty']
    akt = lambda o: not (o.get('koniec') and o['koniec'] < DZIS)
    def najl(kind, pole, maks):
        L = [o for o in of.get(kind, []) if akt(o) and o.get(pole) is not None and not re.search('fundusz', o.get('nazwa') or '', re.I)]
        return (max if maks else min)(L, key=lambda o: o[pole]) if L else None
    opis = {'najlepsze-lokaty': ('lokaty', 'proc', True), 'najlepsze-konta-oszczednosciowe': ('konta', 'proc', True),
            'obligacje-skarbowe': ('obligacje', 'proc', True), 'kredyty-gotowkowe': ('gotowkowe', 'rrso', False),
            'kredyty-hipoteczne': ('hipoteczne', 'rrso', False), 'kredyty-konsolidacyjne': ('konsolidacyjne', 'rrso', False)}
    li = []
    for s, _ in STRONY:
        if not sa.get(s):
            continue
        k, pole, maks = opis[s]
        o = najl(k, pole, maks)
        top = (f'{"najwyżej" if maks else "najniższe RRSO"} {pct(o[pole])}: {e(o["bank"])}' if o else 'dane po najbliższej aktualizacji')
        li.append(f'<li><a href="../{s}/"><small>{"Oszczędzanie" if maks else "Kredyty"}</small><b>{e(NAZWY_RANK[s])}</b><span>{top}</span></a></li>')
    url = SITE + 'rankingi/'
    css = '<style>.artlist{list-style:none;padding:0;margin:16px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}' \
          '.artlist a{display:block;height:100%;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;text-decoration:none;color:var(--fg)}' \
          '.artlist a:hover{border-color:var(--accent)}.artlist small{display:block;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.08em;font-weight:700}' \
          '.artlist b{display:block;margin:4px 0;font-size:18px}.artlist span{color:var(--muted);font-size:14px}</style>\n'
    return f"""{glowa(f'Rankingi lokat, kont, obligacji i kredytów – {mies} | kapitał',
        f'Rankingi miesiąca ({mies}): najlepsze lokaty, konta oszczędnościowe i obligacje skarbowe oraz najtańsze kredyty gotówkowe, hipoteczne i konsolidacyjne.',
        url, '../', 'website', css)}
<body>
{naglowek('../', 'rankingi')}
<main>
<div class="crumb"><a href="../">Kapitał</a> › Rankingi</div>
<h1>Rankingi miesiąca – {e(mies)}</h1>
<p class="lead">Zestawienia ofert z oficjalnych stron banków i Ministerstwa Finansów, odświeżane co tydzień. Kolejność zależy wyłącznie od liczb.</p>
<span class="stamp">Dane z dnia {e(stan)}</span>
<ul class="artlist">{''.join(li)}</ul>
<h2>Lokaty na konkretny okres i banki</h2>
<p><a href="../lokata-3-miesieczna/">Lokata 3-miesięczna</a> · <a href="../lokata-6-miesieczna/">Lokata 6-miesięczna</a> · <a href="../lokata-roczna/">Lokata roczna</a> · <a href="../banki/">Oferty według banków</a> · <a href="../zmiany-w-ofertach/">Zmiany w tym tygodniu</a></p>
{stopka('../')}
</main>
</body>
</html>
"""


def strona_404():
    b = SITE  # 404 może się wyświetlić pod dowolnym adresem, więc linki są bezwzględne
    return f"""{glowa('Nie ma takiej strony | kapitał', 'Ta strona nie istnieje.', '', b, 'website')}
<body>
{naglowek(b)}
<main>
<h1>Nie ma takiej strony</h1>
<p class="lead">Adres mógł się zmienić albo zawiera literówkę. Spróbuj jednej z tych stron:</p>
<ul>
<li><a href="{b}">Kalkulatory kredytów i lokat</a></li>
<li><a href="{b}#oferty">Oferty banków</a></li>
{''.join(f'<li><a href="{b}{s}/">{e(NAZWY_RANK[s])}</a></li>' for s, _ in STRONY)}
</ul>
{stopka(b)}
</main>
</body>
</html>
"""


def alert_w_index(h):
    """Pokazuje (albo chowa) zaproszenie na alerty w widoku ofert, zależnie od alerty.txt."""
    return re.sub(r'<p class="hint alertbox" id="alertbox"[^>]*>.*?</p>',
                  lambda m: (f'<p class="hint alertbox" id="alertbox">🔔 Chcesz wiedzieć, gdy pojawi się lepsza stawka? '
                             f'<a href="{e(ALERT_URL)}" rel="noopener">Zapisz się na darmowy alert e-mail</a></p>') if ALERT_URL
                  else '<p class="hint alertbox" id="alertbox" hidden></p>', h, count=1, flags=re.S)


def adres_w_index(h):
    """Ustawia adres strony (domenę) w meta tagach index.html: canonical, og:url, og:image."""
    h = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + SITE + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + SITE + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:image" content=")[^"]*?(logo/kapital-udostepnianie-1200x630\.png")',
               lambda m: m.group(1) + SITE + m.group(2), h, count=1)
    return h


def main():
    global SITE, ALERT_URL, STAT_URL, KONTAKT
    page = sys.argv[1]
    root = os.path.dirname(os.path.abspath(page))
    import prawne
    ALERT_URL = prawne.wczytaj_alerty(root)['formularz']
    WSPARCIE.clear(); WSPARCIE.update(prawne.wczytaj_wsparcie(root))
    STAT_URL = prawne.wczytaj_statystyki(root)
    km = prawne.wczytaj_operatora(root).get('email', '').strip()
    KONTAKT = km if re.fullmatch(r'[^@\s<>"]+@[^@\s<>"]+\.[a-z]{2,}', km, re.I) else ''
    global ROOT
    ROOT = root
    cname = os.path.join(root, 'CNAME')  # plik tworzony przez GitHub Pages po podpięciu własnej domeny
    if not os.environ.get('SITE_URL') and os.path.exists(cname):
        dom = open(cname, encoding='utf-8').read().strip().split()[0]
        if dom:
            SITE = f'https://{dom}/'
    h = open(page, encoding='utf-8').read()
    a = h.index(MARK) + len(MARK)
    d = json.loads(h[a:h.index('</script>', a)].replace('<\\/', '</'))
    stan = d['stan']
    ds = datetime.datetime.strptime(stan, '%d.%m.%Y').date()
    dzis = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Warsaw')).date().isoformat()
    mies, mies_w = f'{MIES[ds.month - 1]} {ds.year}', f'{MIES_W[ds.month - 1]} {ds.year}'
    akt = lambda o: not (o.get('koniec') and o['koniec'] < dzis)
    of = d['oferty']
    import banki
    banki.R = sys.modules[__name__]
    BANKI_STRONY.clear(); BANKI_STRONY.update(banki._oferty(d, dzis))

    # ---------- lokaty ----------
    lok = [o for o in of['lokaty'] if akt(o) and o.get('proc') is not None and not re.search('fundusz', o.get('nazwa') or '', re.I)]
    lok.sort(key=lambda o: (-o['proc'], bool(o.get('spec')), o['bank']))
    best = lok[0]
    banki_lok = len({o['bank'] for o in lok})
    grupy = [('do 3 miesięcy', 1, 3), ('od 4 do 6 miesięcy', 4, 6), ('od 7 do 12 miesięcy', 7, 12), ('powyżej roku', 13, 999)]
    t = [f'<div class="top3">' + ''.join(
        f'<div class="box"><div class="note">{e(n)}</div>' + (lambda L: f'<div class="bank">{e(L[0]["bank"])}</div>'
        f'<div class="big" style="text-align:left">{pct(L[0]["proc"])}</div><div class="note">{e(L[0].get("nazwa"))}</div>'
        if L else '<div class="note">brak ofert</div>')([o for o in lok if a_ <= (o.get('okres_mies') or 0) <= b_]) + '</div>'
        for n, a_, b_ in grupy) + '</div>']
    t.append('<p class="note">Lokaty na konkretny okres: <a href="../lokata-3-miesieczna/">lokata 3-miesięczna</a> · '
             '<a href="../lokata-6-miesieczna/">lokata 6-miesięczna</a> · <a href="../lokata-roczna/">lokata roczna</a> · '
             '<a href="../banki/">oferty według banków</a></p>')
    t.append(f'<h2>Ranking lokat – {e(mies)} (top 15)</h2>')
    t.append(lista(lok[:15], karta_lokaty))
    for n, a_, b_ in grupy:
        L = [o for o in lok if a_ <= (o.get('okres_mies') or 0) <= b_][:5]
        if L:
            t.append(f'<h2>Najlepsze lokaty {e(n)}</h2>' + lista(L, karta_lokaty))
    bez = [o for o in lok if not o.get('spec')][:5]
    if bez:
        t.append('<h2>Bez specjalnych warunków</h2><p class="note">Lokaty dostępne bez nowych środków, zakładania konta czy innych dodatkowych wymagań banku.</p>'
                 + lista(bez, karta_lokaty))
    t.append(f'<p class="note">Zysk na rękę liczymy dla {zl(KWOTA_LOK)} (albo maksymalnej kwoty lokaty, jeśli jest niższa), po podatku Belki 19% '
             '(25%, gdy bank podaje podatek austriacki), z kapitalizacją podaną przez bank. Zakończone promocje i lokaty z funduszem inwestycyjnym pomijamy.</p>')
    l12 = sorted([o for o in lok if 11 <= (o.get('okres_mies') or 0) <= 13], key=lambda o: -o['proc'])
    faq = [(f'Która lokata ma najwyższe oprocentowanie w {mies_w}?',
            f'Według danych ze stron banków z {stan} najwyżej oprocentowana jest {e(best.get("nazwa"))} w {e(best["bank"])}: '
            f'{pct(best["proc"])} na {okres(best.get("okres_mies"))}.' + (f' Warunki: {e(best.get("warunki"))}' if best.get('spec') else ''))]
    if l12:
        z = zysk_lokaty(l12[0])
        faq.append(('Ile można zarobić na lokacie rocznej?',
                    f'Najlepsza lokata na około rok to {e(l12[0].get("nazwa"))} w {e(l12[0]["bank"])} ({pct(l12[0]["proc"])}).'
                    + (f' Z {zl(KWOTA_LOK)} zostaje po podatku Belki ok. {zl(z, True)} zysku.' if z is not None else '')))
    faq += [('Czy od zysku z lokaty płaci się podatek?',
             'Tak. Bank sam pobiera podatek od zysków kapitałowych (podatek Belki) w wysokości 19% odsetek. '
             'Przy części lokat Raiffeisen Digital Bank (oddziału banku austriackiego) bank podaje podatek austriacki 25%, chyba że złożysz zaświadczenie o rezydencji podatkowej.'),
            ('Skąd pochodzą dane?', f'Z oficjalnych stron {banki_lok} banków. Automat sprawdza je co tydzień; ostatnio {stan}. '
             'Każda liczba musi dosłownie występować na stronie banku, inaczej oferta nie trafia do rankingu.')]
    desc = (f'Najlepsze lokaty – {mies}: ranking {len(lok)} ofert z {banki_lok} banków. Najwyżej {pct(best["proc"])} '
            f'({best["bank"]}). Zysk na rękę po podatku Belki, warunki i daty końca promocji.')
    strony = {'najlepsze-lokaty': szablon('najlepsze-lokaty', f'Najlepsze lokaty – {mies} | ranking | kapitał', desc,
                                          f'Najlepsze lokaty – {mies}',
                                          f'Ranking {len(lok)} aktualnych lokat z {banki_lok} banków, uporządkowany według oprocentowania. '
                                          f'Przy każdej lokacie: zysk na rękę po podatku, warunki i koniec promocji.', stan, '\n'.join(t), faq, d)}

    # ---------- kredyty ----------
    for slug, kind, hip, nazwa, nazwa_d in (('kredyty-gotowkowe', 'gotowkowe', False, 'Najtańsze kredyty gotówkowe', 'kredyt gotówkowy'),
                                           ('kredyty-hipoteczne', 'hipoteczne', True, 'Najtańsze kredyty hipoteczne', 'kredyt hipoteczny'),
                                           ('kredyty-konsolidacyjne', 'konsolidacyjne', False, 'Najtańsze kredyty konsolidacyjne', 'kredyt konsolidacyjny')):
        L = [o for o in of.get(kind, []) if akt(o) and o.get('rrso') is not None]
        L.sort(key=lambda o: (o['rrso'], o['bank']))
        if not L:
            continue
        nb = len({o['bank'] for o in L}); b0 = L[0]
        t = [f'<h2>Ranking według RRSO – {e(mies)}</h2>', lista(L[:20], lambda i, o: karta_kredytu(i, o, hip))]
        t.append('<p class="note">RRSO (rzeczywista roczna stopa oprocentowania) obejmuje odsetki, prowizję, ubezpieczenia i inne opłaty, '
                 'dlatego najlepiej nadaje się do porównań. Banki podają jednak przykłady dla różnych kwot i okresów, więc traktuj ranking orientacyjnie '
                 'i przelicz swój wariant w kalkulatorze.' + (' Przy hipotekach RRSO mocno zależy od ubezpieczeń, wkładu własnego i daty przykładu.' if hip else '') + '</p>')
        faq = [(f'Który {nazwa_d} ma najniższe RRSO w {mies_w}?',
                f'Według danych ze stron banków z {stan} najniższe RRSO ma {e(b0.get("nazwa"))} w {e(b0["bank"])}: {pct(b0["rrso"])}'
                + (f' (przykład: {zl(b0["kwota"])} na {okres(b0.get("okres_mies"))}).' if b0.get('kwota') else '.')),
               ('Co to jest RRSO?', 'Rzeczywista roczna stopa oprocentowania: całkowity koszt kredytu (odsetki, prowizje, ubezpieczenia, opłaty) '
                'wyrażony jako procent w skali roku. Banki muszą ją podawać, więc pozwala porównać oferty lepiej niż samo oprocentowanie.'),
               ('Skąd pochodzą dane?', f'Z oficjalnych stron {nb} banków, z przykładów reprezentatywnych. Automat sprawdza je co tydzień; ostatnio {stan}.')]
        if hip:
            faq.insert(1, ('Stałe czy zmienne oprocentowanie?', 'Stałe chroni ratę przed wzrostem stóp przez kilka lat, zmienne zależy od wskaźnika '
                           f'(np. WIBOR, POLSTR) i stopy referencyjnej NBP, która od {data_pl(d["nbp"]["stopa_ref"]["od_kiedy"])} wynosi '
                           f'{pct(d["nbp"]["stopa_ref"]["wartosc"])}. Oba warianty możesz porównać w kalkulatorze „Stała czy zmienna”.'))
        desc = (f'{nazwa} – {mies}: ranking {len(L)} ofert z {nb} banków według RRSO. Najniżej {pct(b0["rrso"])} ({b0["bank"]}). '
                'Oprocentowanie, prowizja, przykład i koszt całkowity.')
        strony[slug] = szablon(slug, f'{nazwa} – {mies} | kapitał', desc, f'{nazwa} – {mies}',
                               f'Ranking {len(L)} aktualnych ofert z {nb} banków, od najniższego RRSO. Przy każdej ofercie: oprocentowanie, '
                               f'prowizja, przykład z banku i całkowita kwota do zapłaty.', stan, '\n'.join(t), faq, d)

    # ---------- konta oszczędnościowe ----------
    kon = sorted([o for o in of.get('konta', []) if akt(o) and o.get('proc') is not None], key=lambda o: (-o['proc'], o['bank']))
    if kon:
        nb = len({o['bank'] for o in kon}); b0 = kon[0]
        t = [f'<h2>Ranking kont oszczędnościowych – {e(mies)}</h2>', lista(kon[:20], karta_konta)]
        bez = [o for o in kon if not o.get('spec')][:5]
        if bez:
            t.append('<h2>Bez specjalnych warunków</h2>' + lista(bez, karta_konta))
        t.append(f'<p class="note">Zysk przez 12 miesięcy liczymy dla {zl(KWOTA_LOK)} z miesięczną kapitalizacją i po podatku Belki: stawka promocyjna '
                 'obowiązuje do limitu kwoty i przez okres promocji, poza nimi stawka standardowa podana przez bank (0%, gdy jej nie podaje).</p>')
        faq = [(f'Które konto oszczędnościowe ma najwyższe oprocentowanie w {mies_w}?',
                f'Według danych ze stron banków z {stan} najwyżej oprocentowane jest {e(b0.get("nazwa"))} w {e(b0["bank"])}: {pct(b0["proc"])}'
                + (f' do {zl(b0["max"])}' if b0.get('max') else '') + (f' przez {okres(b0["okres_promocji_mies"])}' if b0.get('okres_promocji_mies') else '') + '.'
                + (f' Warunki: {e(b0.get("warunki"))}' if b0.get('spec') and b0.get('warunki') else '')),
               ('Konto oszczędnościowe czy lokata?', 'Na koncie oszczędnościowym możesz wypłacić pieniądze w każdej chwili bez utraty odsetek, ale bank może '
                'w każdej chwili zmienić oprocentowanie. Lokata gwarantuje stawkę na cały okres, a jej zerwanie zwykle oznacza utratę odsetek.'),
               ('Skąd pochodzą dane?', f'Z oficjalnych stron {nb} banków. Automat sprawdza je co tydzień; ostatnio {stan}.')]
        desc = (f'Najlepsze konta oszczędnościowe – {mies}: ranking {len(kon)} ofert z {nb} banków. Najwyżej {pct(b0["proc"])} ({b0["bank"]}). '
                'Limity kwot, czas promocji, stawka po promocji i zysk na rękę.')
        strony['najlepsze-konta-oszczednosciowe'] = szablon(
            'najlepsze-konta-oszczednosciowe', f'Najlepsze konta oszczędnościowe – {mies} | kapitał', desc,
            f'Najlepsze konta oszczędnościowe – {mies}',
            f'Ranking {len(kon)} kont oszczędnościowych z {nb} banków, od najwyższego oprocentowania. Przy każdym: limit kwoty, czas promocji, '
            'stawka po promocji i zysk na rękę.', stan, '\n'.join(t), faq, d)
    else:
        strony['najlepsze-konta-oszczednosciowe'] = szablon(
            'najlepsze-konta-oszczednosciowe', f'Najlepsze konta oszczędnościowe – {mies} | kapitał',
            'Ranking kont oszczędnościowych z oficjalnych stron banków, aktualizowany co tydzień.', 'Najlepsze konta oszczędnościowe',
            'Ranking kont oszczędnościowych z oficjalnych stron banków.', stan,
            '<p class="box">Ten ranking jest nowy. Oferty pojawią się po najbliższej cotygodniowej aktualizacji.</p>', [], d)

    # ---------- obligacje skarbowe ----------
    obl = sorted([o for o in of.get('obligacje', []) if o.get('proc') is not None], key=lambda o: (o.get('okres_mies') or 0))
    if obl:
        b0 = max(obl, key=lambda o: o['proc'])
        t = [f'<h2>Obligacje oszczędnościowe w sprzedaży – {e(mies)}</h2>', lista(obl, karta_obligacji),
             f'<p class="note">Zysk w pierwszym roku liczymy dla {zl(KWOTA_LOK)} (jedna obligacja kosztuje 100 zł) przy oprocentowaniu z pierwszego okresu, po podatku Belki 19%. '
             'W kolejnych latach oprocentowanie obligacji zmiennych i indeksowanych zależy od stóp NBP albo inflacji, więc całkowity zysk nie jest znany z góry.</p>']
        faq = [(f'Które obligacje skarbowe mają najwyższe oprocentowanie w {mies_w}?',
                f'Według serwisu Ministerstwa Finansów (stan z {stan}) najwyżej w pierwszym okresie oprocentowane są {e(b0.get("nazwa"))}: {pct(b0["proc"])}'
                + (f', a później {e(b0["oprocentowanie_dalej"])}' if b0.get('oprocentowanie_dalej') else '') + '.'),
               ('Czy obligacje skarbowe są bezpieczne?', 'To obligacje emitowane przez Skarb Państwa, czyli pożyczka dla państwa. Nie obejmuje ich gwarancja BFG, '
                'ale ich wykup gwarantuje państwo. Wcześniejszy wykup jest możliwy za niewielką opłatą.'),
               ('Czy od obligacji płaci się podatek Belki?', 'Tak, 19% od odsetek. Wyjątkiem są obligacje kupione w ramach IKE lub IKZE.')]
        desc = (f'Obligacje skarbowe – {mies}: oprocentowanie wszystkich obligacji oszczędnościowych w sprzedaży, marże, odsetki i opłaty za wcześniejszy wykup. '
                f'Najwyżej {pct(b0["proc"])} ({b0.get("symbol") or b0.get("nazwa")}).')
        strony['obligacje-skarbowe'] = szablon(
            'obligacje-skarbowe', f'Obligacje skarbowe – {mies}: oprocentowanie | kapitał', desc, f'Obligacje skarbowe – {mies}',
            'Wszystkie obligacje oszczędnościowe Skarbu Państwa w sprzedaży, prosto z serwisu Ministerstwa Finansów: oprocentowanie w pierwszym okresie, '
            'zasady w kolejnych latach, odsetki i opłata za wcześniejszy wykup.', stan, '\n'.join(t), faq, d)
    else:
        strony['obligacje-skarbowe'] = szablon(
            'obligacje-skarbowe', f'Obligacje skarbowe – {mies}: oprocentowanie | kapitał',
            'Oprocentowanie obligacji oszczędnościowych Skarbu Państwa z oficjalnego serwisu Ministerstwa Finansów.', 'Obligacje skarbowe',
            'Obligacje oszczędnościowe Skarbu Państwa z oficjalnego serwisu Ministerstwa Finansów.', stan,
            '<p class="box">To zestawienie jest nowe. Dane pojawią się po najbliższej cotygodniowej aktualizacji.</p>', [], d)

    strony['rankingi'] = strona_rankingow(d, stan, mies, {s: strony.get(s) is not None for s, _ in STRONY})
    import artykuly, test_zdolnosci
    prawne.R = sys.modules[__name__]
    op, prawne_strony = prawne.generuj(root)
    strony['o-serwisie'] = strona_o_serwisie(d, stan, prawne._operator_html(op).replace('<br>', ', '))
    strony.update(prawne_strony)
    test_zdolnosci.R = sys.modules[__name__]
    strony['test-zdolnosci-kredytowej'] = test_zdolnosci.strona(d, stan)
    artykuly.R = sys.modules[__name__]  # ten sam moduł (z tym samym adresem strony), nie druga kopia
    strony.update(artykuly.generuj(d, stan, ds))
    import widget
    widget.R = sys.modules[__name__]
    strony['widget-na-strone'] = widget.strona(stan, d)
    import zmiany
    zmiany.R = sys.modules[__name__]
    strony['zmiany-w-ofertach'] = zmiany.strona(d, stan, root, dzis)
    strony.update(banki.strony(d, stan, root, dzis))
    import okresy
    okresy.R = sys.modules[__name__]
    strony.update(okresy.strony(d, stan, mies, mies_w, dzis))
    for slug, tresc in strony.items():
        os.makedirs(os.path.join(root, slug), exist_ok=True)
        open(os.path.join(root, slug, 'index.html'), 'w', encoding='utf-8').write(tresc)
    open(os.path.join(root, '404.html'), 'w', encoding='utf-8').write(strona_404())
    os.makedirs(os.path.join(root, 'widget'), exist_ok=True)  # sam widget: bez mapy strony (noindex)
    open(os.path.join(root, 'widget', 'index.html'), 'w', encoding='utf-8').write(widget.widget(d, stan, h, dzis, prawne.wczytaj_widget_pro(root)))
    h2 = kontakt_w_index(statystyki_w_index(wsparcie_w_index(alert_w_index(adres_w_index(h)))))
    if h2 != h:
        open(page, 'w', encoding='utf-8').write(h2)
    lastmod = ds.isoformat()
    sm = ''.join(f'<url><loc>{SITE}{s + "/" if s else ""}</loc><lastmod>{lastmod}</lastmod></url>' for s in [''] + list(strony))
    open(os.path.join(root, 'sitemap.xml'), 'w', encoding='utf-8').write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    open(os.path.join(root, 'robots.txt'), 'w', encoding='utf-8').write(f'User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n')
    print('rankingi:', ', '.join(f'{s}/' for s in strony), '+ 404.html, sitemap.xml, robots.txt')


if __name__ == '__main__':
    main()

"""Strony banków: /banki/ (lista) i /banki/<bank>/ – wszystkie aktualne oferty jednego banku w jednym miejscu.

Dane te same co w rankingach (oficjalne strony banków). Kolejność ofert zależy wyłącznie od liczb.
"""
import json, re

R = None  # moduł rankingi (SITE, e, pct, glowa, naglowek, stopka, karta_*, lista)

KAT = [  # (rodzaj w danych, nagłówek, pole, czy oszczędności, slug rankingu)
    ('lokaty', 'Lokaty', 'proc', True, 'najlepsze-lokaty'),
    ('konta', 'Konta oszczędnościowe', 'proc', True, 'najlepsze-konta-oszczednosciowe'),
    ('gotowkowe', 'Kredyty gotówkowe', 'rrso', False, 'kredyty-gotowkowe'),
    ('konsolidacyjne', 'Kredyty konsolidacyjne', 'rrso', False, 'kredyty-konsolidacyjne'),
    ('hipoteczne', 'Kredyty hipoteczne', 'rrso', False, 'kredyty-hipoteczne'),
]
PL = str.maketrans('ąćęłńóśźżĄĆĘŁŃÓŚŹŻ', 'acelnoszzACELNOSZZ')
POJ = {'gotowkowe': 'kredyt gotówkowy', 'konsolidacyjne': 'kredyt konsolidacyjny', 'hipoteczne': 'kredyt hipoteczny'}
POMIN = {'Skarb Państwa'}  # obligacje mają własną stronę


def slug(bank):
    return re.sub(r'[^a-z0-9]+', '-', bank.translate(PL).lower()).strip('-')


def _oferty(d, dzis):
    """{bank: {rodzaj: [oferty posortowane]}} – tylko aktualne oferty z wartością w rankingu."""
    akt = lambda o: isinstance(o, dict) and not (o.get('koniec') and o['koniec'] < dzis)
    wynik = {}
    for k, _, pole, osz, _ in KAT:
        for o in d['oferty'].get(k) or []:
            if not akt(o) or o.get(pole) is None or o.get('bank') in POMIN:
                continue
            if k == 'lokaty' and re.search('fundusz', o.get('nazwa') or '', re.I):
                continue
            wynik.setdefault(o['bank'], {}).setdefault(k, []).append(o)
    for b in wynik.values():
        for k, _, pole, osz, _ in KAT:
            if k in b:
                b[k].sort(key=lambda o: (-o[pole] if osz else o[pole], bool(o.get('spec')), o.get('nazwa') or ''))
    return wynik


def _miejsce(of, bank, k, pole, osz):
    """Miejsce najlepszej oferty banku wśród najlepszych ofert wszystkich banków w danej kategorii."""
    naj = {b: v[k][0][pole] for b, v in of.items() if k in v}
    if bank not in naj:
        return None, 0
    lepsze = sum(1 for x in naj.values() if (x > naj[bank] if osz else x < naj[bank]))
    return lepsze + 1, len(naj)


def _historia(root, bank, tygodni=8):
    try:
        import zmiany
        zmiany.R = R
        hist = zmiany.wczytaj(root)
    except Exception:
        return ''
    wiersze = []
    for w in hist[:tygodni]:
        z = [x for x in (w.get('zmiany') or []) if x.get('bank') == bank]
        if z:
            wiersze.append(f'<p class="kat">Aktualizacja z {R.e(w["data"])}</p><ul class="zm">' + ''.join(zmiany._wiersz(x) for x in z) + '</ul>')
    return ''.join(wiersze)


def _szablon(sciezka, b, title, desc, okruchy, h1, lead, stan, tresc, faq):
    url = R.SITE + sciezka + '/'
    e = R.e
    ld = [{'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': R.SITE + s} for i, (n, s) in enumerate(okruchy)]}]
    if faq:
        ld.append({'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': re.sub('<[^>]+>', '', a)}} for q, a in faq]})
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    crumb = ' › '.join(f'<a href="{b}{s}">{e(n)}</a>' for n, s in okruchy[:-1]) + ' › ' + e(okruchy[-1][0])
    faq_html = ''.join(f'<details><summary>{e(q)}</summary><p>{a}</p></details>' for q, a in faq)
    return f"""{R.glowa(title, desc, url, b, extra=ldj)}
<body>
{R.naglowek(b, 'banki')}
<main>
<div class="crumb">{crumb}</div>
<h1>{e(h1)}</h1>
<p class="lead">{lead}</p>
<span class="stamp">Dane ze stron banków z dnia {e(stan)} · odświeżane co tydzień</span>
{tresc}
{'<h2>Najczęstsze pytania</h2>' + faq_html if faq else ''}
<p><a class="cta" href="{b}#oferty">Porównaj wszystkie oferty i przelicz w kalkulatorze</a></p>
{R.stopka(b)}
</main>
</body>
</html>
"""


def _karta(k, i, o):
    if k == 'lokaty':
        h = R.karta_lokaty(i, o)
    elif k == 'konta':
        h = R.karta_konta(i, o)
    else:
        h = R.karta_kredytu(i, o, k == 'hipoteczne')
    h = re.sub(r'<a class="banklink" href="[^"]*">(.*?)</a>', r'\1', h)  # na stronie banku bez linku do samej siebie
    return h.replace('href="../#', 'href="../../#')


def strona_banku(bank, v, of, d, stan, root):
    e, pct = R.e, R.pct
    t = [CSS]
    kafle, faq, opis = [], [], []
    for k, nag, pole, osz, rs in KAT:
        if k not in v:
            continue
        o = v[k][0]
        m, n = _miejsce(of, bank, k, pole, osz)
        kafle.append(f'<div class="box"><div class="note">{e(nag)}: {"najwyżej" if osz else "najniższe RRSO"}</div>'
                     f'<div class="big" style="text-align:left">{pct(o[pole])}</div><div class="note">{e(o.get("nazwa"))}</div>'
                     + (f'<div class="note">{m}. miejsce wśród {n} banków</div>' if m and n > 1 else '') + '</div>')
        opis.append(f'{nag.lower()} ({len(v[k])})')
        if osz:
            faq.append((f'Jakie jest najwyższe oprocentowanie ({nag.lower()}) w {bank}?',
                        f'Według strony banku z {e(stan)}: {pct(o[pole])} – {e(o.get("nazwa"))}'
                        + (f' na {R.okres(o["okres_mies"])}' if k == 'lokaty' and o.get('okres_mies') else '')
                        + (f'. Warunki: {e(o["warunki"])}' if o.get('spec') and o.get('warunki') else '') + '.'))
        else:
            faq.append((f'Jakie RRSO ma {POJ[k]} w {bank}?',
                        f'Najniższe RRSO z przykładów reprezentatywnych podanych przez bank ({e(stan)}): {pct(o[pole])} – {e(o.get("nazwa"))}. '
                        'Twoje RRSO zależy od kwoty, okresu i oceny zdolności kredytowej.'))
    t.append('<div class="top3">' + ''.join(kafle) + '</div>')
    for k, nag, pole, osz, rs in KAT:
        if k in v:
            t.append(f'<h2>{e(nag)} – {e(bank)}</h2>' + '<ol class="list">' + ''.join(_karta(k, i, o) for i, o in enumerate(v[k], 1)) + '</ol>'
                     + f'<p class="note"><a href="../../{rs}/">Porównaj z innymi bankami: {e(nag.lower())} →</a></p>')
    hist = _historia(root, bank)
    if hist:
        t.append(f'<h2>Ostatnie zmiany w ofercie {e(bank)}</h2>' + hist + '<p class="note"><a href="../../zmiany-w-ofertach/">Wszystkie zmiany w ofertach banków →</a></p>')
    zr = sorted({u for u in (d.get('zrodla') or {}).get(bank, []) if not u.endswith('sitemap.xml')})
    if zr:
        krotko = lambda u: re.sub(r'^https?://(www\.)?', '', u)[:90]
        t.append('<h2>Źródła danych</h2><p class="note">Oferty pobieramy wyłącznie z oficjalnych stron banku:</p><ul class="zm src">'
                 + ''.join(f'<li><a href="{e(u)}" rel="nofollow noopener" target="_blank">{e(krotko(u))}</a></li>' for u in zr) + '</ul>')
    t.append('<p class="note">Pokazujemy aktualne oferty z wartością liczbową (oprocentowanie albo RRSO). Zakończone promocje i lokaty połączone z funduszem inwestycyjnym pomijamy. '
             'Zysk na rękę liczymy dla ' + R.zl(R.KWOTA_LOK) + ' po podatku Belki.</p>')
    faq.append(('Czy bank płaci za miejsce na tej stronie?', 'Nie. Kapitał nie ma umów z bankami ani linków afiliacyjnych. Kolejność zależy wyłącznie od liczb ze stron banków.'))
    s = slug(bank)
    n = sum(len(x) for x in v.values())
    naj = [f'lokata do {pct(v["lokaty"][0]["proc"])}' if 'lokaty' in v else '', f'konto do {pct(v["konta"][0]["proc"])}' if 'konta' in v else '']
    naj = ', '.join(x for x in naj if x)
    tytul = f'{bank}: lokaty, konta, kredyty – {R.MIES[int(stan[3:5]) - 1]} {stan[6:]}'
    tytul = (tytul if len(tytul) <= 52 else f'{bank} – oferty {stan[3:]}') + ' | kapitał'
    opis_m = f'{bank} {stan}: {naj + ". " if naj else ""}{n} ofert ze strony banku z warunkami i porównaniem z innymi bankami.'
    return _szablon(f'banki/{s}', '../../', tytul, opis_m[:158],
                    [('Kapitał', ''), ('Banki', 'banki/'), (bank, f'banki/{s}/')], f'{bank} – oferty i oprocentowanie',
                    f'Wszystkie aktualne oferty {e(bank)}, które sprawdzamy co tydzień: {e(", ".join(opis))}. '
                    'Przy każdej ofercie warunki, link do strony banku i miejsce na tle innych banków.', stan, '\n'.join(t), faq)


def strona_listy(of, d, stan):
    e, pct = R.e, R.pct
    w = []
    for bank in sorted(of, key=lambda b: b.translate(PL).lower()):
        v = of[bank]
        kom = []
        for k, nag, pole, osz, _ in KAT:
            if k in v:
                kom.append(f'<td>{pct(v[k][0][pole])}</td>')
            else:
                kom.append('<td class="nd">—</td>')
        w.append(f'<tr><th scope="row"><a href="{slug(bank)}/">{e(bank)}</a></th>{"".join(kom)}<td>{sum(len(x) for x in v.values())}</td></tr>')
    brak = d.get('brak_danych') or []
    t = [CSS, '<div class="tabwrap"><table class="zt"><thead><tr><th>Bank</th><th>Lokata</th><th>Konto oszcz.</th><th>Gotówkowy (RRSO)</th>'
         '<th>Konsolidacyjny (RRSO)</th><th>Hipoteczny (RRSO)</th><th>Ofert</th></tr></thead><tbody>' + ''.join(w) + '</tbody></table></div>',
         '<p class="note">W kolumnach najlepsza aktualna oferta banku: najwyższe oprocentowanie lokaty i konta, najniższe RRSO kredytu. Kliknij nazwę banku, żeby zobaczyć wszystkie jego oferty.</p>']
    if brak:
        t.append('<h2>Banki bez danych</h2><ul class="zm">' + ''.join(f'<li><b>{e(b["bank"])}</b>: {e(b.get("powod") or "")}</li>' for b in brak) + '</ul>')
    t.append('<p class="note">Obligacje skarbowe mają osobną stronę: <a href="../obligacje-skarbowe/">obligacje skarbowe – aktualne oprocentowanie</a>.</p>')
    faq = [('Skąd pochodzą dane o bankach?', 'Wyłącznie z oficjalnych stron banków. Automat sprawdza je co tydzień, a każda liczba musi dosłownie występować na stronie banku.'),
           ('Dlaczego nie ma tu każdego banku?', 'Część banków blokuje automatyczne pobieranie danych, a banki spółdzielcze ustalają oprocentowanie lokalnie. Takich banków nie zgadujemy, tylko je pomijamy.')]
    return _szablon('banki', '../', f'Banki – porównanie ofert {len(of)} banków | kapitał',
                    f'Lista {len(of)} banków z najlepszą lokatą, kontem oszczędnościowym i RRSO kredytów w każdym z nich. Dane ze stron banków z {stan}.',
                    [('Kapitał', ''), ('Banki', 'banki/')], 'Banki – oferty w jednym miejscu',
                    f'Najlepsze aktualne oferty {len(of)} banków w jednej tabeli. Każdy bank ma osobną stronę ze wszystkimi lokatami, kontami i kredytami.',
                    stan, '\n'.join(t), faq)


CSS = ('<style>.zm{margin:.3em 0 1em;padding-left:1.2em}.zm li{margin:.25em 0}.kat{margin:.6em 0 0;font-weight:700;font-size:14px}'
       '.src li{word-break:break-all}.up{color:#0f7a54;font-weight:700}.down{color:#b4232a;font-weight:700}'
       '.tabwrap{overflow-x:auto}.zt{border-collapse:collapse;width:100%;font-size:14.5px}.zt th,.zt td{text-align:left;padding:8px 10px;border-bottom:1px solid #dfe4ef;vertical-align:top;white-space:nowrap}'
       '.zt thead th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5b6785;white-space:normal}.zt .nd{color:#8a94ad}'
       '@media (prefers-color-scheme:dark){.up{color:#34d399}.down{color:#f87171}.zt th,.zt td{border-color:#26335c}.zt thead th{color:#a9b4d0}}</style>')


def strony(d, stan, root, dzis):
    of = _oferty(d, dzis)
    wynik = {'banki': strona_listy(of, d, stan)}
    for bank, v in of.items():
        wynik['banki/' + slug(bank)] = strona_banku(bank, v, of, d, stan, root)
    return wynik

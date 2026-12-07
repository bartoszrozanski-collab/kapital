"""Historia cotygodniowych zmian ofert (historia.json) i strona „Zmiany w ofertach banków”.

historia.json – lista tygodni (najnowszy pierwszy), każdy: data, zmiany (nowe, wycofane, zmiany stawek)
i „najlepsze” – migawka najlepszych stawek w danym tygodniu (do wykresów historii).
Plik powstaje przy aktualizacji (aktualizuj.py) i trafia do repozytorium razem z danymi.
"""
import datetime, json, os, re

R = None  # moduł rankingi (SITE, e, pct, szablon)

KINDS = ['lokaty', 'konta', 'obligacje', 'hipoteczne', 'gotowkowe', 'konsolidacyjne']
OSZCZ = {'lokaty', 'konta', 'obligacje'}
POLE = {k: ('proc' if k in OSZCZ else 'rrso') for k in KINDS}
NAZWY = {'lokaty': 'Lokaty', 'konta': 'Konta oszczędnościowe', 'obligacje': 'Obligacje skarbowe',
         'hipoteczne': 'Kredyty hipoteczne', 'gotowkowe': 'Kredyty gotówkowe', 'konsolidacyjne': 'Kredyty konsolidacyjne'}
RANK = {'lokaty': 'najlepsze-lokaty', 'konta': 'najlepsze-konta-oszczednosciowe', 'obligacje': 'obligacje-skarbowe',
        'hipoteczne': 'kredyty-hipoteczne', 'gotowkowe': 'kredyty-gotowkowe', 'konsolidacyjne': 'kredyty-konsolidacyjne'}
PLIK = 'historia.json'
MAKS_TYGODNI = 104


def _iso(dmy):
    return datetime.datetime.strptime(dmy, '%d.%m.%Y').date().isoformat()


def aktywna(o, dzis):
    return not (o.get('koniec') and o['koniec'] < dzis) and not re.search('fundusz', o.get('nazwa') or '', re.I)


def najlepsze(d, dzis):
    """Migawka najlepszych stawek: lokaty 3/6/12 mies., konto, obligacje (najwyższe), kredyty (najniższe RRSO)."""
    of, out = d['oferty'], {}
    lok = [o for o in of.get('lokaty', []) if aktywna(o, dzis) and o.get('proc') is not None]
    for m in (3, 6, 12):
        L = [o for o in lok if o.get('okres_mies') and abs(o['okres_mies'] - m) < 0.6]
        if L:
            o = max(L, key=lambda o: o['proc']); out[f'lokata_{m}'] = {'bank': o['bank'], 'nazwa': o.get('nazwa'), 'v': o['proc']}
    for k in ('konta', 'obligacje'):  # obligacje rodzinne (tylko dla 800+) nie są dostępne dla każdego
        L = [o for o in of.get(k, []) if aktywna(o, dzis) and o.get('proc') is not None
             and not re.search(r'beneficjent|800\+', o.get('warunki') or '', re.I)]
        if L:
            o = max(L, key=lambda o: o['proc']); out[k] = {'bank': o['bank'], 'nazwa': o.get('nazwa'), 'v': o['proc']}
    for k in ('hipoteczne', 'gotowkowe', 'konsolidacyjne'):
        L = [o for o in of.get(k, []) if aktywna(o, dzis) and o.get('rrso') is not None]
        if L:
            o = min(L, key=lambda o: o['rrso']); out[k] = {'bank': o['bank'], 'nazwa': o.get('nazwa'), 'v': o['rrso']}
    return out


def porownaj(przed, po, banki=None):
    """Zmiany między dwoma stanami danych (tylko dla podanych banków, None = wszystkie).
    Para „nowa” + „wycofana” z tym samym bankiem, okresem i stawką to zmiana nazwy – pomijamy ją."""
    klucz = lambda o: (o['bank'], o.get('nazwa'), o.get('okres_mies'))
    wynik = []
    for k in KINDS:
        f = POLE[k]
        stare = {klucz(o): o for o in przed['oferty'].get(k, []) if banki is None or o['bank'] in banki}
        nowe = {klucz(o): o for o in po['oferty'].get(k, []) if banki is None or o['bank'] in banki}
        dodane = [o for kl, o in nowe.items() if kl not in stare]
        usuniete = [o for kl, o in stare.items() if kl not in nowe]
        rdzen = lambda n: re.sub(r'\s+', ' ', re.sub(r'\([^)]*\)', '', (n or '').lower())).strip(' -–')
        for o in list(dodane):  # zmiana nazwy tej samej oferty
            para = next((p for p in usuniete if p['bank'] == o['bank'] and p.get('okres_mies') == o.get('okres_mies')
                         and p.get(f) == o.get(f)), None)
            if para:
                dodane.remove(o); usuniete.remove(para); continue
            # ta sama oferta z dopiskiem w nawiasie („Lokata mobilna” → „Lokata mobilna (3 mies.)”) i nową stawką
            para = next((p for p in usuniete if p['bank'] == o['bank'] and rdzen(p.get('nazwa')) == rdzen(o.get('nazwa'))
                         and (p.get('okres_mies') in (None, o.get('okres_mies')) or o.get('okres_mies') is None)), None)
            if para:
                dodane.remove(o); usuniete.remove(para)
                if o.get(f) is not None and para.get(f) is not None and o[f] != para[f]:
                    wynik.append({'typ': 'zmiana', 'kind': k, 'bank': o['bank'], 'nazwa': o.get('nazwa'), 'przed': para[f], 'po': o[f]})
        for o in dodane:
            wynik.append({'typ': 'nowa', 'kind': k, 'bank': o['bank'], 'nazwa': o.get('nazwa'), 'po': o.get(f)})
        for o in usuniete:
            wynik.append({'typ': 'wycofana', 'kind': k, 'bank': o['bank'], 'nazwa': o.get('nazwa'), 'przed': o.get(f)})
        for kl, o in nowe.items():
            p = stare.get(kl)
            if p and o.get(f) is not None and p.get(f) is not None and o[f] != p[f]:
                wynik.append({'typ': 'zmiana', 'kind': k, 'bank': o['bank'], 'nazwa': o.get('nazwa'), 'przed': p[f], 'po': o[f]})
    return wynik


def wczytaj(root):
    p = os.path.join(root, PLIK)
    try:
        h = json.load(open(p, encoding='utf-8'))
        return h if isinstance(h, list) else []
    except (OSError, ValueError):
        return []


def zapisz(root, data, zmiany, d):
    """Dopisuje (albo podmienia) tydzień z datą `data` (DD.MM.RRRR)."""
    h = [w for w in wczytaj(root) if w.get('data') != data]
    h.insert(0, {'data': data, 'zmiany': zmiany, 'najlepsze': najlepsze(d, _iso(data))})
    h.sort(key=lambda w: _iso(w['data']), reverse=True)
    json.dump(h[:MAKS_TYGODNI], open(os.path.join(root, PLIK), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------- strona ----------

def _lepiej(z):
    """Czy zmiana jest korzystna dla klienta: wyższe oprocentowanie oszczędności, niższe RRSO kredytów."""
    r = z['po'] - z['przed']
    return r > 0 if z['kind'] in OSZCZ else r < 0


def _wiersz(z):
    e, pct = R.e, R.pct
    f = 'oprocentowanie' if z['kind'] in OSZCZ else 'RRSO'
    if z['typ'] == 'zmiana':
        r = round(z['po'] - z['przed'], 2)
        return (f'<li><b>{e(z["bank"])}</b>, {e(z.get("nazwa") or "")}: {f} {pct(z["przed"])} → <b>{pct(z["po"])}</b> '
                f'<span class="{"up" if _lepiej(z) else "down"}">({"+" if r > 0 else ""}{str(r).replace(".", ",")} pp)</span></li>')
    if z['typ'] == 'nowa':
        return f'<li><b>{e(z["bank"])}</b>, {e(z.get("nazwa") or "")}{": " + f + " " + pct(z["po"]) if z.get("po") is not None else ""}</li>'
    return f'<li><b>{e(z["bank"])}</b>, {e(z.get("nazwa") or "")}{" (było " + pct(z["przed"]) + ")" if z.get("przed") is not None else ""}</li>'


def _tydzien(w):
    e = R.e
    if w.get('zmiany') is None:
        return '<p>Dla tego tygodnia mamy tylko zestawienie najlepszych stawek (historię zmian prowadzimy od kolejnej aktualizacji).</p>'
    Z = w.get('zmiany') or []
    if not Z:
        return '<p>W tym tygodniu banki nie zmieniły stawek w sprawdzanych ofertach.</p>'
    grupy = [('Lepiej dla oszczędzających (wyższe oprocentowanie)', lambda z: z['typ'] == 'zmiana' and z['kind'] in OSZCZ and _lepiej(z)),
             ('Gorzej dla oszczędzających (niższe oprocentowanie)', lambda z: z['typ'] == 'zmiana' and z['kind'] in OSZCZ and not _lepiej(z)),
             ('Kredyty taniej (niższe RRSO)', lambda z: z['typ'] == 'zmiana' and z['kind'] not in OSZCZ and _lepiej(z)),
             ('Kredyty drożej (wyższe RRSO)', lambda z: z['typ'] == 'zmiana' and z['kind'] not in OSZCZ and not _lepiej(z)),
             ('Nowe oferty', lambda z: z['typ'] == 'nowa'),
             ('Oferty, które zniknęły ze stron banków', lambda z: z['typ'] == 'wycofana')]
    out = []
    for tyt, f in grupy:
        L = [z for z in Z if f(z)]
        if not L:
            continue
        out.append(f'<h3>{tyt} <span class="note">({len(L)})</span></h3>')
        for k in KINDS:
            Lk = [z for z in L if z['kind'] == k]
            if Lk:
                out.append(f'<p class="kat"><a href="../{RANK[k]}/">{NAZWY[k]}</a></p><ul class="zm">' + ''.join(_wiersz(z) for z in Lk) + '</ul>')
    return '\n'.join(out)


def _podsumowanie(w):
    if w.get('zmiany') is None:
        return 'tylko najlepsze stawki'
    Z = w.get('zmiany') or []
    n = lambda f: sum(1 for z in Z if f(z))
    czesci = []
    up = n(lambda z: z['typ'] == 'zmiana' and z['kind'] in OSZCZ and _lepiej(z))
    dn = n(lambda z: z['typ'] == 'zmiana' and z['kind'] in OSZCZ and not _lepiej(z))
    kt = n(lambda z: z['typ'] == 'zmiana' and z['kind'] not in OSZCZ and _lepiej(z))
    kd = n(lambda z: z['typ'] == 'zmiana' and z['kind'] not in OSZCZ and not _lepiej(z))
    nw, wy = n(lambda z: z['typ'] == 'nowa'), n(lambda z: z['typ'] == 'wycofana')
    for v, t in ((nw, 'nowe oferty'), (up, 'podwyżki oprocentowania'), (dn, 'obniżki oprocentowania'),
                 (kt, 'tańsze kredyty'), (kd, 'droższe kredyty'), (wy, 'wycofane oferty')):
        if v:
            czesci.append(f'{t}: {v}')
    return '; '.join(czesci) or 'bez zmian stawek'


def _koncza(d, dzis, dni=21):
    e, pct = R.e, R.pct
    gr = (datetime.date.fromisoformat(dzis) + datetime.timedelta(days=dni)).isoformat()
    L = []
    for k in KINDS:
        for o in d['oferty'].get(k, []):
            if o.get('koniec') and dzis <= o['koniec'] <= gr:
                L.append((o['koniec'], k, o))
    if not L:
        return ''
    L.sort(key=lambda x: (x[0], x[2]['bank']))
    li = ''.join(f'<li><b>{e(R.data_pl(kon))}</b> · <a href="../{RANK[k]}/">{NAZWY[k].lower()}</a> · <b>{e(o["bank"])}</b>, {e(o.get("nazwa") or "")}'
                 f'{" – " + pct(o.get(POLE[k])) if o.get(POLE[k]) is not None else ""}</li>' for kon, k, o in L)
    return f'<h2>Promocje, które kończą się w ciągu {dni} dni</h2><ul class="zm">{li}</ul>'


def _najlepsze_tab(n, poprz):
    e, pct = R.e, R.pct
    wiersze = [('lokata_3', 'Lokata 3 mies.', 'lokaty'), ('lokata_6', 'Lokata 6 mies.', 'lokaty'), ('lokata_12', 'Lokata 12 mies.', 'lokaty'),
               ('konta', 'Konto oszczędnościowe', 'konta'), ('obligacje', 'Obligacje skarbowe', 'obligacje'),
               ('hipoteczne', 'Kredyt hipoteczny (RRSO)', 'hipoteczne'), ('gotowkowe', 'Kredyt gotówkowy (RRSO)', 'gotowkowe'),
               ('konsolidacyjne', 'Kredyt konsolidacyjny (RRSO)', 'konsolidacyjne')]
    tr = []
    for key, nazwa, k in wiersze:
        x = n.get(key)
        if not x:
            continue
        p = (poprz or {}).get(key)
        zm = ''
        if p and p.get('v') is not None and p['v'] != x['v']:
            r = round(x['v'] - p['v'], 2)
            lep = r > 0 if k in OSZCZ else r < 0
            zm = f' <span class="{"up" if lep else "down"}">({"+" if r > 0 else ""}{str(r).replace(".", ",")} pp)</span>'
        tr.append(f'<tr><td><a href="../{RANK[k]}/">{nazwa}</a></td><td><b>{pct(x["v"])}</b>{zm}</td><td>{e(x["bank"])}<br><span class="note">{e(x.get("nazwa") or "")}</span></td></tr>')
    return ('<div class="tabwrap"><table class="zt"><thead><tr><th>Produkt</th><th>Najlepsza stawka</th><th>Bank i oferta</th></tr></thead><tbody>'
            + ''.join(tr) + '</tbody></table></div>') if tr else ''


CSS = ('<style>.zm{margin:.3em 0 1em;padding-left:1.2em}.zm li{margin:.25em 0}.kat{margin:.6em 0 0;font-weight:700;font-size:14px}'
       '.up{color:#0f7a54;font-weight:700}.down{color:#b4232a;font-weight:700}'
       '.tabwrap{overflow-x:auto}.zt{border-collapse:collapse;width:100%;font-size:14.5px}.zt th,.zt td{text-align:left;padding:8px 10px;border-bottom:1px solid #dfe4ef;vertical-align:top}'
       '.zt th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5b6785}'
       '@media (prefers-color-scheme:dark){.up{color:#34d399}.down{color:#f87171}.zt th,.zt td{border-color:#26335c}.zt th{color:#a9b4d0}}'
       '.arch summary{cursor:pointer;font-weight:700;padding:6px 0}</style>')


def strona(d, stan, root, dzis):
    e = R.e
    hist = wczytaj(root)
    akt = hist[0] if hist else None
    n_teraz = najlepsze(d, dzis)
    poprz_n = hist[1].get('najlepsze') if len(hist) > 1 else None
    t = [CSS, '<h2>Najlepsze stawki teraz</h2>', _najlepsze_tab(n_teraz, poprz_n),
         '<p class="note">W nawiasie zmiana w porównaniu z poprzednim tygodniem. Szczegóły i warunki ofert są w rankingach.</p>',
         _koncza(d, dzis)]
    if akt:
        t += [f'<h2>Co się zmieniło – aktualizacja z {e(akt["data"])}</h2>',
              f'<p><b>W skrócie:</b> {e(_podsumowanie(akt))}.</p>', _tydzien(akt)]
        if len(hist) > 1:
            t.append('<h2>Poprzednie tygodnie</h2>')
            for w in hist[1:26]:
                t.append(f'<details class="arch"><summary>Aktualizacja z {e(w["data"])} – {e(_podsumowanie(w))}</summary>{_tydzien(w)}</details>')
    else:
        t.append('<p class="box">Historia zmian pojawi się po najbliższej cotygodniowej aktualizacji.</p>')
    t.append('<p class="note">Porównujemy oferty z oficjalnych stron banków i Ministerstwa Finansów z poprzednią aktualizacją. '
             '„Zniknęła” oznacza, że oferty nie ma już na stronie banku (koniec promocji, wycofanie albo zmiana adresu strony). '
             'Zmiana nazwy tej samej oferty przy tej samej stawce nie jest liczona jako zmiana.</p>')
    faq = [('Jak często aktualizujecie oferty?', 'Co tydzień automatycznie sprawdzamy strony banków. Zmiany stawek i nowe oferty trafiają na tę stronę po każdej aktualizacji.'),
           ('Skąd wiecie, że oferta się zmieniła?', 'Porównujemy oprocentowanie (przy kredytach RRSO) każdej oferty z poprzednią aktualizacją. Dane pochodzą wyłącznie z oficjalnych stron banków i serwisu obligacji skarbowych Ministerstwa Finansów.')]
    tyt_data = akt['data'] if akt else stan
    return R.szablon('zmiany-w-ofertach', f'Zmiany w ofertach banków – tydzień do {tyt_data} | kapitał',
                     f'Co się zmieniło w lokatach, kontach oszczędnościowych, obligacjach i kredytach w tym tygodniu: nowe oferty, podwyżki i obniżki, kończące się promocje. Stan na {stan}.',
                     'Zmiany w ofertach banków',
                     'Co tydzień sprawdzamy oficjalne strony banków. Tu widać, co się zmieniło od poprzedniej aktualizacji: nowe oferty, podwyżki i obniżki stawek oraz promocje, które wkrótce się kończą.',
                     stan, '\n'.join(x for x in t if x), faq, d)

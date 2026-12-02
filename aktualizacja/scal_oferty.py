#!/usr/bin/env python3
"""Scala świeżo pobrane oferty banków z danymi zapisanymi w stronie kalkulatora.

Użycie:
  python3 scal_oferty.py STRONA.html DATA(DD.MM.RRRR) plik1.json [plik2.json ...] [--nbp nbp.json]
  python3 scal_oferty.py STRONA.html DATA --bez-pobierania     (tylko kontrola i uzupełnienie obecnych danych)

Każdy plik JSON ma format:
  {"lokaty":[...], "hipoteczne":[...], "gotowkowe":[...], "zrodla":{bank:[url]}, "uwagi":[...]}

Co robi:
  * normalizuje liczby, łączy pole "uwaga" z "warunki", czyści uwagi techniczne,
  * oznacza lokaty ze specjalnymi warunkami (spec),
  * porównuje stawki z poprzednią wersją: pole "zmiana" (w punktach procentowych) i "nowa",
  * banki, których tym razem nie udało się pobrać, zostają z poprzednimi danymi
    i datą "pobrano" z poprzedniej aktualizacji,
  * odrzuca oferty, których źródło (URL) jest wykluczone w robots.txt banku,
  * odczytuje z warunków datę końca promocji (pole "koniec", RRRR-MM-DD),
  * sprawdza spójność liczb: dla kredytów gotówkowych przelicza RRSO z kwoty, okresu,
    oprocentowania i prowizji i przy różnicy > 0,5 pp dodaje "ostrzezenie"; odrzuca wartości spoza zakresu,
  * zapisuje dane z powrotem do <script id="dane-ofert"> w STRONA.html.
"""
import json, re, sys, subprocess, urllib.parse, urllib.robotparser, datetime

# Banki, których nie da się porównać automatycznie (pokazywane na stronie z linkiem do banku).
BRAK = [
    {'bank': 'ING Bank Śląski', 'url': 'https://www.ing.pl/', 'powod': 'strona blokuje automatyczne pobieranie danych'},
    {'bank': 'BOŚ Bank', 'url': 'https://www.bosbank.pl/', 'powod': 'strona blokuje automatyczne pobieranie danych'},
    {'bank': 'Banki spółdzielcze (SGB, BPS lokalnie)', 'url': 'https://www.sgb.pl/',
     'powod': 'oprocentowanie ustala każdy lokalny bank spółdzielczy osobno'},
]

MARK = '<script id="dane-ofert" type="application/json">'
KINDS = ['lokaty', 'konta', 'obligacje', 'hipoteczne', 'gotowkowe', 'konsolidacyjne']
POLE = {k: ('proc' if k in ('lokaty', 'konta', 'obligacje') else 'rrso') for k in KINDS}
SPEC = re.compile(r'nowe środki|nowych środk|nowy klient|nowych klient|nowi klienci|wpływ|fundusz|urodzin|aktywn|'
                  r'w aplikacji|tylko dla|nowych użytkown|niskim saldem|mkont|\bror\b|wymaga', re.I)
BAD = re.compile(r'SEO|wyliczon|nie podana wprost|nie podano|null|curl|playwright|scrap|pobiera', re.I)


def num(v):
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        return float(str(v).replace('%', '').replace(' ', '').replace(' ', '').replace(',', '.'))
    except ValueError:
        return None


def clean(text):
    if not text:
        return ''
    parts = re.split(r'(?<=[.;])\s+', text)
    return ' '.join(p for p in parts if not BAD.search(p)).strip()


_ROBOTS = {}


def robots_ok(url):
    """True, jeśli robots.txt hosta pozwala pobrać ten adres (brak robots.txt = wolno)."""
    if not url:
        return True
    u = urllib.parse.urlparse(url)
    if u.netloc not in _ROBOTS:
        try:
            txt = subprocess.run(['curl', '-s', '-L', '-m', '20', '-A', 'Mozilla/5.0', f'https://{u.netloc}/robots.txt'],
                                 capture_output=True, text=True).stdout
        except Exception:
            txt = ''
        rp = urllib.robotparser.RobotFileParser()
        rp.parse([] if ('<html' in txt[:500].lower() or not txt.strip()) else txt.splitlines())
        _ROBOTS[u.netloc] = rp
    return _ROBOTS[u.netloc].can_fetch('*', url)


DATE_END = re.compile(r'(?:\bdo\b|–|—|-)\s*(\d{1,2})\.(\d{1,2})\.(20\d\d)')


def koniec_promocji(text):
    """Najpóźniejsza data poprzedzona 'do' albo myślnikiem, np. 'do 9.12.2026', '15.11–14.12.2026'."""
    best = None
    text = text or ''
    for mt in DATE_END.finditer(text):
        d, m, y = mt.groups()
        przed = text[max(0, mt.start() - 25):mt.start()].lower()
        if any(w in przed for w in ('tygodn', 'kalkulac', 'przykład', 'stan ', 'saldo', 'odniesienia')):
            continue  # to data stawki/przykładu, nie koniec promocji
        try:
            dt = datetime.date(int(y), int(m), int(d))
        except ValueError:
            continue
        best = dt if best is None or dt > best else best
    return best.isoformat() if best else None


def annu(K, i, n):
    return K / n if i == 0 else K * i / (1 - (1 + i) ** -n)


def rrso_przelicz(o):
    """RRSO z kwoty, okresu, oprocentowania i prowizji (raty równe, prowizja doliczona), metodą z ustawy."""
    K, n, r = o.get('kwota'), o.get('okres_mies'), o.get('proc')
    if not K or not n or r is None:
        return None
    n = int(round(n)); i = r / 1200
    A = round(annu(K * (1 + (o.get('prowizja') or 0) / 100), i, n), 2)
    f = lambda X: K - sum(A / (1 + X) ** (k / 12) for k in range(1, n + 1))
    lo, hi = -0.5, 5.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return round(lo * 100, 2)


def kontrola(k, o):
    """Zwraca None (oferta odrzucona) albo ofertę z polami koniec/ostrzezenie."""
    if not robots_ok(o.get('url')):
        print('  pominięto (robots.txt):', o.get('bank'), o.get('nazwa'))
        return None
    if k == 'lokaty':
        if o.get('proc') is None or not (0 < o['proc'] <= 15) or not (0 < (o.get('okres_mies') or 0) <= 120):
            print('  pominięto (wartość poza zakresem):', o.get('bank'), o.get('nazwa'), o.get('proc'), o.get('okres_mies'))
            return None
    elif k in ('konta', 'obligacje'):
        if o.get('proc') is None or not (0 < o['proc'] <= 15) or (k == 'obligacje' and not (0 < (o.get('okres_mies') or 0) <= 150)):
            print('  pominięto (wartość poza zakresem):', o.get('bank'), o.get('nazwa'), o.get('proc'), o.get('okres_mies'))
            return None
    else:
        for f, lo, hi in [('rrso', 0, 40), ('proc', 0, 30)]:
            if o.get(f) is not None and not (lo < o[f] <= hi):
                print('  pominięto (wartość poza zakresem):', o.get('bank'), o.get('nazwa'), f, o[f]); return None
    o['koniec'] = koniec_promocji(o.get('warunki'))
    o.pop('ostrzezenie', None)
    if k in ('gotowkowe', 'konsolidacyjne') and o.get('rrso') is not None:
        x = rrso_przelicz(o)
        if x is not None and abs(x - o['rrso']) > 0.5:
            pl = lambda v: f'{v:.2f}'.replace('.', ',')
            o['ostrzezenie'] = (f'RRSO banku ({pl(o["rrso"])} %) jest wyższe niż wynika z oprocentowania i prowizji ({pl(x)} %). '
                                'Różnica to zwykle obowiązkowe ubezpieczenie, pakiet albo opłata za konto. Sprawdź u banku.')
    return o


def key(o):
    return (o.get('bank', '').strip().lower(), re.sub(r'\s+', ' ', o.get('nazwa', '')).strip().lower(),
            round(o.get('okres_mies') or 0, 1))


def main():
    args = sys.argv[1:]
    nbp_path = None
    if '--nbp' in args:
        i = args.index('--nbp'); nbp_path = args[i + 1]; del args[i:i + 2]
    bez = '--bez-pobierania' in args
    if bez:
        args.remove('--bez-pobierania')
    page, stan, files = args[0], args[1], args[2:]
    html = open(page, encoding='utf-8').read()
    a = html.index(MARK) + len(MARK); b = html.index('</script>', a)
    old = json.loads(html[a:b].replace('<\\/', '</'))
    old_of = old.get('oferty', {})

    new = {k: [] for k in KINDS}
    zrodla, uwagi = {}, []
    for f in files:
        d = json.load(open(f, encoding='utf-8'))
        zrodla.update(d.get('zrodla') or {})
        uwagi += d.get('uwagi') or []
        for k in KINDS:
            for o in d.get(k) or []:
                for fld in ['proc', 'okres_mies', 'min', 'max', 'kwota', 'marza', 'prowizja', 'rrso', 'do_zaplaty', 'proc_po',
                            'okres_promocji_mies', 'oplata']:
                    if fld in o:
                        o[fld] = num(o[fld])
                if o.get('uwaga'):
                    o['warunki'] = '; '.join(x for x in [o.get('warunki'), o.pop('uwaga')] if x)
                o['warunki'] = clean(o.get('warunki'))
                if k == 'lokaty':
                    if o.get('proc') is None or not o.get('okres_mies'):
                        continue
                    t = o['warunki'].lower().replace('brak warunku nowych środków', '')
                    o['spec'] = bool(SPEC.search(t))
                elif k in ('konta', 'obligacje'):
                    if o.get('proc') is None:
                        continue
                    if k == 'konta':
                        o['spec'] = bool(SPEC.search(o['warunki'].lower().replace('brak warunku nowych środków', '')))
                elif o.get('rrso') is None and o.get('proc') is None:
                    continue
                o['pobrano'] = stan
                new[k].append(o)

    if bez:  # tylko kontrola obecnych danych
        for k in KINDS:
            new[k] = [o for o in (kontrola(k, o) for o in old_of.get(k, [])) if o]
        old['oferty'] = {**old_of, **{k: new[k] for k in KINDS}}
        old['brak_danych'] = BRAK
        out = json.dumps(old, ensure_ascii=False).replace('</', '<\\/')
        open(page, 'w', encoding='utf-8').write(html[:a] + out + html[b:])
        print({k: len(new[k]) for k in KINDS}, 'ostrzeżenia:', sum(1 for k in KINDS for o in new[k] if o.get('ostrzezenie')),
              'z datą końca:', sum(1 for k in KINDS for o in new[k] if o.get('koniec')))
        return
    for k in KINDS:
        new[k] = [o for o in (kontrola(k, o) for o in new[k]) if o]

    fresh_banks = {o['bank'] for k in KINDS for o in new[k]}
    kept = set()
    for k in KINDS:
        prev = {key(o): o for o in old_of.get(k, [])}
        field = POLE[k]
        for o in new[k]:
            p = prev.get(key(o))
            o.pop('zmiana', None); o.pop('nowa', None)
            if p is None:
                o['nowa'] = True
            elif p.get(field) is not None and o.get(field) is not None and abs(o[field] - p[field]) > 0.001:
                o['zmiana'] = round(o[field] - p[field], 2)
        # banki, których się tym razem nie udało pobrać: zostają stare dane
        for o in old_of.get(k, []):
            if o['bank'] not in fresh_banks:
                o.pop('zmiana', None); o.pop('nowa', None)
                o.setdefault('pobrano', old.get('stan'))
                new[k].append(o); kept.add(o['bank'])

    all_banks = sorted({o['bank'] for k in KINDS for o in new[k]})
    note = f"Źródło: oficjalne strony banków ({', '.join(all_banks)}), pobrane {stan}."
    if kept:
        note += f" Bez nowej aktualizacji (dane z poprzedniego pobrania): {', '.join(sorted(kept))}."
    note += " Pominięto lokaty połączone z funduszem inwestycyjnym, bo część pieniędzy idzie wtedy na inwestycję, a nie na lokatę."
    new['uwagi_widoczne'] = [note]

    nbp = old.get('nbp')
    if nbp_path:
        n = json.load(open(nbp_path, encoding='utf-8'))
        if (n.get('stopa_ref') or {}).get('wartosc') is not None:
            nbp = {**(nbp or {}), 'stopa_ref': n['stopa_ref'], 'url': n['stopa_ref'].get('url')}
            nbp['miesiac_opis'] = 'stopa obowiązująca od ' + str(n['stopa_ref'].get('od_kiedy'))
        for f in ['depozyty', 'historia']:
            if n.get(f):
                nbp[f] = n[f]
        for f in ['mieszkaniowe', 'konsumpcyjne']:
            if (n.get(f) or {}).get('proc') is not None:
                nbp[f] = n[f]

    data = dict(old)  # zachowaj pozostałe pola (np. 'podpisy' z sprawdz_zmiany.py)
    data.update({'brak_danych': BRAK, 'stan': stan, 'poprzedni_stan': old.get('stan'), 'oferty': new, 'nbp': nbp,
                 'zrodla': {**(old.get('zrodla') or {}), **zrodla}})
    out = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    open(page, 'w', encoding='utf-8').write(html[:a] + out + html[b:])
    print({k: len(new[k]) for k in KINDS}, 'banki:', len(all_banks), 'bez aktualizacji:', sorted(kept))
    print('zmiany:', sum(1 for k in KINDS for o in new[k] if o.get('zmiana')), 'nowe:', sum(1 for k in KINDS for o in new[k] if o.get('nowa')))
    if uwagi:
        print('UWAGI Z POBIERANIA:'); [print(' -', u) for u in uwagi]


if __name__ == '__main__':
    main()

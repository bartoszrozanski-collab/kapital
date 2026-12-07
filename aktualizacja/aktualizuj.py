#!/usr/bin/env python3
"""Cotygodniowa aktualizacja ofert: sprawdzenie zmian -> pobranie (darmowy model) -> scalenie -> podsumowanie.

Użycie:  python3 aktualizacja/aktualizuj.py index.html
Zmienne: PELNA=true  wymusza pobranie wszystkich banków (domyślnie: tylko w pierwszy wtorek miesiąca)
         BANKI="PKO BP,Pekao"  pobiera tylko wskazane banki
Wynik:   zaktualizowany index.html i plik podsumowanie.md (treść propozycji zmian na GitHubie).
"""
import datetime, json, os, subprocess, sys, zoneinfo

TU = os.path.dirname(os.path.abspath(__file__))
MARK = '<script id="dane-ofert" type="application/json">'
KINDS = ['lokaty', 'konta', 'obligacje', 'hipoteczne', 'gotowkowe', 'konsolidacyjne']
OBL = 'Skarb Państwa'


def dane(page):
    h = open(page, encoding='utf-8').read()
    a = h.index(MARK) + len(MARK)
    return json.loads(h[a:h.index('</script>', a)].replace('<\\/', '</'))


def py(*args):
    """Uruchamia skrypt; jego komunikaty widać na żywo w dzienniku GitHub Actions."""
    r = subprocess.run([sys.executable, '-u', *args])
    if r.returncode:
        raise SystemExit(f'Błąd: {os.path.basename(args[0])} zakończył się kodem {r.returncode}')


def najlepsze(d):
    dz = datetime.date.today().isoformat()
    akt = lambda o: not (o.get('koniec') and o['koniec'] < dz)
    lok = [o for o in d['oferty']['lokaty'] if akt(o) and 'fundusz' not in (o.get('nazwa') or '').lower()]
    out = []
    if lok:
        o = max(lok, key=lambda o: o['proc']); out.append(f"- Najwyższa lokata: **{o['bank']}**, {o['nazwa']}: {o['proc']} % (warunki: {o.get('warunki') or '—'})")
    for k, n in (('konta', 'konto oszczędnościowe'), ('obligacje', 'obligacje')):
        L = [o for o in d['oferty'].get(k, []) if akt(o) and o.get('proc') is not None]
        if L:
            o = max(L, key=lambda o: o['proc']); out.append(f"- Najwyżej oprocentowane ({n}): **{o['bank']}**, {o['nazwa']}: {o['proc']} %")
    for k, n in (('hipoteczne', 'hipoteka'), ('gotowkowe', 'kredyt gotówkowy'), ('konsolidacyjne', 'kredyt konsolidacyjny')):
        L = [o for o in d['oferty'].get(k, []) if akt(o) and o.get('rrso') is not None]
        if L:
            o = min(L, key=lambda o: o['rrso']); out.append(f"- Najniższe RRSO ({n}): **{o['bank']}**, {o['nazwa']}: {o['rrso']} %")
    return out


def main():
    page = sys.argv[1]
    teraz = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Warsaw')).date()
    data = teraz.strftime('%d.%m.%Y')
    pelna = os.environ.get('PELNA', '').lower() == 'true' or (teraz.weekday() == 1 and teraz.day <= 7)
    przed = dane(page)

    r = subprocess.run([sys.executable, os.path.join(TU, 'sprawdz_zmiany.py'), page], capture_output=True, text=True)
    print('Sprawdzono strony banków.', flush=True)
    if r.returncode:
        print(r.stderr); raise SystemExit('Błąd: sprawdz_zmiany.py')
    spr = json.loads(r.stdout)
    wszystkie = sorted({o['bank'] for k in KINDS for o in przed['oferty'].get(k, [])} | ({OBL} if OBL in (przed.get('zrodla') or {}) else set()))
    banki = wszystkie if (pelna or spr.get('pierwszy_raz')) else spr['zmienione']
    if os.environ.get('BANKI'):  # ręczny wybór banków, np. BANKI="PKO BP,Pekao"
        banki = [b.strip() for b in os.environ['BANKI'].split(',') if b.strip()]
    # najpierw banki z najstarszymi danymi: gdy zabraknie czasu, pominięte zostaną te świeższe
    def wiek(b):
        dd = [datetime.datetime.strptime(o['pobrano'], '%d.%m.%Y').date() for k in KINDS for o in przed['oferty'].get(k, [])
              if o['bank'] == b and o.get('pobrano')]
        return min(dd) if dd else datetime.date.min
    banki = sorted(banki, key=lambda b: (wiek(b), b))
    print('Pełna aktualizacja' if pelna else 'Aktualizacja zmian', '| banki do pobrania:', banki, flush=True)

    uwagi = []
    if banki:
        wynik = os.path.join(os.path.dirname(os.path.abspath(page)), 'pobrane.json')
        py(os.path.join(TU, 'pobierz_oferty.py'), page, wynik, ','.join(banki))
        pobrane = json.load(open(wynik, encoding='utf-8'))
        uwagi = pobrane.get('uwagi', [])
        nowe_banki = {o['bank'] for k in KINDS for o in pobrane[k]}
        if nowe_banki:
            py(os.path.join(TU, 'scal_oferty.py'), page, data, wynik)
        os.remove(wynik)
    py(os.path.join(TU, 'sprawdz_zmiany.py'), page, '--zapisz', data)

    po = dane(page)
    # zmiany tylko z tego uruchomienia: porównanie danych przed i po, dla pobranych banków
    klucz = lambda o: (o['bank'], o.get('nazwa'), o.get('okres_mies'))
    pole = {k: ('proc' if k in ('lokaty', 'konta', 'obligacje') else 'rrso') for k in KINDS}
    nazwa_pola = {'proc': 'oprocentowanie', 'rrso': 'RRSO'}
    zmiany, znikniete = [], []
    for k in KINDS:
        f = pole[k]
        stare = {klucz(o): o for o in przed['oferty'].get(k, []) if o['bank'] in banki}
        nowe = {klucz(o): o for o in po['oferty'].get(k, []) if o['bank'] in banki}
        for kl, o in nowe.items():
            p = stare.get(kl)
            if p is None:
                zmiany.append(f"- nowa: {o['bank']}, {o.get('nazwa')} ({o.get(f)} %)")
            elif o.get(f) is not None and p.get(f) is not None and o[f] != p[f]:
                r = round(o[f] - p[f], 2)
                zmiany.append(f"- {o['bank']}, {o.get('nazwa')}: {nazwa_pola[f]} {p[f]} → {o[f]} % ({'+' if r > 0 else ''}{r} pp)")
        znikniete += [f"- zniknęła: {kl[0]}, {kl[1]}" for kl in stare if kl not in nowe]
    md = [f'## Aktualizacja ofert z {data}', '',
          f"**Tryb:** {'ręczny wybór banków' if os.environ.get('BANKI') else 'pełna (wszystkie banki)' if pelna else 'tylko banki ze zmianami'}",
          f"**Sprawdzono strony:** {len(spr['zmienione']) + len(spr['bez_zmian'])} banków. **Pobrano na nowo:** {', '.join(banki) or 'żaden'}.",
          f"**Strony niedostępne:** {', '.join(spr['bledy']) or 'brak'}.", '', '### Najlepsze oferty', *najlepsze(po), '',
          '### Zmiany', *(zmiany[:60] or ['- brak zmian stawek']), *znikniete[:40], '']
    if uwagi:
        md += ['### Uwagi z pobierania (m.in. odrzucone liczby)', *[f'- {u}' for u in uwagi[:60]], '']
    md += ['Sprawdź zmiany i zatwierdź (Merge), żeby trafiły na stronę.']
    sys.path.insert(0, TU)
    import zmiany  # historia tygodni do strony „Zmiany w ofertach” (historia.json)
    zmiany.zapisz(os.path.dirname(os.path.abspath(page)), data, zmiany.porownaj(przed, po, set(banki)), po)
    py(os.path.join(TU, 'rankingi.py'), page)  # podstrony z rankingami + sitemap.xml
    if os.environ.get('GITHUB_OUTPUT'):  # dla GitHub Actions: czy zmieniły się oferty (inaczej zapis bez propozycji zmian)
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
            f.write(f"oferty_zmienione={'tak' if (zmiany or znikniete) else 'nie'}\n")
    open('podsumowanie.md', 'w', encoding='utf-8').write('\n'.join(md))
    print('\n'.join(md))


if __name__ == '__main__':
    main()

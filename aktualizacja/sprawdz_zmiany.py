#!/usr/bin/env python3
"""Tanie wykrywanie zmian w ofertach banków, bez AI.

Dla każdego banku pobiera strony, z których pochodzą jego oferty (pola "url" i "zrodla"),
wyciąga z nich wszystkie stawki procentowe (np. "6,20 %", "7.93%") i liczy z nich podpis.
Jeśli podpis różni się od zapisanego przy poprzedniej aktualizacji, bank trafia na listę
"zmienione" i tylko jego oferty trzeba pobrać ponownie.

Użycie:
  python3 sprawdz_zmiany.py STRONA.html              -> wypisuje JSON {"zmienione":[...], "bez_zmian":[...], "bledy":{...}}
  python3 sprawdz_zmiany.py STRONA.html --baza        -> zapisuje wzorcowe podpisy dla obecnych danych (pierwsze uruchomienie)
  python3 sprawdz_zmiany.py STRONA.html --zapisz DATA -> zapisuje nowe podpisy; bankom bez zmian ustawia "pobrano"=DATA
                                                         (podpis banku ze zmianą zapisuje tylko, gdy jego oferty
                                                         mają już "pobrano"=DATA, czyli zostały pobrane na nowo)
DATA w formacie DD.MM.RRRR.
"""
import hashlib, json, re, subprocess, sys, tempfile, os, urllib.parse

MARK = '<script id="dane-ofert" type="application/json">'
KINDS = ['lokaty', 'konta', 'obligacje', 'hipoteczne', 'gotowkowe', 'konsolidacyjne']
BEZ_BANKU = {'Skarb Państwa'}  # źródła sprawdzane, choć nie są bankiem z ofertami (obligacje skarbowe)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
PCT = re.compile(r'(\d{1,2}[,.]\d{1,3})\s*(?:%|&#37;|proc)')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scal_oferty import robots_ok  # ta sama kontrola robots.txt co przy scalaniu


def wczytaj(page):
    html = open(page, encoding='utf-8').read()
    a = html.index(MARK) + len(MARK); b = html.index('</script>', a)
    return html, a, b, json.loads(html[a:b].replace('<\\/', '</'))


def tekst(url):
    """Treść strony jako tekst (PDF przez pdftotext). None przy błędzie."""
    with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f:
        path = f.name
    try:
        r = subprocess.run(['curl', '-s', '-L', '-m', '40', '-A', UA, '-o', path, '-w', '%{http_code} %{content_type}', url],
                           capture_output=True, text=True)
        code, _, ctype = r.stdout.partition(' ')
        if code in ('404', '410'):
            return ''  # strony nie ma: liczy się jako pusta, a nie jako awaria
        if not code.startswith('2'):
            return None
        raw = open(path, 'rb').read()
        if 'pdf' in ctype or raw[:4] == b'%PDF':
            out = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, text=True)
            return out.stdout
        return raw.decode('utf-8', 'replace')
    finally:
        os.unlink(path)


def podpisy(d):
    urls = {}
    for k in KINDS:
        for o in d['oferty'].get(k, []):
            if o.get('url'):
                urls.setdefault(o['bank'], set()).add(o['url'])
    for bank, lst in (d.get('zrodla') or {}).items():
        if bank in urls or bank in BEZ_BANKU:
            urls.setdefault(bank, set()).update(u for u in lst if isinstance(u, str) and u.startswith('http'))
    wynik, bledy = {}, {}
    for bank, lst in sorted(urls.items()):
        stawki, ok = set(), 0
        for u in sorted(lst):
            if not robots_ok(u):
                continue
            t = tekst(u)
            if t is None:
                bledy.setdefault(bank, []).append(u)
                continue
            ok += 1
            stawki.update(x.replace('.', ',') for x in PCT.findall(t))
        if ok and bank not in bledy:  # podpis tylko z kompletu stron, inaczej fałszywe alarmy
            wynik[bank] = hashlib.sha256('|'.join(sorted(stawki)).encode()).hexdigest()[:16]
    return wynik, bledy


def main():
    page = sys.argv[1]
    if '--baza' in sys.argv:  # pierwszy, wzorcowy podpis dla obecnych danych
        html, a, b, d = wczytaj(page)
        nowe, bledy = podpisy(d)
        d['podpisy'] = nowe
        open(page, 'w', encoding='utf-8').write(html[:a] + json.dumps(d, ensure_ascii=False).replace('</', '<\\/') + html[b:])
        print(json.dumps({'zapisano': sorted(nowe), 'bez_podpisu': bledy}, ensure_ascii=False))
        return
    zapisz = '--zapisz' in sys.argv
    data = sys.argv[sys.argv.index('--zapisz') + 1] if zapisz else None
    html, a, b, d = wczytaj(page)
    stare = d.get('podpisy') or {}
    nowe, bledy = podpisy(d)
    zmienione = sorted(bk for bk in nowe if stare.get(bk) != nowe[bk])
    bez_zmian = sorted(bk for bk in nowe if stare.get(bk) == nowe[bk])
    if not zapisz:
        print(json.dumps({'zmienione': zmienione, 'bez_zmian': bez_zmian, 'bledy': bledy,
                          'pierwszy_raz': not stare}, ensure_ascii=False, indent=1))
        return
    zapisane = dict(stare)
    for bk, sig in nowe.items():
        oferty = [o for k in KINDS for o in d['oferty'].get(k, []) if o['bank'] == bk]
        if stare.get(bk) == sig:            # bez zmian: dane nadal aktualne
            for o in oferty:
                o['pobrano'] = data
            zapisane[bk] = sig
        elif oferty and all(o.get('pobrano') == data for o in oferty):   # pobrane na nowo dzisiaj
            zapisane[bk] = sig
    d['podpisy'] = zapisane
    if d.get('stan') != data:
        d['poprzedni_stan'] = d.get('stan')
        d['stan'] = data
    stare_b = sorted({o['bank'] for k in KINDS for o in d['oferty'].get(k, []) if o.get('pobrano') not in (None, data)})
    banki = sorted({o['bank'] for k in KINDS for o in d['oferty'].get(k, [])})
    note = f"Źródło: oficjalne strony banków ({', '.join(banki)}), sprawdzone {data}."
    if stare_b:
        note += f" Bez aktualnych danych (pokazane dane z wcześniejszego pobrania): {', '.join(stare_b)}."
    note += " Pominięto lokaty połączone z funduszem inwestycyjnym, bo część pieniędzy idzie wtedy na inwestycję, a nie na lokatę."
    d['oferty']['uwagi_widoczne'] = [note]
    out = json.dumps(d, ensure_ascii=False).replace('</', '<\\/')
    open(page, 'w', encoding='utf-8').write(html[:a] + out + html[b:])
    print(json.dumps({'zapisano_podpisy': len(zapisane), 'potwierdzone_bez_zmian': [bk for bk in nowe if stare.get(bk) == nowe[bk]],
                      'nadal_nieaktualne': stare_b}, ensure_ascii=False))


if __name__ == '__main__':
    main()

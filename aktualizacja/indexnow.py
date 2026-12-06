"""Zgłasza adresy z sitemap.xml do Binga (i innych wyszukiwarek obsługujących IndexNow).

Użycie: python3 aktualizacja/indexnow.py
Bez konta: wyszukiwarka sprawdza, czy na stronie leży plik <klucz>.txt z tym samym kluczem.
Google nie obsługuje IndexNow, tam mapę strony zgłasza się raz w Google Search Console.
"""
import json, os, re, sys, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    klucze = [f[:-4] for f in os.listdir(ROOT) if re.fullmatch(r'[0-9a-f]{32}\.txt', f)]
    if not klucze:
        print('IndexNow: brak pliku z kluczem, pomijam.'); return
    try:
        mapa = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read()
    except OSError:
        print('IndexNow: brak sitemap.xml, pomijam.'); return
    adresy = re.findall(r'<loc>([^<]+)</loc>', mapa)
    if not adresy:
        print('IndexNow: pusta mapa strony.'); return
    baza = adresy[0].rstrip('/') + '/'  # pierwszy adres w mapie to strona główna serwisu
    host = re.match(r'https://([^/]+)', baza).group(1)
    klucz = klucze[0]
    body = {'host': host, 'key': klucz, 'keyLocation': f'{baza}{klucz}.txt', 'urlList': adresy[:10000]}
    req = urllib.request.Request('https://api.indexnow.org/indexnow', data=json.dumps(body).encode(), method='POST',
                                 headers={'Content-Type': 'application/json; charset=utf-8'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f'IndexNow: zgłoszono {len(adresy)} adresów ({host}), odpowiedź {r.status}.')
    except urllib.error.HTTPError as ex:
        print(f'IndexNow: odpowiedź {ex.code}. 403 = wyszukiwarka nie znalazła pliku z kluczem na stronie (wgraj go i spróbuj ponownie).')
    except urllib.error.URLError as ex:
        print(f'IndexNow: brak połączenia ({ex.reason}).')


if __name__ == '__main__':
    main()

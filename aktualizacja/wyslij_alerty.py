"""Wysyła alerty e-mail o nowych lub wyższych stawkach (lokaty, konta oszczędnościowe, obligacje) przez Brevo.

Użycie: python3 wyslij_alerty.py POPRZEDNI_index.html NOWY_index.html

Porównuje dane ofert z poprzedniej i nowej wersji strony. Do każdej osoby z listy w Brevo wysyła jeden e-mail
tylko wtedy, gdy pojawiło się coś powyżej jej progu. Atrybuty kontaktu w Brevo:
  PROG_LOKATA  – próg oprocentowania lokaty w % (np. 6); puste = bez alertów o lokatach
  PROG_KONTO   – próg oprocentowania konta oszczędnościowego w %; puste = bez alertów o kontach
  OBLIGACJE    – tak/nie: zmiana oprocentowania obligacji skarbowych
Bez klucza BREVO_API_KEY albo bez konfiguracji w alerty.txt nic nie wysyła (tylko wypisuje podsumowanie).
"""
import datetime, html, json, os, sys, urllib.request, urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prawne  # noqa: E402

API = 'https://api.brevo.com/v3'
LIMIT_DZIENNY = 280  # darmowy plan Brevo: 300 e-maili dziennie, zostawiamy zapas
_CNAME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'CNAME')
_DOMENA = open(_CNAME, encoding='utf-8').read().strip() if os.path.exists(_CNAME) else ''
SITE = (os.environ.get('SITE_URL') or (f'https://{_DOMENA}/' if _DOMENA else 'https://bartoszrozanski-collab.github.io/kapital/')).rstrip('/') + '/'
MARK = 'id="dane-ofert" type="application/json">'
DZIS = datetime.date.today().isoformat()
e = lambda s: html.escape(str(s if s is not None else ''), quote=True)


def dane(path):
    try:
        h = open(path, encoding='utf-8').read()
        a = h.index(MARK) + len(MARK)
        return json.loads(h[a:h.index('</script>', a)].replace('<\\/', '</'))
    except (OSError, ValueError):
        return None


def aktywna(o):
    return not (o.get('koniec') and o['koniec'] < DZIS) and 'fundusz' not in (o.get('nazwa') or '').lower()


def nowosci(stare, nowe):
    """Oferty nowe albo z wyższym oprocentowaniem niż w poprzedniej wersji."""
    wynik = {}
    for kind in ('lokaty', 'konta'):
        klucz = lambda o: (o.get('bank'), o.get('nazwa'), o.get('okres_mies'))
        poprz = {klucz(o): o.get('proc') for o in stare['oferty'].get(kind, [])}
        wynik[kind] = sorted([o for o in nowe['oferty'].get(kind, []) if aktywna(o) and o.get('proc') is not None
                              and (klucz(o) not in poprz or (poprz[klucz(o)] or 0) < o['proc'] - 0.001)],
                             key=lambda o: -o['proc'])
    poprz = {o.get('symbol'): o.get('proc') for o in stare['oferty'].get('obligacje', [])}
    wynik['obligacje'] = [o for o in nowe['oferty'].get('obligacje', []) if aktywna(o) and o.get('proc') is not None
                          and o.get('symbol') in poprz and abs((poprz[o['symbol']] or 0) - o['proc']) > 0.001]
    return wynik


def liczba(v):
    try:
        return float(str(v).replace(',', '.').replace('%', '').strip())
    except (TypeError, ValueError):
        return None


def tak(v):
    return str(v).strip().lower() in ('true', '1', 'tak', 'yes')


def dla_osoby(attr, nw):
    pl, pk = liczba(attr.get('PROG_LOKATA')), liczba(attr.get('PROG_KONTO'))
    return {'lokaty': [o for o in nw['lokaty'] if pl is not None and o['proc'] >= pl][:5],
            'konta': [o for o in nw['konta'] if pk is not None and o['proc'] >= pk][:5],
            'obligacje': nw['obligacje'] if tak(attr.get('OBLIGACJE')) else []}


def pct(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.').replace('.', ',') + '%'


def tresc(wyb, konf, op, stan):
    sekcje = []
    tyt = {'lokaty': ('Lokaty', 'najlepsze-lokaty'), 'konta': ('Konta oszczędnościowe', 'najlepsze-konta-oszczednosciowe'),
           'obligacje': ('Obligacje skarbowe – zmiana oprocentowania', 'obligacje-skarbowe')}
    for kind, L in wyb.items():
        if not L:
            continue
        li = ''.join(f'<li><b>{pct(o["proc"])}</b> – {e(o["bank"])}, {e(o.get("nazwa"))}'
                     + (f' ({e(o["okres_mies"])} mies.)' if kind == 'lokaty' and o.get('okres_mies') and 'mies' not in (o.get('nazwa') or '') else '')
                     + (f'<br><small>{e((o.get("warunki") or "")[:160])}</small>' if o.get('warunki') else '')
                     + (f'<br><a href="{e(o["url"])}">strona {"emitenta" if kind == "obligacje" else "banku"}</a>' if o.get('url') else '') + '</li>'
                     for o in L)
        sekcje.append(f'<h3>{tyt[kind][0]}</h3><ul>{li}</ul><p><a href="{SITE}{tyt[kind][1]}/">Pełny ranking</a></p>')
    wypis = (f'<a href="{e(konf["wypisanie"])}">wypisz się z alertów</a>' if konf.get('wypisanie')
             else f'napisz na {e(op.get("email") or "adres podany na stronie")}, aby wypisać się z alertów')
    return (f'<div style="font-family:Arial,sans-serif;max-width:600px;color:#12235a">'
            f'<p>Dzień dobry,</p><p>w serwisie <b>kapitał</b> pojawiły się oferty powyżej Twojego progu (dane z dnia {e(stan)}):</p>'
            + ''.join(sekcje) +
            '<p style="font-size:12px;color:#555">Dane pochodzą z oficjalnych stron banków i Ministerstwa Finansów. To informacja, a nie porada ani oferta: '
            'przed decyzją sprawdź warunki na stronie banku.</p>'
            f'<p style="font-size:12px;color:#555">Otrzymujesz tę wiadomość, bo zapisałeś(-aś) się na alerty w serwisie kapitał ({SITE}). '
            f'Jeśli nie chcesz ich dostawać, {wypis}.</p></div>')


def brevo(metoda, sciezka, klucz, body=None):
    req = urllib.request.Request(API + sciezka, method=metoda, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'api-key': klucz, 'accept': 'application/json', 'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read()
        return json.loads(t) if t else {}


def kontakty(klucz, lista):
    out, off = [], 0
    while True:
        d = brevo('GET', f'/contacts/lists/{lista}/contacts?limit=500&offset={off}', klucz)
        c = d.get('contacts') or []
        out += c
        if len(c) < 500:
            return out
        off += 500


def main():
    stare, nowe = dane(sys.argv[1]), dane(sys.argv[2])
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    konf, op = prawne.wczytaj_alerty(root), prawne.wczytaj_operatora(root)
    if not stare or not nowe:
        print('Alerty: brak poprzednich danych do porównania, nic nie wysyłam.'); return
    nw = nowosci(stare, nowe)
    print('Alerty: nowe lub wyższe stawki –', {k: len(v) for k, v in nw.items()})
    if not any(nw.values()):
        print('Alerty: brak zmian do zgłoszenia.'); return
    klucz = os.environ.get('BREVO_API_KEY')
    if not (konf['formularz'] and konf['lista'].isdigit() and konf['nadawca'] and klucz):
        print('Alerty: wyłączone (uzupełnij alerty.txt i sekret BREVO_API_KEY). Nic nie wysłano.'); return
    try:
        osoby = kontakty(klucz, konf['lista'])
    except urllib.error.HTTPError as ex:
        print(f'Alerty: Brevo odrzuciło zapytanie o kontakty ({ex.code}). Sprawdź klucz i numer listy.'); sys.exit(1)
    wyslane = bledy = 0
    for c in osoby:
        if c.get('emailBlacklisted') or int(konf['lista']) in (c.get('listUnsubscribed') or []):
            continue
        wyb = dla_osoby(c.get('attributes') or {}, nw)
        if not any(wyb.values()):
            continue
        if wyslane >= LIMIT_DZIENNY:
            print(f'Alerty: osiągnięto dzienny limit {LIMIT_DZIENNY}, reszta pominięta.'); break
        najw = max((o['proc'] for L in wyb.values() for o in L), default=None)
        try:
            brevo('POST', '/smtp/email', klucz, {
                'sender': {'name': 'kapitał – alerty', 'email': konf['nadawca']},
                'to': [{'email': c['email']}],
                'subject': f'Nowe stawki do {pct(najw)} – alert kapitał' if najw else 'Alert kapitał',
                'htmlContent': tresc(wyb, konf, op, nowe.get('stan'))})
            wyslane += 1
        except urllib.error.HTTPError as ex:
            bledy += 1
            print(f'Alerty: błąd wysyłki ({ex.code}).')
    print(f'Alerty: wysłano {wyslane}, błędów {bledy}, osób na liście {len(osoby)}.')


if __name__ == '__main__':
    main()

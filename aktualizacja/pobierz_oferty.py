#!/usr/bin/env python3
"""Pobiera oferty wybranych banków z ich oficjalnych stron i odczytuje je darmowym modelem językowym.

Użycie:
  python3 pobierz_oferty.py STRONA.html WYNIK.json "PKO BP,Pekao,mBank"

Model wywoływany jest przez interfejs zgodny z OpenAI (działa m.in. z Google Gemini, Groq, OpenRouter).
Zmienne środowiskowe:
  LLM_API_KEY   klucz API (w GitHub: sekret repozytorium)                          [wymagany]
  LLM_BASE_URL  adres API, domyślnie Google Gemini (interfejs zgodny z OpenAI)
  LLM_MODEL     nazwa modelu, domyślnie gemini-3.8-flash
  LLM_PAUSE     przerwa między zapytaniami w sekundach (darmowe limity), domyślnie 6
  LLM_MOCK=1    tryb testowy bez modelu: zwraca poprzednie dane (do sprawdzania kontroli liczb)

Zabezpieczenie przed zmyślaniem: każda liczba zwrócona przez model musi dosłownie występować
w tekście pobranej strony. Oferta bez potwierdzonego oprocentowania (lokaty) albo RRSO (kredyty)
jest odrzucana; niepotwierdzone pola dodatkowe są zerowane (null).
"""
import datetime, functools, html as htmlmod, json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scal_oferty import robots_ok  # noqa: E402

print = functools.partial(print, flush=True)  # postęp widoczny na żywo w GitHub Actions

MARK = '<script id="dane-ofert" type="application/json">'
KINDS = ['lokaty', 'konta', 'obligacje', 'hipoteczne', 'gotowkowe', 'konsolidacyjne']
OBL = 'Skarb Państwa'  # obligacje skarbowe: źródłem jest serwis Ministerstwa Finansów
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
BASE = os.environ.get('LLM_BASE_URL') or 'https://generativelanguage.googleapis.com/v1beta/openai/'
MODEL = os.environ.get('LLM_MODEL') or 'gemini-3.8-flash'
PAUSE = float(os.environ.get('LLM_PAUSE') or 6)
MOCK = os.environ.get('LLM_MOCK') == '1'
MAXCH = 60000
BUDZET = float(os.environ.get('LLM_BUDZET_MIN') or 45) * 60  # po tylu minutach kończy i zapisuje to, co ma
START = time.time()

POLA = {
    'lokaty': ['bank', 'nazwa', 'proc', 'okres_mies', 'min', 'max', 'warunki', 'kapitalizacja', 'url'],
    'hipoteczne': ['bank', 'nazwa', 'kwota', 'okres_mies', 'proc', 'rodzaj', 'marza', 'prowizja', 'rrso', 'do_zaplaty',
                   'data_przykladu', 'warunki', 'url'],
    'gotowkowe': ['bank', 'nazwa', 'kwota', 'okres_mies', 'proc', 'prowizja', 'rrso', 'do_zaplaty', 'warunki', 'url'],
    'konsolidacyjne': ['bank', 'nazwa', 'kwota', 'okres_mies', 'proc', 'prowizja', 'rrso', 'do_zaplaty', 'warunki', 'url'],
    'konta': ['bank', 'nazwa', 'proc', 'min', 'max', 'okres_promocji_mies', 'proc_po', 'warunki', 'kapitalizacja', 'url'],
    'obligacje': ['bank', 'nazwa', 'symbol', 'seria', 'okres_mies', 'proc', 'marza', 'oprocentowanie_dalej', 'odsetki', 'oplata',
                  'warunki', 'url'],
}
WYMAGANE = {'lokaty': ['proc'], 'hipoteczne': ['rrso'], 'gotowkowe': ['rrso'], 'konsolidacyjne': ['rrso'], 'konta': ['proc'],
            'obligacje': ['proc']}
SPRAWDZANE = {'lokaty': ['proc', 'min', 'max'], 'hipoteczne': ['proc', 'rrso', 'marza', 'prowizja', 'kwota', 'do_zaplaty'],
              'gotowkowe': ['proc', 'rrso', 'prowizja', 'kwota', 'do_zaplaty'],
              'konsolidacyjne': ['proc', 'rrso', 'prowizja', 'kwota', 'do_zaplaty'],
              'konta': ['proc', 'min', 'max', 'proc_po'], 'obligacje': ['proc', 'marza', 'oplata']}
POLE = {k: ('proc' if k in ('lokaty', 'konta', 'obligacje') else 'rrso') for k in KINDS}  # główna stawka oferty


def wczytaj(page):
    h = open(page, encoding='utf-8').read()
    a = h.index(MARK) + len(MARK)
    return json.loads(h[a:h.index('</script>', a)].replace('<\\/', '</'))


def tekst_strony(url):
    """Tekst strony (HTML bez znaczników, PDF przez pdftotext). None przy błędzie."""
    fd, path = tempfile.mkstemp(suffix='.bin'); os.close(fd)
    try:
        r = subprocess.run(['curl', '-s', '-L', '-m', '40', '-A', UA, '-o', path, '-w', '%{http_code} %{content_type}', url],
                           capture_output=True, text=True)
        code, _, ctype = r.stdout.partition(' ')
        if code in ('404', '410'):
            return ''  # strony nie ma (produkt wycofany albo zmiana adresu): to nie awaria banku
        if not code.startswith('2'):
            return None
        raw = open(path, 'rb').read()
        if 'pdf' in ctype or raw[:4] == b'%PDF':
            return subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, text=True).stdout
        t = raw.decode('utf-8', 'replace')
        t = re.sub(r'(?is)<style.*?</style>', ' ', t)
        t = re.sub(r'(?is)<(script)[^>]*>', ' ', t)  # treść skryptów zostaje: część banków trzyma tam dane ofert
        t = re.sub(r'(?s)<[^>]+>', ' ', t)
        t = htmlmod.unescape(t)
        return re.sub(r'\s+', ' ', t)
    finally:
        os.unlink(path)


def warianty(v):
    """Zapisy liczby, jakie mogą wystąpić na stronie banku (6,2 / 6,20 / 6.20 / 20 000 / 20000)."""
    out = set()
    if v is None:
        return out
    f = float(v)
    if abs(f - round(f)) < 1e-9:
        n = int(round(f))
        out |= {str(n), f'{n:,}'.replace(',', ' '), f'{n:,}'.replace(',', ' '), f'{n:,}'.replace(',', '.'),
                f'{n:,}'.replace(',', ' ')}
        out |= {f'{n},00', f'{n}.00'}
    for d in (1, 2, 3, 4):
        s = f'{f:.{d}f}'
        if float(s) == round(f, d) and abs(float(s) - f) < 1e-9:
            out |= {s, s.replace('.', ',')}
            ip, _, fp = s.partition('.')
            if len(ip) > 3:
                g = f'{int(ip):,}'
                for sep in (' ', ' ', '.', ' '):
                    out.add(g.replace(',', sep) + ',' + fp)
    return out


def jest_w_tekscie(v, tekst):
    for w in warianty(v):
        if re.search(r'(?<![\d,.])' + re.escape(w) + r'(?![\d])', tekst):
            return True
    return False


class BladModelu(Exception):
    """Trwały błąd interfejsu modelu (zły klucz, zła nazwa modelu): nie ma sensu ponawiać."""


def zapytaj_model(prompt):
    if MOCK:
        return None
    key = os.environ.get('LLM_API_KEY')
    if not key:
        raise BladModelu('Brak sekretu LLM_API_KEY. Dodaj go w Ustawienia -> Sekrety i zmienne -> Actions.')
    body = json.dumps({'model': MODEL, 'temperature': 0, 'response_format': {'type': 'json_object'},
                       'messages': [{'role': 'system', 'content': 'Jesteś dokładnym ekstraktorem danych. Odpowiadasz wyłącznie poprawnym JSON.'},
                                    {'role': 'user', 'content': prompt}]}).encode()
    for proba in range(4):
        req = urllib.request.Request(BASE.rstrip('/') + '/chat/completions', data=body,
                                     headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                odp = json.load(r)
            tresc = odp['choices'][0]['message']['content'] or ''
            m = re.search(r'\{.*\}', tresc, re.S)
            return json.loads(m.group(0)) if m else None
        except urllib.error.HTTPError as e:
            info = e.read()[:400].decode('utf-8', 'replace')
            if e.code == 429 and re.search(r'per ?day|PerDay|daily', info, re.I):
                raise BladModelu('Wyczerpany dzienny darmowy limit zapytań modelu. Spróbuj jutro albo zmień model (zmienna LLM_MODEL).')
            if e.code in (429, 500, 502, 503, 504):  # limit darmowego planu albo chwilowy błąd: odczekaj
                czekaj = 15 * (proba + 1)
                print(f'    API {e.code}, czekam {czekaj} s (próba {proba + 1}/4)')
                time.sleep(czekaj); continue
            if e.code in (401, 403, 404) or (e.code == 400 and 'api key' in info.lower().replace('_', ' ')):
                raise BladModelu(f'API odrzuciło zapytanie (kod {e.code}, model {MODEL}): {info}')
            print('    błąd API', e.code, info); return None
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as e:
            print('    model zwrócił niepoprawny JSON:', e); return None
        except Exception as e:  # noqa: BLE001
            print('    błąd połączenia:', e); time.sleep(10)
    print('    pominięto stronę: limit zapytań nie minął')
    return None


def prompt_obligacje(url, tekst, poprzednie):
    return f"""Poniżej jest tekst oficjalnego serwisu obligacji skarbowych Ministerstwa Finansów ({url}), pobranego dziś.
Odczytaj obligacje oszczędnościowe Skarbu Państwa w aktualnej sprzedaży i zwróć JSON:
{{"obligacje":[{{"nazwa","symbol","seria","okres_mies","proc","marza","oprocentowanie_dalej","odsetki","oplata","warunki"}}]}}
Zasady:
- Tylko to, co jest w tym tekście. Nie zgaduj i nie uzupełniaj z pamięci. Brak wartości = null.
- "nazwa": np. "Obligacje 10-letnie EDO"; "symbol": np. "EDO"; "seria": np. "EDO1236".
- "okres_mies": czas do wykupu w miesiącach (3, 12, 24, 36, 48, 72, 120, 144).
- "proc": oprocentowanie w pierwszym okresie odsetkowym, w procentach (np. 5.6).
- "marza": marża w kolejnych okresach (np. 2.0 przy „inflacja + 2,00%”), null jeśli nie ma.
- "oprocentowanie_dalej": krótko, jak liczone jest oprocentowanie w kolejnych okresach (np. „inflacja + 2,00 pp”, „stopa referencyjna NBP”, „stałe”).
- "odsetki": krótko, np. „wypłacane co miesiąc”, „wypłacane co rok”, „kapitalizowane co rok, wypłata przy wykupie”, „wypłata przy wykupie”.
- "oplata": opłata za przedterminowy wykup w złotych za jedną obligację (np. 2.0), null jeśli brak.
- "warunki": kto może kupić (np. tylko beneficjenci programu Rodzina 800+) i okres sprzedaży.
- Jeśli obligacja jest taka sama jak poprzednio, użyj tej samej nazwy. Poprzednie dane:
{json.dumps(poprzednie, ensure_ascii=False)[:4000]}

TEKST STRONY:
{tekst[:MAXCH]}"""


def prompt_dla(bank, url, tekst, poprzednie):
    if bank == OBL:
        return prompt_obligacje(url, tekst, poprzednie.get('obligacje', []))
    poprzednie = {k: v for k, v in poprzednie.items() if k != 'obligacje'}
    return f"""Poniżej jest tekst oficjalnej strony banku {bank} ({url}), pobranej dziś.
Odczytaj z niego aktualne oferty dla klientów indywidualnych w PLN i zwróć JSON:
{{"lokaty":[{{"nazwa","proc","okres_mies","min","max","warunki","kapitalizacja"}}],
 "konta":[{{"nazwa","proc","min","max","okres_promocji_mies","proc_po","warunki","kapitalizacja"}}],
 "hipoteczne":[{{"nazwa","kwota","okres_mies","proc","rodzaj","marza","prowizja","rrso","do_zaplaty","data_przykladu","warunki"}}],
 "gotowkowe":[{{"nazwa","kwota","okres_mies","proc","prowizja","rrso","do_zaplaty","warunki"}}],
 "konsolidacyjne":[{{"nazwa","kwota","okres_mies","proc","prowizja","rrso","do_zaplaty","warunki"}}]}}
Zasady:
- Tylko to, co jest na tej stronie. Nie zgaduj i nie uzupełniaj z pamięci. Brak wartości = null.
- Liczby jako liczby: proc, rrso, marza, prowizja w procentach (np. 6.2), kwoty w złotych, okres w miesiącach.
- Przy kredytach podawaj przykład reprezentatywny ze strony.
- Pomijaj lokaty połączone z funduszem inwestycyjnym i lokaty walutowe.
- "konta" to konta (rachunki) oszczędnościowe w PLN: "proc" = najwyższe oprocentowanie dostępne na koncie (np. promocyjne),
  "max" = limit kwoty, do którego obowiązuje, "okres_promocji_mies" = przez ile miesięcy obowiązuje (null, jeśli bezterminowo),
  "proc_po" = oprocentowanie standardowe (po promocji albo ponad limit). Pomijaj konta walutowe, IKE/IKZE i konta firmowe.
- Kredyty i pożyczki gotówkowe na spłatę innych zobowiązań (konsolidacyjne) wpisuj do "konsolidacyjne", nie do "gotowkowe".
  Konsolidację zabezpieczoną hipoteką pomijaj.
- "warunki": krótko po polsku dla klienta, z datą końca promocji w formie „do DD.MM.RRRR”, jeśli jest.
- Każdy okres lokaty (np. 1, 3, 6, 12 mies.) to OSOBNA pozycja z własnym "okres_mies" i "proc", a okres dopisz w nazwie,
  np. "Lokata Internetowa (3 mies.)". Nie łącz tabeli stawek w jedną pozycję.
- WYJĄTEK: lokata progresywna (jedna lokata, której oprocentowanie rośnie w kolejnych miesiącach) to JEDNA pozycja:
  "okres_mies" = cały okres lokaty, "proc" = średnie oprocentowanie w skali roku podane przez bank, a w "warunki" wpisz
  „progresywna, średnio X%” i stawki w kolejnych miesiącach. Jeśli bank nie podaje średniego oprocentowania, pomiń tę lokatę.
- Jeśli stawka zależy od kwoty, podaj jedną pozycję na okres: najwyższą stawkę, a próg kwoty wpisz w "min" i w "warunki".
- Pomijaj lokaty z symbolicznym oprocentowaniem (poniżej 0,1%) i produkty wycofane ze sprzedaży.
- Nazwy przepisuj dokładnie, poprawną polszczyzną (bez literówek i obcych znaków).
- Jeśli oferta jest taka sama jak poprzednio, użyj DOKŁADNIE tej samej nazwy co w poprzednich danych. Poprzednie dane z tej strony (dla porównania):
{json.dumps(poprzednie, ensure_ascii=False)[:6000]}

TEKST STRONY:
{tekst[:MAXCH]}"""


def nazwa_z_okresem(nazwa, m):
    """Dopisuje okres do nazwy lokaty, żeby pozycje z jednej tabeli dało się rozróżnić."""
    nazwa = (nazwa or 'Lokata').strip()
    if not m or re.search(r'\d+\s*(mies|m-c|mc|dni|dzie|rok|lat|tyg)', nazwa, re.I):
        return nazwa
    m = round(float(m))
    return f'{nazwa} ({m // 12 if m % 12 == 0 and m >= 12 else m} {("rok" if m == 12 else "lata" if m in (24, 36, 48) else "lat") if m % 12 == 0 and m >= 12 else "mies."})'


def nazwa_bez_okresu(n, bank=''):
    """Nazwa bez okresu i waluty, ale z pozostałymi dopiskami (np. kanał, wariant), do wykrywania sprzecznych stawek."""
    n = re.sub(r'\((?:[^)]*\d+\s*(?:mies|m-c|mc|dni|dzie|lat|rok|tyg)[^)]*)\)', ' ', (n or '').lower())
    n = re.sub(r'\b(pln|zł|zl)\b', ' ', n)
    n = re.sub(r'\b\d+\s*(mies\w*|m-c|mc|dni|dzie\w*|lat\w*|rok\w*|tyg\w*)\.?', ' ', n)
    for w in (bank or '').lower().split()[:1]:  # nazwa banku w nazwie produktu (np. „Nest Konto”) nie różnicuje oferty
        n = re.sub(r'\b' + re.escape(w) + r'\b', ' ', n)
    return re.sub(r'[\W_]+', ' ', n).strip()


def rdzen_nazwy(n):
    """Nazwa bez okresu w nawiasie, waluty i znaków przestankowych, do wykrywania duplikatów."""
    n = re.sub(r'\([^)]*\)', ' ', (n or '').lower())
    n = re.sub(r'\b(pln|zł|zl)\b', ' ', n)
    n = re.sub(r'\b\d+\s*(mies\w*|m-c|mc|dni|dzie\w*|lat\w*|rok\w*|tyg\w*)\.?', ' ', n)  # okres poza nawiasem
    return re.sub(r'[\W_]+', ' ', n).strip()


OKRES_OBL = {'3-miesięczne': 3, 'roczne': 12, '2-letnie': 24, '3-letnie': 36, '4-letnie': 48, '6-letnie': 72, '10-letnie': 120, '12-letnie': 144}


def obligacja_ze_strony(tekst):
    """Odczytuje obligację ze strony typu obligacji w serwisie MF (stały układ strony), bez modelu językowego.
    Zwraca None, jeśli strona nie ma tego układu (np. strona zbiorcza)."""
    t = re.sub(r'\s+', ' ', tekst or '')
    pf = lambda x: float(x.replace(',', '.'))
    m = re.search(r'(\d+,\d+) ?% (Obligacje (\S+) ([A-Z]{3}))\b', t)
    s = re.search(r'Seria: ([A-Z]{3}\d{4})', t)
    if m and s and s.group(1)[:3] == m.group(4) and m.group(3) in OKRES_OBL:
        nazwa, symbol, okres, seria, proc, start = m.group(2), m.group(4), m.group(3), s.group(1), m.group(1), m.start()
    else:
        # układ serwisu od grudnia 2026: tytuł „Obligacje 10-letnie EDO - Obligacje skarbowe”,
        # dalej „Seria EDO1236 Zobacz list emisyjny Oprocentowanie 5,35% …”
        n = re.match(r' ?Obligacje (\S+) ([A-Z]{3}) - Obligacje skarbowe', t)
        s2 = re.search(r'Seria ([A-Z]{3}\d{4}) Zobacz list emisyjny Oprocentowanie (\d+,\d+) ?%', t)
        if not n or not s2 or s2.group(1)[:3] != n.group(2):
            return None
        okres = 'roczne' if n.group(1) == '1-roczne' else n.group(1)  # nazwa jak dotąd: „Obligacje roczne ROR”
        if okres not in OKRES_OBL:
            return None
        nazwa, symbol, seria, proc, start = f'Obligacje {okres} {n.group(2)}', n.group(2), s2.group(1), s2.group(2), s2.start()
    o = {'nazwa': nazwa, 'symbol': symbol, 'seria': seria, 'okres_mies': OKRES_OBL[okres], 'proc': pf(proc)}
    blok = t[start:t.find('Charakterystyka obligacji', start) if 'Charakterystyka obligacji' in t[start:] else start + 1500]
    mi = re.search(r'marża (\d+,\d+) ?% \+ inflacja', blok)
    mn = re.search(r'stopa referencyjna NBP ?\+ ?(\d+,\d+) ?%', blok)
    if mi:
        o['marza'] = pf(mi.group(1)); o['oprocentowanie_dalej'] = f'inflacja + {mi.group(1)} pp'
    elif mn:
        o['marza'] = pf(mn.group(1)); o['oprocentowanie_dalej'] = f'stopa referencyjna NBP + {mn.group(1)} pp'
    else:
        o['marza'] = None; o['oprocentowanie_dalej'] = 'stałe' if re.search(r'stałe przez cały', blok) else None
        if o['oprocentowanie_dalej'] == 'stałe' and re.search(r'oprocentowaniu zmiennym|Oprocentowanie jest zmienne', t):
            o['oprocentowanie_dalej'] = None  # strona sama sobie przeczy (np. DOR w grudniu 2026): nie zgadujemy
    kap = re.search(r'Kapitalizacja odsetek: (\w+)', blok); wyp = re.search(r'Wypłata odsetek: (przy wykupie|co miesiąc|co roku)', blok)
    o['odsetki'] = ', '.join(x for x in [f'kapitalizacja {kap.group(1)}' if kap and kap.group(1) != 'brak' else '',
                                          f'wypłata {wyp.group(1)}' if wyp else ''] if x) or None
    op = re.findall(r'opłata wynosi (\d+,\d+) zł od każdej', t)
    o['oplata'] = pf(op[-1]) if op else (0.0 if 'bez żadnych opłat' in t else None)
    sp = re.search(r'Sprzedaż: (\d\d\.\d\d\.\d{4}) ?- ?(\d\d\.\d\d\.\d{4})', blok)
    if sp and '-'.join(reversed(sp.group(2).split('.'))) < datetime.date.today().isoformat():
        return None  # seria już niesprzedawana
    kto = ('tylko dla beneficjentów programu Rodzina 800+' if re.search(r'wyłącznie dla beneficjentów', t) else '')
    o['warunki'] = '; '.join(x for x in [kto, f'sprzedaż do {sp.group(2)}' if sp else ''] if x)
    return o


PROGRES = re.compile(r'progres|dynamiczn|rosn\w*\s+(?:co|z każdym)\s+miesi|w kolejnych miesiącach', re.I)
SREDNIO = re.compile(r'średni\w*\s+(?:oprocentowanie\s+)?(?:wynosi\s+)?(\d+(?:,\d+)?)\s*%', re.I)
# konta: stawka po promocji i limit kwoty promocji podane wprost w warunkach (tekst banku ma pierwszeństwo przed odczytem modelu)
STANDARD = re.compile(r'standardow\w*(?:\s+oprocentowanie)?\s*(?:wynosi\s*)?:?\s*(\d+(?:,\d+)?)\s*%', re.I)
LIMIT_PROMO = re.compile(r'promocy?j\w*[^.;]{0,60}?\bdo\s+(\d{1,3}(?:[\s\u00a0]\d{3})+|\d+)\s*(tys\.?\s*)?zł', re.I)


LICZBOWE = {'proc', 'rrso', 'marza', 'prowizja', 'kwota', 'do_zaplaty', 'min', 'max', 'okres_mies', 'proc_po',
            'okres_promocji_mies', 'oplata'}


def liczba(v):
    """Zamienia odpowiedź modelu na liczbę: 6.2, "6,20%", "20 000 zł", "12 mies." -> float; inaczej None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    t = re.sub(r'[\s\u00a0\u202f]', '', str(v)).replace('%', '').replace('zł', '').replace('PLN', '')
    if re.match(r'^\d{1,3}(?:\.\d{3})+,\d+$|^\d{1,3}(?:\.\d{3}){2,}$', t):  # 20.000,50 / 1.000.000
        t = t.replace('.', '')
    m = re.match(r'^-?\d+(?:[.,]\d+)?', t)
    return float(m.group(0).replace(',', '.')) if m else None


def wycofana(o, url):
    return bool('produkty-wycofane' in (url or '') or re.search(r'wycofan\w* (?:z|ze) (?:oferty|sprzedaży)',
                                                                f"{o.get('nazwa')} {o.get('warunki') or ''}", re.I))


OBCE = str.maketrans('áàâäéèêëěíìîïýÿúùûüůčďňřšťžÁÉÍÝÚČĎŇŘŠŤŽ', 'aaaaeeeeeiiiiyyuuuuucdnrstzAEIYUCDNRSTZ')


def polskie_litery(t):
    """Model czasem wstawia czeskie/słowackie znaki (np. „gotówková”). Polskie końcówki -owa/-owy/-owe
    poprawiamy wprost, resztę obcych znaków diakrytycznych zamieniamy na litery bez ogonków."""
    t = re.sub(r'ov([áýé])\b', lambda m: 'ow' + {'á': 'a', 'ý': 'y', 'é': 'e'}[m.group(1)], t)
    return t.translate(OBCE)


def kontrola(kind, o, tekst, odrzucone, bank, url):
    o = {k: o.get(k) for k in POLA[kind]}
    o['bank'] = bank; o['url'] = url
    for f in LICZBOWE & set(POLA[kind]):
        o[f] = liczba(o.get(f))
    if o.get('okres_mies') is not None:
        m = round(o['okres_mies'], 1)  # lokaty na dni mają ułamkowe miesiące (np. 80 dni = 2,6)
        o['okres_mies'] = int(m) if m == int(m) else m
    for f in set(POLA[kind]) - LICZBOWE - {'bank', 'url'}:
        if o.get(f) is not None and not isinstance(o[f], str):
            o[f] = str(o[f])
    for f in ('nazwa', 'warunki'):
        if o.get(f):
            o[f] = polskie_litery(o[f])
    if not (o.get('nazwa') or '').strip():
        odrzucone.append(f'{bank}: oferta bez nazwy odrzucona'); return None
    if wycofana(o, url):
        odrzucone.append(f'{bank}: „{o.get("nazwa")}” pominięta: produkt wycofany ze sprzedaży'); return None
    if kind in ('lokaty', 'konta'):
        try:
            if o.get('proc') is not None and float(o['proc']) < 0.1:
                return None  # symboliczne oprocentowanie: nie pokazujemy
        except (TypeError, ValueError):
            pass
    if kind == 'lokaty' and PROGRES.search(f"{o.get('nazwa') or ''} {o.get('warunki') or ''}"):
        # lokata progresywna: liczy się tylko średnie oprocentowanie za cały okres, nie stawka z jednego miesiąca
        sr = SREDNIO.search(o.get('warunki') or '')
        if not sr or not jest_w_tekscie(liczba(sr.group(1)), tekst):
            odrzucone.append(f'{bank}: „{o.get("nazwa")}” pominięta: lokata progresywna bez średniego oprocentowania na stronie')
            return None
        o['proc'] = liczba(sr.group(1)); o['progresywna'] = True
    if kind == 'lokaty':
        o['nazwa'] = nazwa_z_okresem(o.get('nazwa'), o.get('okres_mies'))
    if kind == 'konta':
        w = o.get('warunki') or ''
        st = STANDARD.search(w)
        if st and o.get('proc_po') is not None and abs(liczba(st.group(1)) - float(o['proc_po'])) > 0.001:
            odrzucone.append(f'{bank}: „{o.get("nazwa")}” stawka po promocji {o["proc_po"]}% poprawiona na {st.group(1)}% (wg warunków banku)')
            o['proc_po'] = liczba(st.group(1))
        lp = LIMIT_PROMO.search(w)
        if lp:
            lim = liczba(re.sub(r'[\s\u00a0]', '', lp.group(1))) * (1000 if lp.group(2) else 1)
            if lim and (o.get('max') is None or o['max'] > lim):
                if o.get('max') is not None:
                    odrzucone.append(f'{bank}: „{o.get("nazwa")}” limit promocji {o["max"]} zł poprawiony na {lim:.0f} zł (wg warunków banku)')
                o['max'] = lim
    for f in SPRAWDZANE[kind]:
        v = o.get(f)
        if v is None:
            continue
        try:
            float(v)
        except (TypeError, ValueError):
            o[f] = None; continue
        if not jest_w_tekscie(v, tekst):
            if f in WYMAGANE[kind]:
                odrzucone.append(f'{bank}: „{o.get("nazwa")}” odrzucona, {f}={v} nie występuje na stronie')
                return None
            o[f] = None
    if any(o.get(f) is None for f in WYMAGANE[kind]):
        odrzucone.append(f'{bank}: „{o.get("nazwa")}” odrzucona, brak {", ".join(WYMAGANE[kind])}')
        return None
    return o


def main():
    page, out, banki = sys.argv[1], sys.argv[2], [b.strip() for b in sys.argv[3].split(',') if b.strip()]
    d = wczytaj(page)
    wynik = {k: [] for k in KINDS}; wynik['zrodla'] = {}; wynik['uwagi'] = []
    for nr_b, bank in enumerate(banki, 1):
        urls = sorted({o['url'] for k in KINDS for o in d['oferty'].get(k, []) if o.get('bank') == bank and o.get('url')}
                      | {u for u in (d.get('zrodla') or {}).get(bank, []) if isinstance(u, str) and u.startswith('http')})
        print(f'== [{nr_b}/{len(banki)}] {bank}: {len(urls)} stron')
        znalezione, odrzucone, niepelny = 0, [], False
        start_banku = {k: len(wynik[k]) for k in KINDS}
        do_zachowania = []  # oferty z poprzednich danych, których model tym razem nie zwrócił
        for nr_u, url in enumerate(urls, 1):
            if time.time() - START > BUDZET:
                wynik['uwagi'].append(f'{bank}: pominięto {url} (koniec czasu na to uruchomienie)')
                print('    koniec czasu, pomijam'); niepelny = True; continue
            print(f'  {bank} {nr_u}/{len(urls)}: {url}')
            if not robots_ok(url):
                print('    pominięto (robots.txt)'); continue
            tekst = tekst_strony(url)
            if tekst == '':
                wynik['uwagi'].append(f'{bank}: strona {url} nie istnieje (404), pominięta'); print('    brak strony (404)'); continue
            if not tekst:
                wynik['uwagi'].append(f'{bank}: nie udało się pobrać {url}'); print('    strona nie odpowiada'); niepelny = True; continue
            poprz = {k: [o for o in d['oferty'].get(k, []) if o.get('bank') == bank and o.get('url') == url] for k in KINDS}
            if bank == OBL:  # strony MF mają stały układ: odczyt bez modelu (strona zbiorcza nie daje ofert)
                ob = obligacja_ze_strony(tekst)
                if ob and ob.get('oprocentowanie_dalej') is None:  # brak opisu dalszego oprocentowania: zostaw dotychczasowy
                    st = next((o for o in d['oferty'].get('obligacje', []) if o.get('symbol') == ob['symbol']), None)
                    if st:
                        ob['marza'], ob['oprocentowanie_dalej'] = st.get('marza'), st.get('oprocentowanie_dalej')
                odp = {'obligacje': [ob] if ob else []}
            elif MOCK:
                odp = {k: [{f: o.get(f) for f in POLA[k] if f not in ('bank', 'url')} for o in poprz[k]] for k in KINDS}
            else:
                odp = zapytaj_model(prompt_dla(bank, url, tekst, poprz)); time.sleep(PAUSE)
            if isinstance(odp, dict):  # obligacje tylko ze źródła Skarbu Państwa, oferty banków tylko z banków
                odp = {k: v for k, v in odp.items() if (k == 'obligacje') == (bank == OBL)}
            if not isinstance(odp, dict):
                wynik['uwagi'].append(f'{bank}: model nie zwrócił danych dla {url}'); niepelny = True; continue
            przed_s, odrz_s = znalezione, len(odrzucone)
            for k in KINDS:
                for o in odp.get(k) or []:
                    if isinstance(o, dict):
                        ok = kontrola(k, o, tekst, odrzucone, bank, url)
                        if ok:
                            wynik[k].append(ok); znalezione += 1
            for k in (KINDS if bank != OBL else ()):  # obligacje odczytujemy bez modelu: nic nie „pomija”
                f = POLE[k]
                nowe_tu = {(o.get('okres_mies'), o.get(f)) for o in wynik[k] if o['bank'] == bank and o['url'] == url}
                for o in poprz[k]:
                    if (o.get(f) is not None and (o.get('okres_mies'), o.get(f)) not in nowe_tu and jest_w_tekscie(o[f], tekst)
                            and not wycofana(o, url)
                            and not (k == 'lokaty' and PROGRES.search(f"{o.get('nazwa') or ''} {o.get('warunki') or ''}"))):
                        do_zachowania.append((k, url, {**{x: o.get(x) for x in POLA[k]}, 'bank': bank, 'url': url}))
            print(f'    przyjęto {znalezione - przed_s}, odrzucono {len(odrzucone) - odrz_s}')
            wynik['zrodla'].setdefault(bank, []).append(url)
        wynik['uwagi'] += odrzucone
        if niepelny:  # część stron nie przeszła: bank zostaje bez zmian, żeby nie zgubić jego ofert
            for k in KINDS:
                del wynik[k][start_banku[k]:]
            wynik['zrodla'].pop(bank, None)
            wynik['uwagi'].append(f'{bank}: nie wszystkie strony udało się odczytać, oferty banku zostają bez zmian')
            print(f'  {bank}: niepełne dane, bank pominięty w tej aktualizacji')
            continue
        # poprzednią ofertę zostawiamy tylko, gdy nie ma świeżej o tej samej nazwie i okresie (inaczej powstają sprzeczne duplikaty)
        zach = {}
        for k, url, o in do_zachowania:
            swieze = {(rdzen_nazwy(x.get('nazwa')), x.get('okres_mies')) for x in wynik[k][start_banku[k]:]}
            if (rdzen_nazwy(o.get('nazwa')), o.get('okres_mies')) not in swieze:
                wynik[k].append(o); zach[url] = zach.get(url, 0) + 1
        for url, n in zach.items():
            wynik['uwagi'].append(f'{bank}: model pominął {n} ofert z {url}, ale ich stawki nadal są na stronie, więc zostają')
        # lokata progresywna: jedna pozycja (najdłuższy okres), nie osobna na każdy miesiąc
        pr = {}
        for o in wynik['lokaty'][start_banku['lokaty']:]:
            if o.get('progresywna'):
                kl = rdzen_nazwy(o.get('nazwa'))
                if kl not in pr or (o.get('okres_mies') or 0) > (pr[kl].get('okres_mies') or 0):
                    pr[kl] = o
        if pr:
            wynik['lokaty'][start_banku['lokaty']:] = [o for o in wynik['lokaty'][start_banku['lokaty']:]
                                                       if not o.get('progresywna') or pr.get(rdzen_nazwy(o.get('nazwa'))) is o]
        print(f'  ofert przyjętych: {znalezione}, odrzuconych: {len(odrzucone)}' + (f', zachowano z poprzednich {sum(zach.values())}' if zach else ''))
    # usuń duplikaty: ta sama oferta z kilku stron albo pod nieco inną nazwą (np. z „PLN” i bez)
    stare_nazwy = {o.get('nazwa') for k in KINDS for o in d['oferty'].get(k, [])}
    for k in KINDS:
        seen, uniq = {}, []
        for o in wynik[k]:
            key = (o['bank'], rdzen_nazwy(o.get('nazwa')), o.get('okres_mies'), o.get('proc'), o.get('rrso'))
            if k == 'konta':
                key = (o['bank'], nazwa_bez_okresu(o.get('nazwa'), o['bank']), o.get('proc'))
            if key not in seen:
                seen[key] = len(uniq); uniq.append(o)
            elif o.get('nazwa') in stare_nazwy and uniq[seen[key]].get('nazwa') not in stare_nazwy:
                uniq[seen[key]] = o  # zostaw nazwę, którą strona już zna
        # ta sama oferta co poprzednio (rdzeń nazwy, okres, stawka): zostaw dotychczasową nazwę, żeby nie mnożyć „nowych”
        znane = {(o['bank'], rdzen_nazwy(o.get('nazwa')), o.get('okres_mies'), o.get('proc'), o.get('rrso')): o.get('nazwa')
                 for o in d['oferty'].get(k, [])}
        for o in uniq:
            stara = znane.get((o['bank'], rdzen_nazwy(o.get('nazwa')), o.get('okres_mies'), o.get('proc'), o.get('rrso')))
            if stara:
                o['nazwa'] = stara
        if k == 'lokaty':
            poprz_st = {(o['bank'], nazwa_bez_okresu(o.get('nazwa'), o['bank']), o.get('okres_mies')): o.get('proc') for o in d['oferty'].get(k, [])}
            grupy = {}
            for o in uniq:
                grupy.setdefault((o['bank'], nazwa_bez_okresu(o.get('nazwa'), o['bank']), o.get('okres_mies')), []).append(o)
            for kl, L in grupy.items():
                if len({o.get('proc') for o in L}) > 1:
                    zost = next((o for o in L if o.get('proc') == poprz_st.get(kl)), L[0])
                    wynik['uwagi'].append(f'{kl[0]}: sprzeczne stawki „{zost.get("nazwa")}” na różnych stronach ('
                                          + ', '.join(f'{o.get("proc")}% na {o.get("url")}' for o in L)
                                          + f'); zostawiono {zost.get("proc")}%, sprawdź ręcznie')
                    uniq = [o for o in uniq if o is zost or o not in L]
        wynik[k] = uniq
    json.dump(wynik, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('zapisano', out, {k: len(wynik[k]) for k in KINDS})


if __name__ == '__main__':
    try:
        main()
    except BladModelu as e:
        print('\nSTOP:', e, flush=True)
        sys.exit(2)

"""Strony z informacjami prawnymi: regulamin, polityka prywatności (z informacją o cookies), nota prawna i licencje.

Dane operatora czyta z pliku dane-operatora.txt w katalogu głównym repozytorium. Puste pola są na stronie
wyraźnie oznaczone jako „do uzupełnienia”. R to moduł rankingi.py (wspólny szablon strony).
"""
import json
import os, re
import sys

R = None  # ustawiane przez rankingi.py
POLA = ('nazwa', 'adres', 'email', 'nip', 'regon', 'krs')
WERSJA_REG = '4 grudnia 2026'  # zmień przy każdej zmianie treści regulaminu lub polityki


def wczytaj_plik(root, nazwa, pola):
    """Czyta prosty plik „klucz: wartość” (komentarze od #). Brakujące pola są puste."""
    dane = {k: '' for k in pola}
    p = os.path.join(root, nazwa)
    if os.path.exists(p):
        for linia in open(p, encoding='utf-8'):
            linia = linia.strip()
            if not linia or linia.startswith('#') or ':' not in linia:
                continue
            k, v = linia.split(':', 1)
            if k.strip().lower() in dane:
                dane[k.strip().lower()] = v.strip()
    return dane


def wczytaj_operatora(root):
    return wczytaj_plik(root, 'dane-operatora.txt', POLA)


POLA_ALERTOW = ('formularz', 'lista', 'nadawca', 'wypisanie')


def wczytaj_alerty(root):
    a = wczytaj_plik(root, 'alerty.txt', POLA_ALERTOW)
    if not a['formularz'].startswith('https://'):
        a['formularz'] = ''
    return a


POLA_WSPARCIA = ('buycoffee', 'patronite', 'widget_pro_cena')


def wczytaj_statystyki(root):
    """Adres licznika GoatCounter (statystyki.txt), np. https://kapital.goatcounter.com/count; pusty = brak statystyk."""
    u = wczytaj_plik(root, 'statystyki.txt', ('goatcounter',))['goatcounter'].rstrip('/')
    if re.fullmatch(r'https://[a-z0-9-]+\.goatcounter\.com', u):
        u += '/count'
    return u if re.fullmatch(r'https://[a-z0-9-]+\.goatcounter\.com/count', u) else ''


def wczytaj_wsparcie(root):
    """Linki do profili wsparcia; akceptuje tylko adresy tych dwóch serwisów."""
    w = wczytaj_plik(root, 'wsparcie.txt', POLA_WSPARCIA)
    pref = {'buycoffee': ('https://buycoffee.to/',), 'patronite': ('https://patronite.pl/', 'https://www.patronite.pl/')}
    ws = {k: w[k] if w[k].startswith(pref[k]) and len(w[k]) > len(pref[k][0]) + 1 else '' for k in pref}
    cena = re.sub(r'[^\d]', '', w.get('widget_pro_cena') or '')
    ws['widget_pro_cena'] = cena if ws['patronite'] and cena and 0 < int(cena) < 10000 else ''  # Pro tylko przez Patronite
    return ws


KOLOR = re.compile(r'#[0-9a-fA-F]{6}')
ZAKRESY = {'wszystko': ['lokaty', 'konta', 'obligacje'], 'lokaty': ['lokaty'], 'konta': ['konta'], 'obligacje': ['obligacje'],
           'lokaty+konta': ['lokaty', 'konta'], 'lokaty+obligacje': ['lokaty', 'obligacje'], 'konta+obligacje': ['konta', 'obligacje']}


def wczytaj_widget_pro(root):
    """Patroni z Widgetem Pro (widget-pro.txt): „klient: kolor=#1a5fb4; tytul=…; zakres=lokaty; kwota=20000; okres=12;
    motyw=jasny; podpis=…; zaokraglenie=12; czcionka=manrope”.
    Zmieniają tylko wygląd i zakres widgetu, nigdy wyniki ani kolejność ofert. Błędne wpisy są pomijane."""
    p = os.path.join(root, 'widget-pro.txt'); wynik = {}
    if not os.path.exists(p):
        return wynik
    for linia in open(p, encoding='utf-8'):
        linia = linia.strip()
        if not linia or linia.startswith('#') or ':' not in linia:
            continue
        klucz, _, reszta = linia.partition(':'); klucz = klucz.strip().lower()
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{2,39}', klucz):
            continue
        u = {}
        for czesc in reszta.split(';'):
            k, _, v = czesc.partition('='); k, v = k.strip().lower(), v.strip()
            if k == 'kolor' and KOLOR.fullmatch(v):
                u['kolor'] = v.lower()
            elif k == 'tytul' and v:
                u['tytul'] = v[:70]
            elif k == 'zakres' and v.lower() in ZAKRESY:
                u['zakres'] = ZAKRESY[v.lower()]
            elif k == 'podpis' and v:
                u['podpis'] = re.sub(r'[<>]', '', v)[:140]
            elif k == 'kwota' and re.fullmatch(r'\d{3,9}', re.sub(r'[\s\u00a0]', '', v)):
                u['kwota'] = int(re.sub(r'[\s\u00a0]', '', v))
            elif k == 'okres' and v in ('3', '6', '12'):
                u['okres'] = v
            elif k == 'motyw' and v.lower() in ('jasny', 'ciemny'):
                u['motyw'] = v.lower()
            elif k == 'zaokraglenie' and v.isdigit() and int(v) <= 24:
                u['zaokraglenie'] = int(v)
            elif k == 'czcionka' and v.lower() in ('manrope', 'systemowa', 'szeryfowa'):
                u['czcionka'] = v.lower()
        wynik[klucz] = u
    return wynik


def _platformy(ws):
    n = [x for k, x in (('buycoffee', 'buycoffee.to'), ('patronite', 'Patronite')) if ws.get(k)]
    return ' i '.join(n)


def _pole(op, k, opis):
    e = R.e
    if op.get(k):
        if k == 'email':
            return f'<a href="mailto:{e(op[k])}">{e(op[k])}</a>'
        return e(op[k])
    return f'<span class="todo">[do uzupełnienia: {e(opis)}]</span>'


def _operator_html(op):
    rej = ''.join(f'<br>{n}: {R.e(op[k])}' for k, n in (('nip', 'NIP'), ('regon', 'REGON'), ('krs', 'KRS')) if op.get(k))
    return (f'{_pole(op, "nazwa", "imię i nazwisko lub nazwa firmy")}<br>'
            f'{_pole(op, "adres", "adres do korespondencji")}{rej}<br>'
            f'e-mail: {_pole(op, "email", "adres e-mail")}')


def braki(op):
    return [k for k in ('nazwa', 'adres', 'email') if not op.get(k)]


CSS = ('<style>.todo{background:#fff3c4;color:#5c4400;border-radius:4px;padding:0 4px;font-weight:600}'
       '[data-theme="dark"] .todo{background:#4a3b00;color:#ffe9a3}'
       '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .todo{background:#4a3b00;color:#ffe9a3}}'
       '.prose ol{padding-left:22px}.prose ol li{margin:0 0 8px}.wersja{color:var(--muted);font-size:14px}'
       '.toc{display:flex;flex-wrap:wrap;gap:6px 14px;margin:10px 0 4px;font-size:14.5px}'
       '.lic{border-collapse:collapse;width:100%;font-size:14.5px;margin:12px 0}.lic th,.lic td{border-bottom:1px solid var(--line);text-align:left;padding:8px 6px;vertical-align:top}'
       '.lic th{color:var(--muted);font-weight:600}</style>\n')


def _strona(slug, title, desc, h1, tresc, op, ld_typ='WebPage'):
    e = R.e
    url = R.SITE + slug + '/'
    ld = {'@context': 'https://schema.org', '@type': ld_typ, 'name': h1, 'url': url, 'inLanguage': 'pl'}
    extra = CSS + f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    uwaga = ('<p class="box"><b>Wersja robocza.</b> Dane operatora serwisu nie zostały jeszcze uzupełnione '
             '(pola oznaczone na żółto).</p>') if braki(op) else ''
    return f"""{R.glowa(title, desc, url, '../', 'website', extra)}
<body>
{R.naglowek('../', slug)}
<main>
<div class="crumb"><a href="../">Kapitał</a> › {e(h1)}</div>
<h1>{e(h1)}</h1>
{uwaga}
<div class="prose">
{tresc}
</div>
{R.stopka('../')}
</main>
</body>
</html>
"""


ALERT_USLUGA = ('<li>alerty e-mail: bezpłatne powiadomienia o nowych lub wyższych stawkach lokat i kont oszczędnościowych powyżej progu wskazanego przez Użytkownika '
                'oraz o zmianie oprocentowania obligacji skarbowych.</li>')
ALERT_UMOWA = ('<li>Umowa o świadczenie usługi alertów e-mail zostaje zawarta z chwilą potwierdzenia zapisu (kliknięcia linku w wiadomości potwierdzającej) '
               'i jest zawarta na czas nieoznaczony. Użytkownik może ją w każdej chwili rozwiązać, bez kosztów, klikając link do wypisania w każdym alercie '
               'albo pisząc do Operatora. Alerty są wysyłane po cotygodniowej aktualizacji danych i tylko wtedy, gdy pojawi się oferta spełniająca warunki Użytkownika.</li>')


def regulamin(op, alerty=False, ws=None):
    ws = ws or {}
    REPO = R.REPO
    t = f"""<p class="wersja">Obowiązuje od {WERSJA_REG}.</p>
<p class="toc"><a href="#s1">Postanowienia ogólne</a><a href="#s2">Usługi</a><a href="#s3">Wymagania techniczne</a><a href="#s4">Zasady korzystania</a>
<a href="#s5">Charakter informacji</a><a href="#s6">Odpowiedzialność</a><a href="#s7">Reklamacje</a><a href="#s8">Zagrożenia</a><a href="#s9">Prawa autorskie</a><a href="#s10">Postanowienia końcowe</a></p>
<h2 id="s1">§ 1. Postanowienia ogólne</h2>
<ol>
<li>Regulamin określa zasady korzystania z serwisu internetowego „kapitał” (dalej: Serwis), dostępnego pod adresem <a href="{R.e(R.SITE)}">{R.e(R.SITE)}</a>.
Regulamin jest regulaminem, o którym mowa w art. 8 ustawy z dnia 18 lipca 2002 r. o świadczeniu usług drogą elektroniczną.</li>
<li>Usługodawcą i operatorem Serwisu jest:<br>{_operator_html(op)}<br>(dalej: Operator).</li>
<li>Użytkownikiem jest każda osoba korzystająca z Serwisu (dalej: Użytkownik).</li>
<li>Regulamin jest dostępny bezpłatnie na tej stronie w sposób, który umożliwia jego pobranie, utrwalenie i wydrukowanie.</li>
</ol>
<h2 id="s2">§ 2. Rodzaje i zakres usług</h2>
<ol>
<li>Operator świadczy drogą elektroniczną, bezpłatnie, następujące usługi:
<ul><li>kalkulatory: raty, kosztu całkowitego i RRSO kredytu, zysku z lokaty, maksymalnej kwoty kredytu,</li>
<li>test zdolności kredytowej i wskaźnik wiarygodności kredytowej (samoocena),</li>
<li>zestawienia i rankingi ofert banków i obligacji skarbowych, opracowane na podstawie informacji publikowanych na oficjalnych stronach banków i Ministerstwa Finansów,</li>
<li>artykuły i poradniki o produktach finansowych{';' if alerty else '.'}</li>{ALERT_USLUGA if alerty else ''}</ul></li>
<li>Korzystanie z Serwisu nie wymaga rejestracji, zakładania konta ani podawania danych osobowych{', z wyjątkiem alertów e-mail, do których potrzebny jest adres e-mail' if alerty else ''}.</li>
<li>Obliczenia w kalkulatorach i teście zdolności kredytowej wykonuje przeglądarka Użytkownika. Wpisane wartości nie są przesyłane do Operatora ani osób trzecich.</li>
<li>Umowa o świadczenie usług zostaje zawarta z chwilą otwarcia dowolnej strony Serwisu, na czas korzystania z niego,
i ulega rozwiązaniu z chwilą jego opuszczenia (zamknięcia strony). Użytkownik może w każdej chwili zakończyć korzystanie z Serwisu bez podawania przyczyny i bez kosztów.</li>{ALERT_UMOWA if alerty else ''}
</ol>
<h2 id="s3">§ 3. Wymagania techniczne</h2>
<p>Do korzystania z Serwisu potrzebne są: urządzenie z dostępem do internetu oraz aktualna przeglądarka internetowa (np. Chrome, Firefox, Safari, Edge) z włączoną obsługą JavaScript.
Bez JavaScript treści stron są czytelne, ale kalkulatory nie działają.</p>
<h2 id="s4">§ 4. Zasady korzystania</h2>
<ol>
<li>Użytkownik korzysta z Serwisu zgodnie z prawem, dobrymi obyczajami i Regulaminem.</li>
<li>Zakazane jest dostarczanie treści o charakterze bezprawnym, w tym w zgłoszeniach i korespondencji kierowanej do Operatora.</li>
<li>Zakazane są działania zakłócające pracę Serwisu, w tym nadmierne automatyczne pobieranie jego zawartości.</li>
</ol>
<h2 id="s5">§ 5. Charakter informacji w Serwisie</h2>
<ol>
<li>Wyniki kalkulatorów, testu zdolności kredytowej i rankingów mają charakter wyłącznie informacyjny i poglądowy.</li>
<li>Serwis nie świadczy doradztwa finansowego, inwestycyjnego ani podatkowego, nie jest pośrednikiem kredytowym ani agentem banku
i nie wykonuje czynności pośrednictwa w rozumieniu ustawy o kredycie konsumenckim ani ustawy o kredycie hipotecznym.</li>
<li>Informacje o produktach bankowych nie stanowią oferty w rozumieniu art. 66 Kodeksu cywilnego ani rekomendacji.
Wiążące są wyłącznie warunki przedstawione przez bank, a decyzję kredytową podejmuje bank po własnej ocenie zdolności kredytowej.</li>
<li>Wskaźnik w teście zdolności kredytowej nie jest oceną punktową Biura Informacji Kredytowej (BIK) ani żadnego banku i nie korzysta z ich danych.</li>
<li>Kolejność ofert w rankingach zależy wyłącznie od wskazanych parametrów (oprocentowania lub RRSO). Operator nie pobiera opłat za umieszczenie ani pozycję oferty.</li>{f'''
<li>Użytkownik może dobrowolnie wesprzeć Serwis wpłatą za pośrednictwem serwisu {_platformy(ws)}. Wpłata jest darowizną na utrzymanie Serwisu: nie jest zapłatą za usługi,
nie daje dodatkowych uprawnień ani wpływu na treść i kolejność ofert. Wpłaty obsługuje operator danego serwisu na podstawie własnego regulaminu.</li>''' if _platformy(ws) else ''}{f'''
<li>Wyjątkiem jest próg „Widget Pro” na Patronite ({ws['widget_pro_cena']} zł miesięcznie). W zamian za wsparcie w tym progu Operator udostępnia patronowi widget w wersji Pro:
z własnym kolorem i tytułem, bez znaku Serwisu i bez obowiązku linku pod widgetem, z wybranym zakresem (lokaty, konta, obligacje). Wersja Pro zmienia wyłącznie wygląd i zakres widgetu,
nigdy wyników ani kolejności ofert, i nie jest dostępna dla banków ani innych instytucji, których oferty porównuje Serwis.
Po zakończeniu wsparcia widget wraca do wersji bezpłatnej.</li>''' if ws.get('widget_pro_cena') else ''}
</ol>
<h2 id="s6">§ 6. Odpowiedzialność</h2>
<ol>
<li>Operator dokłada starań, aby informacje w Serwisie były aktualne i poprawne: dane są pobierane z oficjalnych stron banków, automatycznie sprawdzane i oznaczone datą.
Oferty banków mogą się jednak zmienić między aktualizacjami, a mimo kontroli mogą zdarzyć się błędy.</li>
<li>Operator nie odpowiada za decyzje podjęte wyłącznie na podstawie informacji z Serwisu ani za treść stron banków i innych serwisów, do których prowadzą linki.</li>
<li>Operator może czasowo wstrzymać działanie Serwisu, np. na czas prac technicznych.</li>
<li>Postanowienia tego paragrafu nie wyłączają ani nie ograniczają odpowiedzialności, której zgodnie z przepisami nie można wyłączyć ani ograniczyć, w szczególności wobec konsumentów.</li>
</ol>
<h2 id="s7">§ 7. Reklamacje i zgłoszenia</h2>
<ol>
<li>Reklamacje dotyczące działania Serwisu oraz zgłoszenia błędów w danych można składać e-mailem na adres {_pole(op, "email", "adres e-mail")}
albo w <a href="{REPO}/issues" rel="noopener">zgłoszeniach projektu na GitHubie</a>.</li>
<li>Reklamacja powinna zawierać opis problemu oraz dane kontaktowe, na które ma zostać udzielona odpowiedź.</li>
<li>Operator rozpatruje reklamację w terminie 14 dni od jej otrzymania i odpowiada w sposób, w jaki została złożona, chyba że Użytkownik wskaże inny.</li>
<li>Konsument może skorzystać z pozasądowych sposobów rozpatrywania sporów, w szczególności z pomocy miejskiego lub powiatowego rzecznika konsumentów
albo wojewódzkiego inspektoratu Inspekcji Handlowej. Informacje są dostępne na stronie <a href="https://prawakonsumenta.uokik.gov.pl/" rel="noopener">prawakonsumenta.uokik.gov.pl</a>.</li>
</ol>
<h2 id="s8">§ 8. Szczególne zagrożenia</h2>
<p>Zgodnie z art. 6 ustawy o świadczeniu usług drogą elektroniczną informujemy, że korzystanie z internetu wiąże się z zagrożeniami, takimi jak złośliwe oprogramowanie,
wyłudzanie danych (phishing) czy podszywanie się pod znane serwisy i banki. Serwis nigdy nie prosi o loginy, hasła, kody ani dane karty.
Przed zalogowaniem do banku sprawdzaj adres strony i korzystaj z aktualnego oprogramowania oraz programu antywirusowego.</p>
<h2 id="s9">§ 9. Prawa autorskie</h2>
<p>Treści, kod, wygląd, nazwa i logo Serwisu są chronione prawem autorskim. Można z nich korzystać w zakresie dozwolonego użytku, w szczególności przeglądać strony,
drukować je i udostępniać linki. Szczegóły są na stronie <a href="../licencje/">Licencje</a>. Nazwy i znaki banków należą do ich właścicieli.</p>
<h2 id="s10">§ 10. Postanowienia końcowe</h2>
<ol>
<li>Zasady przetwarzania danych osobowych opisuje <a href="../polityka-prywatnosci/">Polityka prywatności</a>.</li>
<li>Operator może zmienić Regulamin z ważnych przyczyn, np. zmiany przepisów albo zakresu usług. Zmiana obowiązuje od dnia publikacji nowej wersji w Serwisie;
korzystanie z Serwisu przed tą datą podlega dotychczasowej wersji.</li>
<li>W sprawach nieuregulowanych stosuje się prawo polskie. Wybór prawa nie pozbawia konsumenta ochrony, jaką zapewniają mu bezwzględnie obowiązujące przepisy państwa jego zwykłego pobytu.</li>
</ol>"""
    return _strona('regulamin', 'Regulamin serwisu | kapitał',
                   'Regulamin świadczenia usług drogą elektroniczną w serwisie kapitał: zakres usług, wymagania techniczne, reklamacje i odpowiedzialność.',
                   'Regulamin serwisu', t, op)


ALERT_DANE = ('<li><b>Alerty e-mail.</b> Jeśli zapiszesz się na alerty, przetwarzamy Twój adres e-mail, wybrane progi oprocentowania i ustawienia alertów '
              'oraz datę zapisu i jego potwierdzenia, aby wysyłać Ci powiadomienia. Podstawa prawna: art. 6 ust. 1 lit. b RODO (świadczenie usługi, o którą prosisz). '
              'Dane przechowujemy do czasu wypisania się. Potem adres może pozostać na liście wypisanych, wyłącznie po to, by nie wysyłać na niego wiadomości '
              '(art. 6 ust. 1 lit. f RODO). Podanie adresu jest dobrowolne, ale bez niego nie możemy wysyłać alertów. Wypisać się możesz w każdej chwili linkiem w każdym alercie.</li>')
ALERT_ODBIORCA = (' Listę osób zapisanych na alerty i wysyłkę wiadomości obsługuje na nasze zlecenie Brevo SAS (Paryż, Francja), jako podmiot przetwarzający, '
                  'zgodnie z <a href="https://www.brevo.com/legal/privacypolicy/" rel="noopener">zasadami prywatności Brevo</a>. '
                  'Formularz zapisu jest wyświetlany na stronie Brevo i tam obowiązują zasady Brevo dotyczące plików cookie.')


STAT_DANE = """<li><b>Statystyki odwiedzin.</b> Liczymy odwiedziny narzędziem <a href="https://www.goatcounter.com/" rel="noopener">GoatCounter</a>, bez plików cookie i bez zapisywania czegokolwiek na Twoim urządzeniu.
Przy wejściu na stronę przeglądarka wysyła do GoatCounter: adres odwiedzanej podstrony, stronę, z której przyszedłeś, rozmiar ekranu i informację o przeglądarce.
GoatCounter na podstawie adresu IP ustala kraj, ale <b>nie zapisuje adresu IP</b> i nie tworzy profili użytkowników. Widzimy tylko zbiorcze liczby, np. ile osób odwiedziło ranking lokat.
Cel: sprawdzanie, które strony są przydatne, i rozwój Serwisu. Podstawa prawna: art. 6 ust. 1 lit. f RODO (prawnie uzasadniony interes).
Zbiorcze statystyki przechowujemy do 2 lat. Pomiar nie działa w widgecie osadzonym na innych stronach. Możesz go zablokować dowolnym blokerem treści.</li>
"""


def polityka(op, alerty=False, ws=None, stat=''):
    ws = ws or {}
    pl = _platformy(ws)
    t = f"""<p class="wersja">Obowiązuje od {WERSJA_REG}.</p>
<p class="lead">W skrócie: z Serwisu korzystasz anonimowo. {'Nie używamy plików cookie ani reklam, a odwiedziny liczymy anonimowo, bez cookies' if stat else 'Nie używamy plików cookie, analityki ani reklam'}, a kwoty wpisane w kalkulatorach nie opuszczają Twojej przeglądarki.
Dane osobowe przetwarzamy tylko wtedy, gdy sam się z nami skontaktujesz{' albo zapiszesz się na alerty e-mail' if alerty else ''}.</p>
<p class="toc"><a href="#administrator">Administrator</a><a href="#zakres">Jakie dane</a><a href="#odbiorcy">Odbiorcy</a><a href="#prawa">Twoje prawa</a><a href="#cookies">Cookies i pamięć przeglądarki</a><a href="#zmiany">Zmiany</a></p>
<p>Ta polityka wypełnia obowiązek informacyjny z art. 13 rozporządzenia Parlamentu Europejskiego i Rady (UE) 2016/679 (RODO).</p>
<h2 id="administrator">1. Administrator danych</h2>
<p>Administratorem danych osobowych jest:<br>{_operator_html(op)}</p>
<p>We wszystkich sprawach dotyczących danych osobowych możesz pisać na powyższy adres e-mail. Administrator nie wyznaczył inspektora ochrony danych.</p>
<h2 id="zakres">2. Jakie dane przetwarzamy, w jakim celu i jak długo</h2>
<ul>
<li><b>Korzystanie z kalkulatorów i testu zdolności kredytowej.</b> Wpisane kwoty, dochody i odpowiedzi są przetwarzane wyłącznie w Twojej przeglądarce.
Nie są wysyłane do Administratora ani nikogo innego i nie są zapisywane. Administrator nie ma do nich dostępu.</li>
<li><b>Kontakt e-mail, reklamacje i zgłoszenia.</b> Jeśli do nas napiszesz, przetwarzamy Twój adres e-mail, imię i nazwisko (jeśli je podasz) oraz treść wiadomości,
aby odpowiedzieć i rozpatrzyć sprawę. Podstawa prawna: art. 6 ust. 1 lit. f RODO (prawnie uzasadniony interes, czyli prowadzenie korespondencji),
a przy reklamacjach art. 6 ust. 1 lit. b i c RODO. Dane przechowujemy do zakończenia sprawy, a potem do upływu terminu przedawnienia ewentualnych roszczeń.
Podanie danych jest dobrowolne, ale bez adresu e-mail nie możemy odpowiedzieć.</li>
{ALERT_DANE if alerty else ''}{f'''<li><b>Wsparcie przez {pl}.</b> Wpłatę obsługuje {pl} jako odrębny administrator, na swojej stronie i według własnej polityki prywatności;
dane karty i płatności nie trafiają do nas. Od serwisu wpłat otrzymujemy informacje o wsparciu: imię lub pseudonim, kwotę, ewentualną wiadomość i, jeśli je udostępnisz, adres e-mail.
Przetwarzamy je, aby przyjąć wpłatę, podziękować i rozliczyć przychód (art. 6 ust. 1 lit. b i c RODO), przez czas wymagany przepisami podatkowymi,
czyli do 5 lat od końca roku, w którym wpłata wpłynęła.</li>
''' if pl else ''}{STAT_DANE if stat else ''}<li><b>Zgłoszenia na GitHubie.</b> Zgłoszenia w repozytorium projektu są publiczne i podlegają <a href="https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener">zasadom prywatności GitHub</a>.
Nie umieszczaj w nich danych, których nie chcesz ujawniać.</li>
<li><b>Dane techniczne połączenia.</b> Serwis działa na platformie GitHub Pages. Przy każdym wejściu na stronę GitHub, Inc. zapisuje techniczne dane połączenia,
w tym adres IP, w celu zapewnienia bezpieczeństwa usługi, zgodnie ze swoim <a href="https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener">oświadczeniem o prywatności</a>.
Administrator nie otrzymuje tych danych i nie korzysta z nich.</li>
</ul>
<p>Nie podejmujemy decyzji opartych wyłącznie na zautomatyzowanym przetwarzaniu, w tym profilowaniu (art. 22 RODO). Wynik testu zdolności kredytowej widzisz tylko Ty.</p>
<h2 id="odbiorcy">3. Odbiorcy danych i przekazywanie poza EOG</h2>
<p>Dane z korespondencji mogą być przetwarzane przez dostawcę poczty elektronicznej Administratora, a dane techniczne połączenia przez GitHub, Inc. (USA).{ALERT_ODBIORCA if alerty else ''}{' Zanonimizowane statystyki odwiedzin przetwarza dostawca GoatCounter jako nasz podmiot przetwarzający.' if stat else ''}
Przekazanie danych do USA odbywa się na podstawie decyzji Komisji Europejskiej stwierdzającej odpowiedni stopień ochrony (EU-US Data Privacy Framework)
albo standardowych klauzul umownych, zgodnie z zasadami GitHub. Nie sprzedajemy danych i nie udostępniamy ich w celach marketingowych.</p>
<p>Linki do banków prowadzą do ich stron. Po przejściu na stronę banku obowiązuje polityka prywatności banku.{' Przyciski wsparcia są zwykłymi linkami: dopóki ich nie klikniesz, Twoja przeglądarka nie łączy się z ' + pl + '.' if pl else ''}</p>
<h2 id="prawa">4. Twoje prawa</h2>
<p>Masz prawo do: dostępu do swoich danych, ich sprostowania, usunięcia, ograniczenia przetwarzania, przenoszenia danych oraz wniesienia sprzeciwu wobec przetwarzania
opartego na prawnie uzasadnionym interesie (art. 15–21 RODO). Aby z nich skorzystać, napisz na adres podany w punkcie 1.</p>
<p>Masz też prawo wnieść skargę do Prezesa Urzędu Ochrony Danych Osobowych (ul. Stawki 2, 00-193 Warszawa, <a href="https://uodo.gov.pl/" rel="noopener">uodo.gov.pl</a>),
jeśli uważasz, że przetwarzamy Twoje dane niezgodnie z prawem.</p>
<h2 id="cookies">5. Pliki cookie i pamięć przeglądarki</h2>
<ul>
<li>Serwis <b>nie używa plików cookie</b>, {'Google Analytics ani innych narzędzi śledzących użytkowników' if stat else 'narzędzi analitycznych (np. Google Analytics)'}, pikseli reklamowych ani wtyczek społecznościowych. Dlatego nie wyświetlamy banera zgody na cookies.{' Statystyki GoatCounter niczego nie zapisują na Twoim urządzeniu ani nie odczytują z niego, więc nie wymagają zgody.' if stat else ''}</li>
<li>Jedyną informacją zapisywaną na Twoim urządzeniu jest wybrany motyw kolorów (jasny lub ciemny), pod kluczem <code>kapital-motyw</code> w pamięci lokalnej przeglądarki (localStorage).
Zapisujemy go dopiero po kliknięciu przycisku zmiany motywu. Jest to niezbędne do działania funkcji, o którą prosisz, więc zgodnie z art. 399 ustawy Prawo komunikacji elektronicznej nie wymaga zgody.</li>
<li>Zapisany motyw możesz usunąć, czyszcząc dane witryny w ustawieniach przeglądarki. Strona działa normalnie także bez niego.</li>
<li>Czcionki, ikony i skrypty są przechowywane na tym samym serwerze co strona. {'Jedynym połączeniem z zewnętrznym serwerem jest zapytanie licznika odwiedzin do GoatCounter (bez skryptów ładowanych z zewnątrz).' if stat else 'Serwis nie ładuje zasobów z zewnętrznych serwerów, więc Twoja przeglądarka nie łączy się z innymi firmami.'}</li>
</ul>
<h2 id="zmiany">6. Zmiany polityki</h2>
<p>Politykę aktualizujemy, gdy zmienia się sposób działania Serwisu lub przepisy. Data obowiązującej wersji jest podana na górze strony.</p>"""
    return _strona('polityka-prywatnosci', 'Polityka prywatności i cookies | kapitał',
                   'Polityka prywatności serwisu kapitał (RODO): bez cookies, bez analityki, obliczenia w przeglądarce. Administrator danych, Twoje prawa, pamięć przeglądarki.',
                   'Polityka prywatności i cookies', t, op)


def nota(op, ws=None):
    ws = ws or {}
    t = f"""<h2 id="operator">Operator serwisu</h2>
<p>{_operator_html(op)}</p>
<h2 id="charakter">Charakter serwisu</h2>
<ul>
<li>kapitał to bezpłatne narzędzie informacyjne: kalkulatory, rankingi i poradniki. Wyniki mają charakter poglądowy.</li>
<li>Serwis <b>nie jest doradcą finansowym</b>, inwestycyjnym ani podatkowym i nie udziela rekomendacji.</li>
<li>Serwis <b>nie jest pośrednikiem kredytowym</b> ani agentem banku. Nie przyjmuje wniosków, nie przekazuje danych do banków i nie pobiera wynagrodzenia za polecenia.</li>
<li>Informacje o produktach <b>nie są ofertą</b> w rozumieniu art. 66 Kodeksu cywilnego. Wiążące są wyłącznie warunki banku i umowa.</li>
<li>Wskaźnik z testu zdolności kredytowej to samoocena oparta na Twoich odpowiedziach. Nie jest oceną BIK ani banku i nie gwarantuje decyzji kredytowej.</li>
</ul>
<h2 id="zrodla">Źródła danych</h2>
<p>Oprocentowanie, RRSO, prowizje i warunki pochodzą wyłącznie z oficjalnych stron internetowych banków oraz z serwisu Ministerstwa Finansów obligacjeskarbowe.pl.
Dane są aktualizowane co tydzień i oznaczone datą. Przy każdej ofercie jest link do strony źródłowej. Metodę opisuje strona <a href="../o-serwisie/#metodologia">O serwisie i metodologia</a>.</p>
<h2 id="ranking">Niezależność rankingów</h2>
<p>Kolejność w rankingach wynika wyłącznie z liczb (oprocentowanie dla oszczędności, RRSO dla kredytów). Serwis nie ma umów z bankami, nie wyświetla reklam
i nikt nie płaci za umieszczenie ani pozycję oferty.{f' Serwis utrzymuje się z dobrowolnych wpłat czytelników przez {_platformy(ws)}. Wpłaty nie dają wpływu na treść ani kolejność ofert.' if _platformy(ws) else ''}</p>
<h2 id="znaki">Znaki towarowe</h2>
<p>Nazwy banków i produktów są używane wyłącznie w celu ich identyfikacji i należą do ich właścicieli. Serwis nie jest powiązany z żadnym bankiem ani z Biurem Informacji Kredytowej S.A.</p>
<h2 id="dokumenty">Dokumenty</h2>
<ul><li><a href="../regulamin/">Regulamin serwisu</a></li><li><a href="../polityka-prywatnosci/">Polityka prywatności i cookies</a></li><li><a href="../licencje/">Licencje i prawa autorskie</a></li></ul>"""
    return _strona('nota-prawna', 'Nota prawna | kapitał',
                   'Nota prawna serwisu kapitał: operator, charakter informacji, źródła danych, niezależność rankingów i znaki towarowe.',
                   'Nota prawna', t, op)


def licencje(op):
    REPO = R.REPO
    rok = R.DZIS[:4]
    t = f"""<h2 id="serwis">Serwis „kapitał”</h2>
<p>© {rok} {_pole(op, "nazwa", "imię i nazwisko lub nazwa firmy")}. Wszelkie prawa zastrzeżone.</p>
<p>Kod źródłowy, teksty, poradniki, wygląd stron, nazwa „kapitał” i logo są chronione prawem autorskim. Publiczne repozytorium na GitHubie można przeglądać,
ale nie oznacza to udzielenia licencji na kopiowanie lub wykorzystanie kodu. Pełna treść: <a href="{REPO}/blob/main/LICENSE" rel="noopener">plik LICENSE</a>.</p>
<p>Możesz bez pytania o zgodę: korzystać z kalkulatorów, drukować wyniki, cytować krótkie fragmenty z podaniem źródła i udostępniać linki do stron serwisu.
O zgodę na inne wykorzystanie zapytaj operatora: {_pole(op, "email", "adres e-mail")}.</p>
<h2 id="czcionki">Czcionki</h2>
<p>Czcionki są udostępnione na licencji <a href="https://openfontlicense.org/" rel="noopener">SIL Open Font License 1.1</a> i hostowane na serwerze serwisu.
Licencja serwisu ich nie obejmuje.</p>
<table class="lic"><thead><tr><th>Czcionka</th><th>Prawa autorskie</th><th>Licencja</th></tr></thead><tbody>
<tr><td>Manrope</td><td>© The Manrope Project Authors</td><td>SIL OFL 1.1</td></tr>
<tr><td>JetBrains Mono</td><td>© The JetBrains Mono Project Authors</td><td>SIL OFL 1.1</td></tr>
<tr><td>Unbounded</td><td>© The Unbounded Project Authors</td><td>SIL OFL 1.1</td></tr>
</tbody></table>
<p>Treść licencji czcionek: <a href="../fonts/LICENSE-czcionki.txt">LICENSE-czcionki.txt</a>.</p>
<h2 id="dane">Dane o ofertach</h2>
<p>Informacje o oprocentowaniu, RRSO i warunkach produktów pochodzą z publicznych stron banków i należą do nich. Dane o obligacjach skarbowych pochodzą
z serwisu Ministerstwa Finansów obligacjeskarbowe.pl. Nazwy i znaki banków należą do ich właścicieli i są używane wyłącznie w celu identyfikacji produktów.</p>
<h2 id="narzedzia">Narzędzia</h2>
<p>Serwis nie używa bibliotek ani skryptów zewnętrznych w przeglądarce. Strony są generowane własnymi skryptami w języku Python, publikowane przez GitHub Pages
i aktualizowane przez GitHub Actions. Do odczytu ofert z plików PDF służy pakiet poppler-utils (licencja GPL), używany wyłącznie podczas aktualizacji i niewchodzący w skład strony.</p>"""
    return _strona('licencje', 'Licencje i prawa autorskie | kapitał',
                   'Prawa autorskie serwisu kapitał i licencje użytych elementów: czcionki na licencji SIL Open Font License, źródła danych o ofertach.',
                   'Licencje i prawa autorskie', t, op)


def generuj(root):
    op = wczytaj_operatora(root)
    al = bool(wczytaj_alerty(root)['formularz'])
    if braki(op):
        print('UWAGA: w pliku dane-operatora.txt brakuje pól: ' + ', '.join(braki(op)) +
              ' (regulamin i polityka prywatności pokazują je jako „do uzupełnienia”)', file=sys.stderr)
    ws = wczytaj_wsparcie(root)
    return op, {'regulamin': regulamin(op, al, ws), 'polityka-prywatnosci': polityka(op, al, ws, wczytaj_statystyki(root)), 'nota-prawna': nota(op, ws), 'licencje': licencje(op)}

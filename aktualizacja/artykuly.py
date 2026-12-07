"""Poradniki (artykuły pod wyszukiwarki) generowane razem z rankingami.

Liczby w przykładach są wyliczane tutaj, tymi samymi zasadami co kalkulator na stronie
(odsetki co miesiąc, zaokrąglenie do grosza), a aktualne oferty pochodzą z danych strony.
Treść jest stała, zmieniają się tylko przykłady z ofert i data aktualizacji.
"""
import json
import sys
import re

import rankingi as R
from rankingi import e, pct, zl, okres, r2

OPUBLIKOWANO = '2026-12-02'


def zlg(v):
    return zl(v, True)


# ---------- obliczenia do przykładów ----------
def harmonogram(K, n, rok, typ='rowne', nadplata=None, tryb='okres'):
    """Zwraca (suma odsetek, lista rat, liczba rat). nadplata = (po której racie, kwota)."""
    i = rok / 12
    s, ods, k, raty = K, 0.0, 0, []
    rata = r2(K * i / (1 - (1 + i) ** -n))
    while s > 0.005:
        k += 1
        o = r2(s * i)
        if typ == 'rowne':
            rr = min(rata, r2(s + o)); kap = r2(rr - o)
        else:
            kap = min(r2(K / n) if k < n else s, s); rr = r2(kap + o)
        s = r2(s - kap); ods += o; raty.append(rr)
        if nadplata and k == nadplata[0]:
            s = r2(s - nadplata[1])
            if tryb == 'rata' and n - k > 0:
                rata = r2(s * i / (1 - (1 + i) ** -(n - k)))
    return r2(ods), raty, k


def lokata_brutto(K, rok, mies, cap):
    s = K
    if cap == 0:
        return r2(K * rok * mies / 12)
    for _ in range(int(mies * cap / 12)):
        s = r2(s + r2(s * rok / cap))
    return r2(s - K)


def rrso(wyplata, raty):
    lo, hi = 0.0, 5.0
    for _ in range(200):
        x = (lo + hi) / 2
        v = sum(rr / (1 + x) ** ((k + 1) / 12) for k, rr in enumerate(raty))
        lo, hi = (x, hi) if v > wyplata else (lo, x)
    return x * 100


def liczba_pl(v, d=2):
    return f'{v:,.{d}f}'.replace(',', ' ').replace('.', ',')


# ---------- treść ----------
def artykuly(d, stan):
    of = d['oferty']
    lok = sorted([o for o in of['lokaty'] if o.get('proc') is not None and not re.search('fundusz', o.get('nazwa') or '', re.I)
                  and not (o.get('koniec') and o['koniec'] < R.DZIS)], key=lambda o: -o['proc'])
    lok_bez = [o for o in lok if not o.get('spec')]
    lok12 = [o for o in lok if 11 <= (o.get('okres_mies') or 0) <= 13]
    hip = sorted([o for o in of['hipoteczne'] if o.get('rrso') is not None], key=lambda o: o['rrso'])
    got = sorted([o for o in of['gotowkowe'] if o.get('rrso') is not None], key=lambda o: o['rrso'])
    ref = (d.get('nbp') or {}).get('stopa_ref') or {}
    ref_txt = (f'Stopa referencyjna NBP wynosi obecnie {pct(ref["wartosc"])} (od {R.data_pl(ref.get("od_kiedy"))}).'
               if ref.get('wartosc') is not None else '')
    lo = lambda o: f'{e(o.get("nazwa"))} w {e(o["bank"])}: {pct(o["proc"])} na {okres(o.get("okres_mies"))}'
    kr = lambda o: f'{e(o.get("nazwa"))} w {e(o["bank"])}: RRSO {pct(o["rrso"])}'
    A = []

    # 1. RRSO
    raty = [r2(10500 * (0.1 / 12) / (1 - (1 + 0.1 / 12) ** -12))] * 12
    x = rrso(10000, raty)
    A.append(dict(
        slug='co-to-jest-rrso', kat='Kredyt', title='Co to jest RRSO i jak porównywać kredyty',
        desc='RRSO, czyli rzeczywista roczna stopa oprocentowania: co obejmuje, czym różni się od oprocentowania i jak jej używać do porównania kredytów. Z przykładem.',
        lead='Oprocentowanie mówi tylko o odsetkach. RRSO pokazuje cały koszt kredytu w skali roku, razem z prowizją i opłatami. Dlatego to ono najlepiej nadaje się do porównań.',
        body=f"""
<h2>RRSO w jednym zdaniu</h2>
<p><b>RRSO (rzeczywista roczna stopa oprocentowania)</b> to całkowity koszt kredytu wyrażony jako procent w skali roku.
Obejmuje odsetki, prowizję, obowiązkowe ubezpieczenia i inne opłaty, które musisz ponieść, żeby dostać kredyt.
Banki muszą ją podawać w reklamach i umowach, więc pozwala porównać oferty na tych samych zasadach.</p>
<h2>Oprocentowanie a RRSO: przykład</h2>
<p>Pożyczasz <b>10 000 zł</b> na <b>12 miesięcy</b> przy oprocentowaniu <b>10%</b>. Bank dolicza <b>5% prowizji</b> do kwoty kredytu,
więc spłacasz 10 500 zł w ratach po <b>{zlg(raty[0])}</b>. Razem oddasz {zlg(sum(raty))}, czyli {zlg(sum(raty) - 10000)} więcej, niż dostałeś.</p>
<p>Oprocentowanie wynosi 10%, ale RRSO tego kredytu to około <b>{liczba_pl(x)}%</b>. Prowizja płacona za rok korzystania z pieniędzy
mocno podnosi koszt. Przy dłuższym kredycie ta sama prowizja rozkłada się na więcej lat i RRSO jest bliżej oprocentowania.</p>
<h2>Jak porównywać kredyty przy pomocy RRSO</h2>
<ul>
<li><b>Porównuj oferty dla tej samej kwoty i okresu.</b> Banki podają RRSO dla przykładu reprezentatywnego, a te przykłady się różnią.</li>
<li><b>Sprawdź całkowitą kwotę do zapłaty.</b> To najprostsza miara: ile oddasz łącznie.</li>
<li><b>Uważaj na ubezpieczenia.</b> Jeśli ubezpieczenie jest dobrowolne, nie musi być w RRSO, a i tak może podnieść koszt.</li>
<li><b>Przy hipotece</b> RRSO zależy od wkładu własnego, ubezpieczeń i tego, czy masz konto w banku. Przy stałej stopie obejmuje też założenia na okres po jej zakończeniu.</li>
</ul>
<h2>Najniższe RRSO w naszym zestawieniu</h2>
<ul>
{f'<li>Kredyt gotówkowy: {kr(got[0])}.</li>' if got else ''}
{f'<li>Kredyt hipoteczny: {kr(hip[0])}.</li>' if hip else ''}
</ul>
<p>Pełne zestawienia: <a href="../../kredyty-gotowkowe/">ranking kredytów gotówkowych</a> i <a href="../../kredyty-hipoteczne/">ranking kredytów hipotecznych</a>.</p>""",
        cta=('../../#kredyt', 'Policz RRSO swojego kredytu'),
        faq=[('Czy niższe oprocentowanie oznacza tańszy kredyt?', 'Nie zawsze. Kredyt z niskim oprocentowaniem i wysoką prowizją może być droższy. Dlatego porównuje się RRSO i całkowitą kwotę do zapłaty.'),
             ('Co wchodzi w RRSO?', 'Odsetki, prowizja, obowiązkowe ubezpieczenia i inne opłaty wymagane do uzyskania kredytu. Nie wchodzą w nią np. opłaty za opóźnienia w spłacie.')]))

    # 2. Rata kredytu
    K, n, rr_ = 300000, 300, 0.07
    o_r, R_r, _ = harmonogram(K, n, rr_)
    A.append(dict(
        slug='jak-obliczyc-rate-kredytu', kat='Kredyt', title='Jak obliczyć ratę kredytu: wzór i przykład',
        desc='Wzór na ratę kredytu (raty równe), wyjaśnienie krok po kroku i przykład dla kredytu 300 000 zł na 25 lat. Ile wynosi rata i ile zapłacisz odsetek.',
        lead='Ratę kredytu policzysz jednym wzorem. Pokazujemy go krok po kroku na przykładzie hipoteki na 300 000 zł.',
        body=f"""
<h2>Wzór na ratę równą</h2>
<p>Większość kredytów spłaca się w <b>ratach równych</b> (annuitetowych). Rata wynosi:</p>
<p class="wzor">rata = K × i ÷ (1 − (1 + i)<sup>−n</sup>)</p>
<ul>
<li><b>K</b>: kwota kredytu (razem z prowizją, jeśli bank ją dolicza),</li>
<li><b>i</b>: oprocentowanie roczne podzielone przez 12 (np. 7% → 0,07 ÷ 12 ≈ 0,005833),</li>
<li><b>n</b>: liczba rat (25 lat = 300 miesięcy).</li>
</ul>
<h2>Przykład: 300 000 zł na 25 lat przy 7%</h2>
<p>Po podstawieniu do wzoru rata wynosi <b>{zlg(R_r[0])}</b>. W pierwszej racie odsetki to {zlg(r2(K * rr_ / 12))},
a tylko {zlg(r2(R_r[0] - r2(K * rr_ / 12)))} zmniejsza dług. Z każdym miesiącem ta proporcja się odwraca.</p>
<p>Przez 25 lat zapłacisz <b>{zlg(o_r)} odsetek</b>, czyli więcej niż wynosi sam kredyt. Razem oddasz {zlg(r2(K + o_r))}.</p>
<h2>Co zmienia wysokość raty</h2>
<ul>
<li><b>Okres:</b> dłuższy kredyt to niższa rata, ale wyraźnie wyższa suma odsetek.</li>
<li><b>Oprocentowanie:</b> przy zmiennej stopie rata zmienia się razem ze wskaźnikiem (np. WIBOR). {ref_txt}</li>
<li><b>Rodzaj rat:</b> raty malejące zaczynają się wyżej, ale łącznie kosztują mniej. Porównanie znajdziesz w poradniku <a href="../raty-rowne-czy-malejace/">raty równe czy malejące</a>.</li>
</ul>
<p>Bank liczy odsetki według liczby dni w miesiącu, więc jego rata może się różnić o kilka złotych. Wzór i kalkulator dają bardzo dobre przybliżenie.</p>""",
        cta=('../../#kredyt', 'Policz ratę w kalkulatorze'),
        faq=[('Jak obliczyć ratę kredytu bez kalkulatora?', 'Podziel oprocentowanie roczne przez 12 (i), policz liczbę rat (n) i podstaw do wzoru: rata = K × i ÷ (1 − (1 + i) do potęgi −n).'),
             ('Dlaczego na początku spłacam głównie odsetki?', 'Odsetki liczy się od pozostałego długu. Na początku dług jest największy, więc odsetki też. Z każdą ratą dług maleje, a większa część raty spłaca kapitał.')]))

    # 3. Raty równe czy malejące
    o_m, R_m, _ = harmonogram(K, n, rr_, 'malejace')
    A.append(dict(
        slug='raty-rowne-czy-malejace', kat='Kredyt', title='Raty równe czy malejące: które wybrać?',
        desc='Porównanie rat równych i malejących na przykładzie kredytu 300 000 zł na 25 lat: wysokość pierwszej raty, suma odsetek i dla kogo który wariant.',
        lead='Raty malejące kosztują mniej, ale na początku są wyraźnie wyższe. Sprawdź, ile wynosi różnica na konkretnym przykładzie.',
        body=f"""
<h2>Czym się różnią</h2>
<p><b>Raty równe</b> są przez cały czas takie same (przy niezmienionym oprocentowaniu). Na początku składają się głównie z odsetek.</p>
<p><b>Raty malejące</b> mają stałą część kapitałową, a odsetki liczone są od malejącego długu. Dlatego pierwsza rata jest najwyższa, a każda kolejna niższa.</p>
<h2>Przykład: 300 000 zł na 25 lat przy 7%</h2>
<div class="tbl"><table>
<tr><th></th><th>Raty równe</th><th>Raty malejące</th></tr>
<tr><td>Pierwsza rata</td><td>{zlg(R_r[0])}</td><td>{zlg(R_m[0])}</td></tr>
<tr><td>Ostatnia rata</td><td>{zlg(R_r[-1])}</td><td>{zlg(R_m[-1])}</td></tr>
<tr><td>Suma odsetek</td><td>{zlg(o_r)}</td><td>{zlg(o_m)}</td></tr>
</table></div>
<p>Raty malejące są tu tańsze o <b>{zlg(r2(o_r - o_m))}</b>, ale pierwsza rata jest wyższa o {zlg(r2(R_m[0] - R_r[0]))}.</p>
<h2>Co wybrać</h2>
<ul>
<li><b>Raty malejące</b> opłacają się, jeśli stać Cię na wyższą ratę na początku. Bank liczy zdolność kredytową od pierwszej, najwyższej raty, więc możesz dostać mniejszy kredyt.</li>
<li><b>Raty równe</b> są przewidywalne i łatwiejsze dla domowego budżetu. Część różnicy w kosztach odrobisz, nadpłacając kredyt, gdy masz wolne pieniądze.</li>
</ul>""",
        cta=('../../#raty-rowne-czy-malejace', 'Porównaj oba rodzaje rat dla swojego kredytu'),
        faq=[('Czy można zmienić raty równe na malejące?', 'Wiele banków na to pozwala w trakcie spłaty, czasem za opłatą lub po aneksie do umowy. Zapytaj swój bank.'),
             ('Które raty są tańsze?', 'Malejące, bo kapitał spłaca się szybciej i odsetki liczone są od mniejszego długu.')]))

    # 4. Nadpłata
    o1, _, k1 = harmonogram(K, n, rr_, nadplata=(12, 20000), tryb='okres')
    o2, R2, _ = harmonogram(K, n, rr_, nadplata=(12, 20000), tryb='rata')
    A.append(dict(
        slug='nadplata-kredytu', kat='Kredyt', title='Nadpłata kredytu: skrócić okres czy zmniejszyć ratę?',
        desc='Ile daje nadpłata kredytu hipotecznego i co wybrać: krótszy okres czy niższą ratę. Przykład z wyliczeniem oszczędności na odsetkach.',
        lead='Każda nadpłata zmniejsza dług i odsetki. Od Twojego wyboru zależy, czy zyskasz krótszy kredyt, czy niższą ratę, i ile zaoszczędzisz.',
        body=f"""
<h2>Przykład: 20 000 zł nadpłaty po roku</h2>
<p>Kredyt <b>300 000 zł</b> na <b>25 lat</b> przy <b>7%</b>, raty równe po {zlg(R_r[0])}. Bez nadpłat odsetki wyniosą {zlg(o_r)}.
Po 12 ratach nadpłacasz jednorazowo <b>20 000 zł</b>:</p>
<div class="tbl"><table>
<tr><th></th><th>Krótszy okres</th><th>Niższa rata</th></tr>
<tr><td>Rata po nadpłacie</td><td>{zlg(R_r[0])} (bez zmian)</td><td>{zlg(R2[12])}</td></tr>
<tr><td>Koniec spłaty</td><td>po {k1} ratach, {n - k1} mies. wcześniej</td><td>po {n} ratach</td></tr>
<tr><td>Oszczędność na odsetkach</td><td><b>{zlg(r2(o_r - o1))}</b></td><td><b>{zlg(r2(o_r - o2))}</b></td></tr>
</table></div>
<p>Skrócenie okresu daje zwykle dużo większą oszczędność, bo dalej spłacasz wysoką ratę, a dług znika szybciej.
Niższa rata daje za to oddech w budżecie i bezpieczeństwo na gorsze czasy.</p>
<h2>Na co uważać</h2>
<ul>
<li><b>Opłata za wcześniejszą spłatę.</b> Przy kredycie hipotecznym ze zmienną stopą bank może ją pobrać tylko w pierwszych 3 latach, a przepisy ograniczają jej wysokość. Sprawdź swoją umowę.</li>
<li><b>Poduszka finansowa.</b> Nie nadpłacaj wszystkich oszczędności. Pieniądze w kredycie trudno odzyskać.</li>
<li><b>Lokata zamiast nadpłaty?</b> Nadpłata „zarabia” tyle, ile wynosi oprocentowanie kredytu, bez podatku. Lokata musiałaby dawać więcej po podatku Belki, co zdarza się rzadko.
Najlepsza lokata roczna w naszym zestawieniu: {lo(lok12[0]) if lok12 else 'brak danych'}.</li>
</ul>""",
        cta=('../../#nadplata-czy-lokata', 'Sprawdź: nadpłata czy lokata'),
        faq=[('Co się bardziej opłaca: skrócenie okresu czy zmniejszenie raty?', 'Pod względem odsetek zwykle skrócenie okresu. Zmniejszenie raty jest lepsze, gdy zależy Ci na niższych miesięcznych wydatkach.'),
             ('Czy bank może pobrać opłatę za nadpłatę?', 'Przy hipotece ze zmienną stopą tylko w pierwszych 3 latach i w ograniczonej wysokości. Przy stałej stopie zasady są inne, szczegóły są w umowie.')]))

    # 5. Kapitalizacja
    kap = {m: lokata_brutto(10000, 0.06, 12, m) for m in (12, 4, 1)}
    A.append(dict(
        slug='kapitalizacja-odsetek', kat='Oszczędzanie', title='Kapitalizacja odsetek: miesięczna, kwartalna czy roczna?',
        desc='Czym jest kapitalizacja odsetek na lokacie i koncie oszczędnościowym, ile daje kapitalizacja miesięczna w porównaniu z roczną i jak działa procent składany.',
        lead='Kapitalizacja to moment, w którym odsetki dopisywane są do kapitału i same zaczynają zarabiać. Im częściej, tym lepiej, ale różnice są mniejsze, niż sugerują reklamy.',
        body=f"""
<h2>Jak działa kapitalizacja</h2>
<p>Bank nalicza odsetki codziennie, ale dopisuje je do kapitału w ustalonych momentach: co miesiąc, co kwartał, co rok albo na koniec lokaty.
Po dopisaniu odsetki zaczynają zarabiać kolejne odsetki. To właśnie <b>procent składany</b>.</p>
<h2>Przykład: 10 000 zł na rok przy 6%</h2>
<div class="tbl"><table>
<tr><th>Kapitalizacja</th><th>Odsetki przed podatkiem</th></tr>
<tr><td>Miesięczna</td><td>{zlg(kap[12])}</td></tr>
<tr><td>Kwartalna</td><td>{zlg(kap[4])}</td></tr>
<tr><td>Roczna lub na koniec</td><td>{zlg(kap[1])}</td></tr>
</table></div>
<p>Na rok różnica to kilkanaście złotych. Liczy się przede wszystkim wysokość oprocentowania i to, czy dotyczy całej kwoty i całego okresu.
W rzeczywistości od każdej dopisanej kwoty bank pobiera jeszcze podatek Belki, więc zysk będzie niższy (patrz <a href="../podatek-belki/">podatek Belki</a>).</p>
<h2>Kiedy kapitalizacja ma znaczenie</h2>
<ul>
<li><b>W długim terminie.</b> Przez 20 lat różnica między kapitalizacją miesięczną a roczną robi się wyraźna. Sprawdzisz to na wykresie procentu składanego w kalkulatorze lokaty.</li>
<li><b>Przy krótkich lokatach promocyjnych</b> odsetki i tak dopisuje się zwykle na koniec, więc kapitalizacja nie ma znaczenia. Ważniejsze są limit kwoty i warunki.</li>
</ul>""",
        cta=('../../#lokata', 'Policz zysk z lokaty przy różnej kapitalizacji'),
        faq=[('Która kapitalizacja jest najlepsza?', 'Przy tym samym oprocentowaniu najkorzystniejsza jest najczęstsza, czyli dzienna lub miesięczna. Różnice w ciągu roku są jednak niewielkie.'),
             ('Co to jest procent składany?', 'Zarabianie odsetek od wcześniej dopisanych odsetek. Im dłużej oszczędzasz, tym większy ma wpływ na wynik.')]))

    # 6. Podatek Belki
    A.append(dict(
        slug='podatek-belki', kat='Oszczędzanie', title='Podatek Belki: ile wynosi i jak go policzyć',
        desc='Podatek Belki od lokat i kont oszczędnościowych: stawka 19%, kto go pobiera, jak policzyć zysk na rękę i kiedy można go uniknąć.',
        lead='Od odsetek z lokaty bank automatycznie potrąca 19% podatku. Pokazujemy, jak policzyć zysk na rękę.',
        body=f"""
<h2>Co to jest podatek Belki</h2>
<p>To potoczna nazwa <b>podatku od zysków kapitałowych</b>. Od odsetek z lokat i kont oszczędnościowych wynosi <b>19%</b>.
Pobiera go bank w chwili dopisania odsetek, więc nie musisz niczego wykazywać w zeznaniu podatkowym.</p>
<h2>Przykład</h2>
<p>Wpłacasz <b>10 000 zł</b> na lokatę roczną oprocentowaną na <b>5%</b>, z wypłatą odsetek na koniec.</p>
<ul>
<li>Odsetki przed podatkiem: 10 000 zł × 5% = <b>500,00 zł</b>,</li>
<li>podatek Belki: 500 zł × 19% = <b>95,00 zł</b>,</li>
<li>zysk na rękę: <b>405,00 zł</b>.</li>
</ul>
<p>Po podatku lokata 5% daje więc realnie około 4,05% w skali roku. Przy lokacie krótszej niż rok odsetki liczy się proporcjonalnie do okresu:
lokata na 3 miesiące przy 5% daje przed podatkiem 125 zł od 10 000 zł, a nie 500 zł.</p>
<h2>Czy można go uniknąć?</h2>
<ul>
<li>Odsetki na kontach <b>IKE i IKZE</b> podlegają osobnym zasadom podatkowym.</li>
<li>Przy oddziałach banków zagranicznych może obowiązywać podatek tego kraju. W naszym zestawieniu część lokat Raiffeisen Digital Bank ma podany podatek austriacki 25%, chyba że złożysz zaświadczenie o rezydencji podatkowej.</li>
</ul>
<p>Ranking <a href="../../najlepsze-lokaty/">najlepszych lokat</a> pokazuje przy każdej ofercie zysk na rękę już po podatku.</p>""",
        cta=('../../#lokata', 'Policz zysk z lokaty po podatku'),
        faq=[('Ile wynosi podatek Belki?', '19% od odsetek z lokat i kont oszczędnościowych.'),
             ('Czy podatek Belki trzeba rozliczyć w PIT?', 'Od odsetek bankowych nie. Bank pobiera go sam przy dopisaniu odsetek.')]))

    # 7. Jak wybrać lokatę
    top = ''.join(f'<li>{lo(o)}{" (" + e(o.get("warunki")) + ")" if o.get("spec") and o.get("warunki") else ""}</li>' for o in lok[:3])
    A.append(dict(
        slug='jak-wybrac-lokate', kat='Oszczędzanie', title='Jak wybrać dobrą lokatę: 7 rzeczy do sprawdzenia',
        desc='Na co patrzeć, wybierając lokatę: oprocentowanie po podatku, limit kwoty, warunki promocji, nowe środki, zerwanie lokaty i gwarancja BFG. Z aktualnymi przykładami.',
        lead='Najwyższe oprocentowanie w reklamie to dopiero początek. Sprawdź limit kwoty, warunki i to, ile naprawdę zostanie Ci po podatku.',
        body=f"""
<h2>Lista kontrolna</h2>
<ol>
<li><b>Oprocentowanie w skali roku.</b> Lokata na 3 miesiące przy 6% nie daje 6% od kwoty, tylko około jednej czwartej tego.</li>
<li><b>Limit kwoty.</b> Promocyjne stawki często dotyczą tylko np. do 25 000 lub 50 000 zł.</li>
<li><b>Nowe środki.</b> Wiele promocji obejmuje tylko pieniądze, których nie było wcześniej w banku.</li>
<li><b>Nowi klienci.</b> Najlepsze stawki bywają tylko dla osób bez konta w banku lub wymagają założenia konta i wpływów.</li>
<li><b>Zerwanie lokaty.</b> Zwykle tracisz wtedy całość lub większość odsetek. Dopasuj okres do tego, kiedy będziesz potrzebować pieniędzy.</li>
<li><b>Odnowienie.</b> Po końcu promocji lokata może się odnowić na niższym oprocentowaniu.</li>
<li><b>Bezpieczeństwo.</b> Depozyty w polskich bankach są gwarantowane przez BFG do równowartości 100 000 euro na osobę w jednym banku.</li>
</ol>
<h2>Najwyżej oprocentowane lokaty teraz</h2>
<ul>{top}</ul>
{f'<p>Bez specjalnych warunków najwyżej: {lo(lok_bez[0])}.</p>' if lok_bez else ''}
<p>Pełna lista z zyskiem na rękę: <a href="../../najlepsze-lokaty/">ranking lokat</a>.</p>""",
        cta=('../../#oferty', 'Porównaj lokaty i policz zysk'),
        faq=[('Czy lokata jest bezpieczna?', 'Depozyty w bankach działających w Polsce są objęte gwarancją do równowartości 100 000 euro na osobę w jednym banku. W oddziałach banków zagranicznych chroni je system gwarancyjny kraju, z którego pochodzi bank.'),
             ('Co się stanie, gdy zerwę lokatę?', 'Najczęściej bank wypłaca cały wpłacony kapitał, ale bez odsetek albo z ich niewielką częścią. Szczegóły są w regulaminie lokaty.')]))

    # 8. Stała czy zmienna
    A.append(dict(
        slug='stala-czy-zmienna-stopa', kat='Kredyt', title='Stała czy zmienna stopa procentowa kredytu?',
        desc='Kredyt hipoteczny ze stałą czy zmienną stopą: jak działają, co się dzieje po okresie stopy stałej, kiedy który wariant się opłaca i jak sprawdzić ryzyko.',
        lead='Stała stopa daje spokój na kilka lat, zmienna może być tańsza, gdy stopy spadają. Nikt nie zna przyszłości, więc warto sprawdzić oba scenariusze.',
        body=f"""
<h2>Jak działają</h2>
<p><b>Stała stopa</b> obowiązuje przez określony czas, zwykle 5 lub więcej lat. Rata się w tym czasie nie zmienia, niezależnie od decyzji NBP.
Po tym okresie bank proponuje nową stałą stopę albo kredyt przechodzi na zmienną.</p>
<p><b>Zmienna stopa</b> to suma wskaźnika referencyjnego (najczęściej WIBOR, w nowszych umowach także wskaźniki, które mają go zastąpić) i marży banku.
Wskaźnik zmienia się razem ze stopami procentowymi, marża zwykle jest stała przez cały kredyt. {ref_txt}</p>
<h2>Kiedy który wariant</h2>
<ul>
<li><b>Stała</b>, jeśli budżet nie wytrzyma wyższej raty albo zależy Ci na przewidywalności.</li>
<li><b>Zmienna</b>, jeśli masz zapas w budżecie i spodziewasz się spadku stóp. Pamiętaj, że rata może też wzrosnąć.</li>
<li>Zawsze sprawdź, <b>jak wzrośnie rata przy stopach wyższych o 2–3 punkty procentowe</b>. Banki i nadzór finansowy też biorą to pod uwagę przy zdolności kredytowej.</li>
</ul>
<h2>Najtańsze hipoteki w naszym zestawieniu</h2>
<ul>{''.join(f'<li>{kr(o)}{" (" + e(o.get("rodzaj")) + ")" if o.get("rodzaj") else ""}</li>' for o in hip[:3])}</ul>
<p>Pełne zestawienie: <a href="../../kredyty-hipoteczne/">ranking kredytów hipotecznych</a>.</p>""",
        cta=('../../#stala-czy-zmienna', 'Porównaj stałą i zmienną stopę'),
        faq=[('Co się dzieje po zakończeniu okresu stałej stopy?', 'Bank proponuje nową stałą stopę na kolejny okres albo kredyt przechodzi na oprocentowanie zmienne, zgodnie z umową.'),
             ('Czy można zmienić stopę zmienną na stałą?', 'Zwykle tak, aneksem do umowy, jeśli bank ma taką ofertę dla obecnych klientów.')]))
    # 9. Konto oszczędnościowe czy lokata
    kon = sorted([o for o in of.get('konta', []) if o.get('proc') is not None and not (o.get('koniec') and o['koniec'] < R.DZIS)],
                 key=lambda o: -o['proc'])
    zk = R.zysk_konta({'proc': 5.0, 'max': None, 'okres_promocji_mies': 3, 'proc_po': 2.0}, 10000)
    zl_ = r2(lokata_brutto(10000, 0.045, 12, 0) * 0.81)
    ko = lambda o: (f'{e(o.get("nazwa"))} w {e(o["bank"])}: {pct(o["proc"])}' + (f' do {zl(o["max"])}' if o.get('max') else '')
                    + (f' przez {okres(o["okres_promocji_mies"])}' if o.get('okres_promocji_mies') else ''))
    A.append(dict(
        slug='konto-oszczednosciowe-czy-lokata', kat='Oszczędzanie', title='Konto oszczędnościowe czy lokata: co wybrać?',
        desc='Konto oszczędnościowe czy lokata: różnice w oprocentowaniu, dostępie do pieniędzy, promocjach i podatku. Przykład z wyliczeniem zysku i aktualne oferty.',
        lead='Konto oszczędnościowe daje swobodę, lokata pewność stawki. Pokazujemy, kiedy które się opłaca i jak porównać je uczciwie.',
        body=f"""
<h2>Najważniejsze różnice</h2>
<div class="tbl"><table>
<tr><th></th><th>Konto oszczędnościowe</th><th>Lokata</th></tr>
<tr><td>Dostęp do pieniędzy</td><td>w każdej chwili</td><td>po końcu okresu</td></tr>
<tr><td>Wypłata przed czasem</td><td>bez utraty odsetek</td><td>zwykle utrata odsetek</td></tr>
<tr><td>Oprocentowanie</td><td>bank może je zmienić w każdej chwili</td><td>stałe przez cały okres</td></tr>
<tr><td>Kapitalizacja</td><td>zwykle co miesiąc</td><td>zwykle na koniec</td></tr>
</table></div>
<h2>Przykład: 10 000 zł na rok</h2>
<p>Konto z promocją <b>5% przez 3 miesiące</b>, potem <b>2%</b>, daje po roku około <b>{zlg(zk)}</b> na rękę (kapitalizacja miesięczna, po podatku Belki).
Lokata roczna na <b>4,5%</b> daje <b>{zlg(zl_)}</b> na rękę. Wysoka stawka promocyjna na koncie trwa krótko, więc wynik zależy głównie od tego, co dzieje się po promocji.</p>
<h2>Kiedy co wybrać</h2>
<ul>
<li><b>Konto oszczędnościowe</b> na poduszkę finansową i pieniądze, których możesz potrzebować w każdej chwili.</li>
<li><b>Lokata</b> na pieniądze, których na pewno nie ruszysz przez określony czas, zwłaszcza gdy spodziewasz się spadku stóp procentowych.</li>
<li>Często najlepiej <b>połączyć oba</b>: część na koncie, część na lokatach o różnych terminach.</li>
</ul>
<h2>Najwyżej oprocentowane konta teraz</h2>
<ul>{''.join(f'<li>{ko(o)}</li>' for o in kon[:3]) or '<li>Zestawienie kont pojawi się po najbliższej aktualizacji danych.</li>'}</ul>
<p>Najlepsza lokata roczna: {lo(lok12[0]) if lok12 else 'brak danych'}. Pełne zestawienia: <a href="../../najlepsze-konta-oszczednosciowe/">konta oszczędnościowe</a> i <a href="../../najlepsze-lokaty/">lokaty</a>.</p>""",
        cta=('../../#oferty', 'Porównaj konta i lokaty'),
        faq=[('Czy na koncie oszczędnościowym płaci się podatek Belki?', 'Tak, 19% od odsetek. Bank pobiera go przy każdym dopisaniu odsetek, zwykle co miesiąc.'),
             ('Czy pieniądze na koncie oszczędnościowym są bezpieczne?', 'Tak samo jak na lokacie: w polskich bankach chroni je gwarancja BFG do równowartości 100 000 euro na osobę w jednym banku.')]))

    # 10. Obligacje skarbowe
    obl = sorted([o for o in of.get('obligacje', []) if o.get('proc') is not None], key=lambda o: (o.get('okres_mies') or 0))
    ob = lambda o: (f'{e(o.get("nazwa"))}: {pct(o["proc"])} w pierwszym okresie'
                    + (f', dalej {e(o["oprocentowanie_dalej"])}' if o.get('oprocentowanie_dalej') else ''))
    A.append(dict(
        slug='obligacje-skarbowe-ktore-wybrac', kat='Oszczędzanie', title='Obligacje skarbowe: jak działają i które wybrać',
        desc='Obligacje oszczędnościowe Skarbu Państwa (OTS, ROR, DOR, TOS, COI, EDO, ROS, ROD): rodzaje oprocentowania, wcześniejszy wykup, podatek i porównanie z lokatą.',
        lead='Obligacje skarbowe to pożyczka dla państwa. Różnią się okresem i sposobem liczenia odsetek: stałe, zależne od stóp NBP albo od inflacji.',
        body=f"""
<h2>Trzy rodzaje oprocentowania</h2>
<ul>
<li><b>Stałe</b> (np. OTS, TOS): znasz zysk od razu, jak na lokacie.</li>
<li><b>Zmienne, zależne od stóp NBP</b> (np. ROR, DOR): rosną i spadają razem ze stopą referencyjną. {ref_txt}</li>
<li><b>Indeksowane inflacją</b> (np. COI, EDO oraz rodzinne ROS i ROD): w pierwszym okresie stała stawka, potem inflacja plus marża. Chronią oszczędności przed inflacją.</li>
</ul>
<h2>Na co zwrócić uwagę</h2>
<ul>
<li><b>Odsetki:</b> część obligacji wypłaca je co miesiąc lub co rok, inne dopisują je do kapitału (procent składany) i wypłacają przy wykupie.</li>
<li><b>Wcześniejszy wykup:</b> możliwy, ale za opłatą od każdej obligacji. Przy krótkim trzymaniu długich obligacji opłata może zjeść większość zysku.</li>
<li><b>Podatek Belki 19%</b> od odsetek, chyba że kupujesz obligacje w ramach IKE lub IKZE.</li>
<li><b>Obligacje rodzinne</b> (ROS, ROD) są tylko dla beneficjentów programu Rodzina 800+.</li>
<li><b>Bezpieczeństwo:</b> wykup gwarantuje Skarb Państwa. Obligacji nie obejmuje gwarancja BFG, bo nie są depozytem bankowym.</li>
</ul>
<h2>Obligacje w sprzedaży teraz</h2>
<ul>{''.join(f'<li>{ob(o)}</li>' for o in obl) or '<li>Zestawienie obligacji pojawi się po najbliższej aktualizacji danych.</li>'}</ul>
<h2>Obligacje czy lokata?</h2>
<p>Na krótki okres lokata lub konto oszczędnościowe bywa prostsze i równie dobre. Na kilka lat obligacje indeksowane inflacją dają ochronę przed wzrostem cen,
której lokata nie daje. Porównaj aktualne stawki: <a href="../../obligacje-skarbowe/">obligacje skarbowe</a> i <a href="../../najlepsze-lokaty/">lokaty</a>.</p>""",
        cta=('../../#oferty', 'Zobacz obligacje i lokaty'),
        faq=[('Gdzie kupić obligacje skarbowe?', 'Przez oficjalny serwis obligacji skarbowych i u ich dystrybutorów, m.in. w PKO BP. Jedna obligacja kosztuje 100 zł.'),
             ('Czy można stracić na obligacjach skarbowych?', 'Przy trzymaniu do wykupu nie tracisz wpłaconych pieniędzy. Przy wcześniejszym wykupie opłata może być wyższa niż dotychczasowe odsetki, ale jest ograniczona zasadami emisji.')]))

    # 11. Kredyt konsolidacyjny
    k36, Rk, _ = harmonogram(40000, 36, 0.14)
    c36, Rc, _ = harmonogram(40000, 36, 0.09)
    c72, Rc72, _ = harmonogram(40000, 72, 0.09)
    kons = sorted([o for o in of.get('konsolidacyjne', []) if o.get('rrso') is not None and not (o.get('koniec') and o['koniec'] < R.DZIS)],
                  key=lambda o: o['rrso'])
    A.append(dict(
        slug='kredyt-konsolidacyjny', kat='Kredyt', title='Kredyt konsolidacyjny: kiedy się opłaca?',
        desc='Kredyt konsolidacyjny: jak działa, kiedy obniża koszty, a kiedy tylko ratę. Przykład wyliczenia dla 40 000 zł długu i aktualne oferty banków.',
        lead='Konsolidacja łączy kilka kredytów, kart i pożyczek w jeden. Niższa rata nie zawsze oznacza oszczędność, wszystko zależy od oprocentowania i okresu.',
        body=f"""
<h2>Jak działa konsolidacja</h2>
<p>Nowy bank spłaca Twoje dotychczasowe zobowiązania, a Ty spłacasz jeden kredyt. Zyskujesz jedną ratę i jeden termin, a często też niższe oprocentowanie.</p>
<h2>Przykład: 40 000 zł długu</h2>
<p>Masz kilka kredytów i kart na łącznie <b>40 000 zł</b>, średnio oprocentowanych na <b>14%</b>, do spłaty w 3 lata:</p>
<div class="tbl"><table>
<tr><th></th><th>Rata</th><th>Suma odsetek</th></tr>
<tr><td>Obecne zobowiązania, 14%, 3 lata</td><td>{zlg(Rk[0])}</td><td>{zlg(k36)}</td></tr>
<tr><td>Konsolidacja 9%, 3 lata</td><td>{zlg(Rc[0])}</td><td><b>{zlg(c36)}</b></td></tr>
<tr><td>Konsolidacja 9%, 6 lat</td><td><b>{zlg(Rc72[0])}</b></td><td>{zlg(c72)}</td></tr>
</table></div>
<p>Przy tym samym okresie konsolidacja oszczędza {zlg(r2(k36 - c36))} odsetek. Wydłużenie do 6 lat prawie o połowę obniża ratę,
ale odsetki rosną do {zlg(c72)}, czyli więcej niż przy obecnych kredytach.</p>
<h2>Kiedy się opłaca</h2>
<ul>
<li>Gdy <b>RRSO konsolidacji jest niższe</b> niż średni koszt obecnych zobowiązań (szczególnie kart kredytowych i chwilówek).</li>
<li>Gdy potrzebujesz <b>niższej raty</b>, żeby bezpiecznie spłacać. Pamiętaj wtedy o wyższym koszcie całkowitym.</li>
<li>Sprawdź <b>prowizję i ubezpieczenie</b> nowego kredytu oraz opłaty za wcześniejszą spłatę starych.</li>
</ul>
<h2>Najniższe RRSO kredytów konsolidacyjnych</h2>
<ul>{''.join(f'<li>{kr(o)}</li>' for o in kons[:3]) or '<li>Brak danych.</li>'}</ul>
<p>Pełne zestawienie: <a href="../../kredyty-konsolidacyjne/">ranking kredytów konsolidacyjnych</a>.</p>""",
        cta=('../../#kredyt', 'Policz ratę i koszt konsolidacji'),
        faq=[('Czy kredyt konsolidacyjny obniża ratę?', 'Zwykle tak, bo bank rozkłada dług na dłuższy okres. Dłuższy okres oznacza jednak zwykle wyższą sumę odsetek.'),
             ('Co można skonsolidować?', 'Najczęściej kredyty gotówkowe, karty kredytowe, limity w koncie i pożyczki ratalne. Część banków pozwala też dobrać dodatkową gotówkę.')]))

    # 12. EDO czy lokata (aktualne stawki; scenariusze inflacji są wyraźnie oznaczone jako założenia)
    edo = next((o for o in of.get('obligacje', []) if o.get('symbol') == 'EDO' and o.get('proc') is not None), None)
    coi = next((o for o in of.get('obligacje', []) if o.get('symbol') == 'COI' and o.get('proc') is not None), None)
    l12 = [o for o in lok12 if not o.get('spec')] or lok12
    K = 10000
    if edo and l12:
        pe, me, fee = edo['proc'] / 100, (edo.get('marza') or 0) / 100, edo.get('oplata') or 0
        szt = K // 100
        ods1 = r2(K * pe); opl1 = min(ods1, szt * fee); edo1 = r2((ods1 - opl1) * 0.81)
        pl = l12[0]['proc'] / 100
        lok1 = r2(K * pl * 0.81)
        wiersze = []
        for inf in (0.02, 0.03, 0.05):
            v = K * (1 + pe)
            for _ in range(9):
                v *= 1 + inf + me
            edo10 = r2((v - K) * 0.81)
            vl = K
            for _ in range(10):
                vl += r2(vl * pl * 0.81)
            wiersze.append(f'<tr><td>inflacja {pct(inf * 100)} rocznie</td><td>{zlg(edo10)}</td><td>{zlg(r2(vl - K))}</td></tr>')
        tresc_edo = f"""
<h2>Aktualne stawki</h2>
<ul>
<li><b>{e(edo["nazwa"])}</b> (seria {e(edo.get("seria") or "")}): {pct(edo["proc"])} w pierwszym roku, potem inflacja + {pct(edo.get("marza") or 0)}. Odsetki kapitalizowane co rok, wypłata po 10 latach. Opłata za wcześniejszy wykup: {zlg(fee)} od obligacji (100 zł).</li>
{f'<li><b>{e(coi["nazwa"])}</b>: {pct(coi["proc"])} w pierwszym roku, potem inflacja + {pct(coi.get("marza") or 0)}, odsetki wypłacane co roku.</li>' if coi else ''}
<li><b>Najlepsza lokata roczna bez specjalnych warunków</b>: {lo(l12[0])}.</li>
</ul>
<h2>Na rok: {zlg(K)}</h2>
<div class="tbl"><table>
<tr><th></th><th>Na rękę po roku</th></tr>
<tr><td>Lokata roczna {pct(l12[0]["proc"])}</td><td>{zlg(lok1)}</td></tr>
<tr><td>EDO wykupione po roku (minus opłata {zlg(szt * fee)})</td><td>{zlg(edo1)}</td></tr>
</table></div>
<p>Na krótko EDO zwykle przegrywa: opłata za wcześniejszy wykup zjada część odsetek. Jeśli pieniądze mogą być potrzebne w ciągu roku lub dwóch,
lepsza jest lokata, konto oszczędnościowe albo krótkie obligacje.</p>
<h2>Na 10 lat: {zlg(K)}</h2>
<p>Tu wynik zależy od inflacji, której nikt nie zna z góry. Poniżej trzy <b>przykładowe założenia</b> (to nie prognoza). Dla lokaty zakładamy,
że przez 10 lat odnawiasz ją na obecnych warunkach ({pct(l12[0]["proc"])}), co w praktyce jest mało prawdopodobne: oprocentowanie lokat zmienia się razem ze stopami NBP.</p>
<div class="tbl"><table>
<tr><th>Założenie</th><th>EDO na rękę</th><th>Lokata na rękę</th></tr>
{''.join(wiersze)}
</table></div>
<p>EDO chroni przed inflacją: im wyższa inflacja, tym wyższe odsetki. Przy lokacie realna wartość oszczędności może spadać, gdy inflacja jest wyższa niż oprocentowanie.</p>"""
    else:
        tresc_edo = '<p>Aktualne zestawienie EDO i lokat pojawi się po najbliższej aktualizacji danych.</p>'
    A.append(dict(
        slug='obligacje-edo-czy-lokata', kat='Oszczędzanie', title='Obligacje EDO czy lokata: co się bardziej opłaca?',
        desc='EDO czy lokata? Porównanie na aktualnych stawkach: zysk po roku i po 10 latach dla 10 000 zł, opłata za wcześniejszy wykup, inflacja i podatek Belki.',
        lead='Obligacje EDO dają ochronę przed inflacją na 10 lat, a lokata elastyczność. Policzyliśmy, co daje więcej na rękę po roku i po 10 latach, na dzisiejszych stawkach.',
        body=tresc_edo + """
<h2>Co wybrać</h2>
<ul>
<li><b>Pieniądze na 1–2 lata</b> albo poduszka finansowa: lokata, konto oszczędnościowe lub krótkie obligacje (OTS, ROR, DOR).</li>
<li><b>Oszczędności na wiele lat</b> i obawa przed inflacją: obligacje indeksowane inflacją (EDO, COI).</li>
<li><b>Najrozsądniej często pół na pół</b>: część elastycznie, część długoterminowo.</li>
<li>EDO można kupić w ramach <b>IKE</b>, wtedy przy spełnieniu warunków nie płacisz podatku Belki.</li>
</ul>
<p>Porównaj na żywo dla własnej kwoty: <a href="../../#oferty">lokata, konto czy obligacje</a>, a także <a href="../../obligacje-skarbowe/">obligacje skarbowe</a> i <a href="../../najlepsze-lokaty/">najlepsze lokaty</a>.</p>""",
        cta=('../../#oferty', 'Porównaj dla swojej kwoty'),
        faq=[('Czy EDO opłaca się na rok?', 'Zwykle nie. Przy wykupie przed terminem płacisz opłatę od każdej obligacji, która zmniejsza odsetki. Na rok lepsza bywa lokata albo konto oszczędnościowe.'),
             ('Czy na EDO można stracić?', 'Przy wcześniejszym wykupie opłata jest pobierana najwyżej do wysokości naliczonych odsetek, więc wpłaconych pieniędzy nie tracisz. Wartość realna zależy od inflacji.')]))

    # ---------- nowe poradniki (grudzień 2026) ----------
    akt = lambda o: not (o.get('koniec') and o['koniec'] < R.DZIS)
    obl = {re.search(r'\b([A-Z]{3})\b', o.get('nazwa') or '').group(1): o for o in of.get('obligacje', [])
           if o.get('proc') is not None and re.search(r'\b[A-Z]{3}\b', o.get('nazwa') or '')}
    konta = sorted([o for o in of.get('konta', []) if akt(o) and o.get('proc') is not None], key=lambda o: -o['proc'])
    ko = lambda o: (f'{e(o.get("nazwa"))} w {e(o["bank"])}: {pct(o["proc"])}' + (f' do {zl(o["max"])}' if o.get('max') else '')
                    + (f' przez {okres(o["okres_promocji_mies"])}' if o.get('okres_promocji_mies') else '')
                    + (f', potem {pct(o["proc_po"])}' if o.get('proc_po') is not None else ''))

    # 13. Oszczędzanie dla dziecka
    DZ = re.compile(r'Samodzielnia|dla młodych|Młodzi|13\+|nastolat|dla dzieci', re.I)
    dz = sorted([(k, o) for k in ('lokaty', 'konta') for o in of.get(k, []) if akt(o) and o.get('proc') is not None
                 and DZ.search(o.get('nazwa') or '')], key=lambda x: -x[1]['proc'])
    wiersze_dz = ''.join(f'<tr><td>{e(o["bank"])}<br><small>{e(o.get("nazwa"))}</small></td><td>{"lokata" if k == "lokaty" else "konto"}</td>'
                         f'<td>{pct(o["proc"])}</td><td>{zl(o["max"]) if o.get("max") else "bez limitu"}</td></tr>' for k, o in dz)
    K_dz, lat = 200, 18
    wplaty = K_dz * 12 * lat
    def odkladanie(rok_proc):  # 200 zł miesięcznie, kapitalizacja miesięczna, podatek od każdej kapitalizacji
        s = 0.0
        for _ in range(12 * lat):
            s += K_dz
            ods = s * rok_proc / 100 / 12
            s += ods - ods * 0.19
        return s
    sym = ''.join(f'<tr><td>{pct(p)}</td><td>{zlg(odkladanie(p))}</td><td>{zlg(odkladanie(p) - wplaty)}</td></tr>' for p in (2, 4, 6))
    A.append(dict(
        slug='oszczedzanie-dla-dziecka', kat='Oszczędzanie', title='Lokata i konto dla dziecka: jak oszczędzać na przyszłość dziecka',
        opublikowano='2026-12-07',
        desc='Lokata, konto oszczędnościowe czy obligacje dla dziecka? Aktualne oferty dla dzieci i nastolatków, ile da odkładanie 200 zł miesięcznie przez 18 lat i na co uważać.',
        lead='Banki mają lokaty i konta oszczędnościowe tylko dla dzieci i nastolatków, często z wyższym oprocentowaniem. Pokazujemy aktualne oferty i liczymy, ile da regularne odkładanie.',
        body=f"""
<h2>Oferty dla dzieci i nastolatków</h2>
{f'''<p>Oferty z oficjalnych stron banków, stan na {e(stan)}. Zwykle wymagają konta dla dziecka w tym samym banku i mają niski limit kwoty.</p>
<div class="tbl"><table><tr><th>Bank i oferta</th><th>Rodzaj</th><th>Oprocentowanie</th><th>Limit</th></tr>{wiersze_dz}</table></div>''' if dz else
'<p>Aktualne oferty dla dzieci pojawią się tu po najbliższej aktualizacji danych.</p>'}
<p>Uwaga na promocje: wysokie oprocentowanie często obowiązuje tylko przez kilka miesięcy albo do niewielkiej kwoty. Po promocji stawka spada, czasem prawie do zera.
Szczegóły każdej oferty są w <a href="../../najlepsze-konta-oszczednosciowe/">rankingu kont</a> i <a href="../../najlepsze-lokaty/">rankingu lokat</a>.</p>
<h2>Kto zakłada konto dziecku</h2>
<ul>
<li><b>Dziecko do 13. roku życia</b> nie może samo zawierać umów, więc rachunek zakłada i prowadzi rodzic (przedstawiciel ustawowy).</li>
<li><b>Nastolatek od 13 do 18 lat</b> ma ograniczoną zdolność do czynności prawnych: może mieć własne konto i kartę, ale potrzebuje zgody rodzica.</li>
<li>Pieniądze zgromadzone na rachunku dziecka należą do dziecka. Rodzic zarządza nimi w jego interesie.</li>
</ul>
<h2>Ile da odkładanie 200 zł miesięcznie przez 18 lat</h2>
<p>Wpłacasz {zlg(K_dz)} co miesiąc od urodzenia do 18. urodzin, razem {zlg(wplaty)}. Tabela pokazuje stan oszczędności przy różnym
oprocentowaniu, z miesięczną kapitalizacją i po podatku Belki. To <b>przykład</b>, nie prognoza: oprocentowanie przez 18 lat na pewno będzie się zmieniać.</p>
<div class="tbl"><table><tr><th>Średnie oprocentowanie</th><th>Po 18 latach</th><th>W tym odsetki na rękę</th></tr>{sym}</table></div>
<p>Różnica między 2% a 6% to kilkanaście tysięcy złotych. Dlatego przy długim oszczędzaniu warto co kilka miesięcy sprawdzić, czy pieniądze nie leżą na zbyt nisko oprocentowanym koncie.</p>
<h2>Lokata, konto czy obligacje?</h2>
<ul>
<li><b>Konto oszczędnościowe</b> jest najwygodniejsze do regularnych wpłat: można dopłacać w każdej chwili.</li>
<li><b>Lokata</b> daje stałe oprocentowanie na określony czas. Dobra na większą jednorazową kwotę, np. pieniądze z prezentów.</li>
<li><b>Obligacje skarbowe</b> indeksowane inflacją (np. 10-letnie EDO) chronią oszczędności przed inflacją na wiele lat.
Rodziny pobierające świadczenie 800+ mogą kupić też <a href="../obligacje-rodzinne-ros-rod/">obligacje rodzinne ROS i ROD</a>.</li>
</ul>
<p>Od odsetek na rachunku dziecka bank też pobiera <a href="../podatek-belki/">podatek Belki</a> (19%).</p>""",
        cta=('../../#oferty', 'Porównaj lokaty, konta i obligacje'),
        faq=[('Od jakiego wieku dziecko może mieć konto?', 'Rachunek można założyć nawet niemowlęciu: wtedy zakłada go i prowadzi rodzic. Nastolatek od 13 lat może korzystać z konta samodzielnie, za zgodą rodzica.'),
             ('Czy od odsetek na koncie dziecka płaci się podatek?', 'Tak. Podatek Belki (19% odsetek) bank pobiera automatycznie, niezależnie od wieku właściciela rachunku.'),
             ('Czy pieniądze dziecka w banku są bezpieczne?', 'Tak jak pieniądze dorosłych: depozyty w bankach w Polsce są gwarantowane przez Bankowy Fundusz Gwarancyjny do równowartości 100 000 euro na osobę w jednym banku.')]))

    # 14. Poduszka finansowa
    ror, ots = obl.get('ROR'), obl.get('OTS')
    lok3_bez = [o for o in lok_bez if 2.6 <= (o.get('okres_mies') or 0) <= 3.4]
    A.append(dict(
        slug='poduszka-finansowa', kat='Oszczędzanie', title='Poduszka finansowa: ile odłożyć i gdzie trzymać pieniądze',
        opublikowano='2026-12-07',
        desc='Poduszka finansowa krok po kroku: ile pieniędzy odłożyć, gdzie je trzymać (konto oszczędnościowe, lokata, krótkie obligacje) i jak podzielić, żeby zarabiały i były pod ręką.',
        lead='Poduszka finansowa to pieniądze na nieprzewidziane wydatki: utratę pracy, awarię auta, leczenie. Musi być bezpieczna i szybko dostępna, a przy okazji może zarabiać więcej niż na zwykłym koncie.',
        body=f"""
<h2>Ile odłożyć?</h2>
<p>Najczęściej zaleca się kwotę równą <b>3–6 miesiącom wydatków</b> (nie zarobków). Jeśli miesięcznie wydajesz 4 000 zł, poduszka to 12 000–24 000 zł.
Więcej warto mieć, gdy dochody są nieregularne, utrzymujesz rodzinę z jednej pensji albo prowadzisz działalność.</p>
<p>Zacznij od mniejszego celu, np. jednej miesięcznej pensji, i dokładaj co miesiąc stałą kwotę. Przy budowaniu celu pomoże <a href="../../#cel">kalkulator celu oszczędnościowego</a>.</p>
<h2>Gdzie trzymać poduszkę</h2>
<ul>
<li><b>Konto oszczędnościowe</b> – pieniądze dostępne od ręki. Najlepsza aktualna stawka: {ko(konta[0]) if konta else 'brak danych'}.</li>
<li><b>Lokata 3-miesięczna bez specjalnych warunków</b> – pieniądze dostępne po 3 miesiącach; zerwanie zwykle oznacza utratę odsetek. Najlepsza: {lo(lok3_bez[0]) if lok3_bez else 'brak danych'}.</li>
{f'<li><b>Obligacje roczne ROR</b> – {pct(ror["proc"])} w pierwszym miesiącu, potem {e(ror.get("oprocentowanie_dalej") or "oprocentowanie zmienne")}, odsetki co miesiąc. Wcześniejszy wykup jest możliwy na zasadach z listu emisyjnego.</li>' if ror else ''}
{f'<li><b>Obligacje 3-miesięczne OTS</b> – {pct(ots["proc"])}, pieniądze z odsetkami wracają po 3 miesiącach.</li>' if ots else ''}
</ul>
<p class="meta-art">Stawki ze stron banków i Ministerstwa Finansów z {e(stan)}. Promocje na kontach często mają limit kwoty i czas trwania.</p>
<h2>Sprawdzony podział: trzy części</h2>
<ol>
<li><b>Część na już (około 1 miesiąca wydatków)</b> na koncie oszczędnościowym, dostępna w każdej chwili.</li>
<li><b>Reszta w drabince lokat</b>: np. trzy lokaty 3-miesięczne założone co miesiąc. Co miesiąc jedna się kończy, więc zawsze masz dostęp do części pieniędzy bez zrywania.</li>
<li>Część, której raczej nie ruszysz przez rok, może trafić do <b>krótkich obligacji skarbowych</b>.</li>
</ol>
<h2>Czego unikać</h2>
<ul>
<li><b>Inwestycji, których wartość się waha</b> (akcje, fundusze akcyjne, kryptowaluty). Poduszka ma być dostępna w złym momencie, a wtedy często ceny są niskie.</li>
<li><b>Lokat połączonych z funduszem inwestycyjnym.</b> Część pieniędzy trafia wtedy do funduszu, nie na lokatę.</li>
<li><b>Trzymania wszystkiego na koncie osobistym</b> bez oprocentowania: inflacja co roku zmniejsza realną wartość pieniędzy.</li>
</ul>
<p>Depozyty w bankach są gwarantowane przez Bankowy Fundusz Gwarancyjny do równowartości 100 000 euro na osobę w jednym banku. Obligacje skarbowe gwarantuje Skarb Państwa.</p>""",
        cta=('../../#oferty', 'Sprawdź, gdzie dostaniesz najwięcej'),
        faq=[('Ile powinna wynosić poduszka finansowa?', 'Najczęściej zaleca się 3–6 miesięcznych wydatków. Przy nieregularnych dochodach lub jednej pensji w rodzinie warto mieć więcej.'),
             ('Czy poduszkę finansową trzymać na lokacie?', 'Część tak, ale nie całość. Zerwanie lokaty zwykle oznacza utratę odsetek, więc kwotę na nagłe wydatki lepiej trzymać na koncie oszczędnościowym, a resztę w drabince krótkich lokat.'),
             ('Czy poduszka finansowa to to samo co oszczędności?', 'Nie. Poduszka jest na nieprzewidziane wydatki i musi być szybko dostępna. Oszczędności na cele długoterminowe, np. emeryturę, mogą być ulokowane na dłużej.')]))

    # 15. Obligacje rodzinne ROS i ROD
    ros, rod, edo = obl.get('ROS'), obl.get('ROD'), obl.get('EDO')
    def wartosc(o, infl, K=10000):
        """Wartość na rękę po pełnym okresie: 1. rok stała stawka, potem inflacja + marża; kapitalizacja roczna, podatek przy wykupie."""
        lata = int(round(o['okres_mies'] / 12))
        s = K
        for r in range(lata):
            p = o['proc'] if r == 0 else max(infl, 0) + (o.get('marza') or 0)
            s *= 1 + p / 100
        zysk = s - K
        return K + zysk - zysk * 0.19
    if ros and rod:
        wiersze = ''.join(f'<tr><td>inflacja {pct(i)}</td>' + ''.join(f'<td>{zlg(wartosc(o, i))}</td>' for o in (ros, rod, edo) if o) + '</tr>' for i in (2.5, 3.5, 5))
        kol = ''.join(f'<th>{e(n)}</th>' for n, o in (('ROS (6 lat)', ros), ('ROD (12 lat)', rod), ('EDO (10 lat)', edo)) if o)
        tab = lambda o: (f'<tr><td>{e(o["nazwa"])}</td><td>{okres(o["okres_mies"])}</td><td>{pct(o["proc"])}</td><td>{e(o.get("oprocentowanie_dalej") or "—")}</td>'
                         f'<td>{(zlg(o["oplata"]) + " za szt.") if o.get("oplata") is not None else "—"}</td></tr>')
        tresc_r = f"""
<h2>ROS i ROD w liczbach</h2>
<div class="tbl"><table><tr><th>Obligacje</th><th>Okres</th><th>1. rok</th><th>Kolejne lata</th><th>Wcześniejszy wykup</th></tr>
{tab(ros)}{tab(rod)}{tab(edo) if edo else ''}</table></div>
<p class="meta-art">Dane z serwisu obligacji skarbowych Ministerstwa Finansów, stan na {e(stan)}. Jedna obligacja kosztuje 100 zł. Dla porównania EDO, dostępne dla każdego.</p>
<p>Odsetki są <b>kapitalizowane co roku</b> i wypłacane razem z kapitałem przy wykupie. Od kolejnych lat oprocentowanie to inflacja plus stała marża,
więc obligacje chronią oszczędności przed inflacją. Marża ROD ({pct(rod.get("marza"))}) jest wyższa niż EDO{f" ({pct(edo.get('marza'))})" if edo else ""}.</p>
<h2>Ile można zarobić: 10 000 zł do wykupu</h2>
<p>Kwota na rękę po podatku Belki przy różnych <b>przykładowych</b> poziomach inflacji (to nie prognoza; inflacja w kolejnych latach będzie się zmieniać).</p>
<div class="tbl"><table><tr><th>Założenie</th>{kol}</tr>{wiersze}</table></div>
<p>Okresy są różne (6, 10 i 12 lat), więc kwoty nie są wprost porównywalne: dłuższe obligacje dłużej pracują. Ważniejsze jest to,
że przy tej samej inflacji ROD daje wyższą marżę niż EDO, a ROS taką samą jak EDO, przy krótszym okresie.</p>"""
    else:
        tresc_r = '<p>Aktualne dane o obligacjach rodzinnych pojawią się po najbliższej aktualizacji.</p>'
    A.append(dict(
        slug='obligacje-rodzinne-ros-rod', kat='Oszczędzanie', title='Obligacje rodzinne ROS i ROD (800+): ile dają i dla kogo',
        opublikowano='2026-12-07',
        desc='Obligacje rodzinne ROS (6 lat) i ROD (12 lat) dla rodzin z 800+: aktualne oprocentowanie, marża ponad inflację, opłata za wcześniejszy wykup i ile da 10 000 zł.',
        lead='Obligacje rodzinne to dwie serie obligacji skarbowych tylko dla rodzin pobierających 800+. Mają wyższe oprocentowanie niż zwykłe obligacje o podobnym okresie.',
        body=f"""
<h2>Kto może je kupić</h2>
<p>Obligacje <b>ROS (6-letnie)</b> i <b>ROD (12-letnie)</b> są dostępne tylko dla <b>beneficjentów programu Rodzina 800+</b>. Kwota, za którą można je kupić,
jest ograniczona; dokładne zasady (m.in. limit związany z otrzymanymi świadczeniami) opisuje list emisyjny na
<a href="https://www.obligacjeskarbowe.pl/" rel="noopener">obligacjeskarbowe.pl</a>. Obligacje kupisz w PKO BP i Banku Pekao, przez internet albo w oddziale.</p>
{tresc_r}
<h2>Na co uważać</h2>
<ul>
<li><b>Wcześniejszy wykup kosztuje.</b> Opłata jest pobierana od każdej obligacji, najwyżej do wysokości naliczonych odsetek, więc wpłaconych pieniędzy nie tracisz.</li>
<li><b>To pieniądze na długo.</b> ROD to 12 lat, czyli np. do pełnoletności dziecka. Na krótkie cele lepsze są lokaty i konta oszczędnościowe.</li>
<li><b>Podatek Belki</b> (19%) jest pobierany od odsetek przy wykupie.</li>
</ul>
<p>Więcej: <a href="../obligacje-skarbowe-ktore-wybrac/">które obligacje skarbowe wybrać</a>, <a href="../obligacje-edo-czy-lokata/">EDO czy lokata</a>
i <a href="../../obligacje-skarbowe/">aktualne oprocentowanie wszystkich obligacji</a>.</p>""",
        cta=('../../obligacje-skarbowe/', 'Zobacz aktualne oprocentowanie obligacji'),
        faq=[('Kto może kupić obligacje ROS i ROD?', 'Tylko beneficjenci programu Rodzina 800+. Kwota zakupu jest ograniczona; szczegóły są w liście emisyjnym na obligacjeskarbowe.pl.'),
             ('Czym różnią się ROS i ROD?', 'Okresem i marżą: ROS trwa 6 lat, ROD 12 lat. Po pierwszym roku oprocentowanie obu to inflacja plus marża, a marża ROD jest wyższa.'),
             ('Czy można wypłacić pieniądze wcześniej?', 'Tak, ale za wcześniejszy wykup bank pobiera opłatę od każdej obligacji, najwyżej do wysokości naliczonych odsetek.')]))
    return A


CSS_ART = """
.wzor{font:600 18px "JetBrains Mono",monospace;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;overflow-x:auto}
.tbl{overflow-x:auto;margin:12px 0}
.tbl table{border-collapse:collapse;width:100%;background:var(--surface);border:1px solid var(--line);border-radius:12px;font-size:15px}
.tbl th,.tbl td{padding:9px 12px;border-bottom:1px solid var(--line);text-align:left}
.tbl td+td,.tbl th+th{text-align:right;font-variant-numeric:tabular-nums}
.meta-art{font-size:14px;color:var(--muted);margin:4px 0 0}
.artlist{list-style:none;padding:0;margin:16px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.artlist a{display:block;height:100%;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;text-decoration:none;color:var(--fg)}
.artlist a:hover{border-color:var(--accent)}
.artlist small{display:block;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.08em;font-weight:700}
.artlist b{display:block;margin:4px 0}
.artlist span{color:var(--muted);font-size:14px}
.related{margin-top:28px}
"""


def generuj(d, stan, ds):
    """Zwraca słownik {ścieżka: html} dla poradników i ich spisu."""
    A = artykuly(d, stan)
    import poradniki_plus as PP
    PP.R = R
    for a in A:  # nowy poradnik bez dodatków: ostrzeżenie w logu aktualizacji (patrz CLAUDE.md)
        braki = [n for n, ok in (('ramka „W skrócie”', a['slug'] in PP.SKROT), ('kalkulator', a['slug'] in PP.KALK),
                                 ('obrazek do udostępniania', bool(PP.obraz(a['slug'])))) if not ok]
        if braki:
            print(f'UWAGA: poradnik {a["slug"]} nie ma: {", ".join(braki)}', file=sys.stderr)
    mod = ds.isoformat()
    out = {}
    for a in A:
        url = R.SITE + 'poradniki/' + a['slug'] + '/'
        ld = [{'@context': 'https://schema.org', '@type': 'Article', 'headline': a['title'], 'description': a['desc'],
               'inLanguage': 'pl', 'datePublished': a.get('opublikowano', OPUBLIKOWANO), 'dateModified': mod, 'mainEntityOfPage': url,
               'image': R.SITE + 'logo/kapital-udostepnianie-1200x630.png',
               'author': {'@type': 'Organization', 'name': 'kapitał', 'url': R.SITE},
               'publisher': {'@type': 'Organization', 'name': 'kapitał', 'url': R.SITE}},
              {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
                  {'@type': 'ListItem', 'position': 1, 'name': 'Kapitał', 'item': R.SITE},
                  {'@type': 'ListItem', 'position': 2, 'name': 'Poradniki', 'item': R.SITE + 'poradniki/'},
                  {'@type': 'ListItem', 'position': 3, 'name': a['title'], 'item': url}]}]
        if a.get('faq'):
            ld.append({'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
                {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': ans}} for q, ans in a['faq']]})
        import poradniki_plus as PP
        PP.R = R
        body, toc = PP.spis(a['body'])
        img = PP.obraz(a['slug'])
        if img:
            ld[0]['image'] = img
        ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n<style>{CSS_ART}{PP.CSS}</style>\n'
        kalk = PP.kalkulator(a['slug'], d)
        faq = ''.join(f'<details><summary>{e(q)}</summary><p>{e(ans)}</p></details>' for q, ans in a.get('faq', []))
        inne = [b for b in A if b is not a and b['kat'] == a['kat']][:3]
        rel = ''.join(f'<li><a href="../{b["slug"]}/"><small>{e(b["kat"])}</small><b>{e(b["title"])}</b><span>{e(b["desc"][:110])}…</span></a></li>' for b in inne)
        out['poradniki/' + a['slug']] = f"""{R.glowa(a['title'] + ' | kapitał', a['desc'], url, '../../', 'article', ldj, img)}
<body>
{R.naglowek('../../', 'poradniki')}
<main>
<div class="crumb"><a href="../../">Kapitał</a> › <a href="../">Poradniki</a> › {e(a['kat'])}</div>
<article class="prose">
<h1>{e(a['title'])}</h1>
<p class="lead">{e(a['lead'])}</p>
<p class="meta-art">Aktualizacja: {e(stan)} · {PP.czas_czytania(a['body'])} min czytania · stawki odświeżane co tydzień</p>
{PP.skrot(a['slug'])}
{toc}
{kalk}
{body}
{PP.oferty(a['slug'], d, stan)}
<p><a class="cta" href="{a['cta'][0]}">{e(a['cta'][1])}</a></p>
<h2>Najczęstsze pytania</h2>
{faq}
</article>
<section class="related"><h2>Przeczytaj też</h2><ul class="artlist">{rel}</ul></section>
<p class="note">Artykuł ma charakter informacyjny i nie jest poradą finansową. Szczegóły zawsze sprawdzaj w umowie i na stronie banku.</p>
{R.stopka('../../')}
</main>
{PP.JS if kalk else ''}
</body>
</html>
"""
    lista = ''.join(f'<li><a href="{a["slug"]}/"><small>{e(a["kat"])}</small><b>{e(a["title"])}</b><span>{e(a["lead"])}</span></a></li>' for a in A)
    url = R.SITE + 'poradniki/'
    ld = {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': 'Poradniki kapitał', 'url': url, 'inLanguage': 'pl'}
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n<style>{CSS_ART}</style>\n'
    out['poradniki'] = f"""{R.glowa('Poradniki o kredytach i lokatach | kapitał',
        'Proste poradniki o kredytach i oszczędzaniu: RRSO, rata kredytu, nadpłata, raty równe czy malejące, kapitalizacja odsetek, podatek Belki i wybór lokaty.',
        url, '../', 'website', ldj)}
<body>
{R.naglowek('../', 'poradniki')}
<main>
<div class="crumb"><a href="../">Kapitał</a> › Poradniki</div>
<h1>Poradniki o kredytach i lokatach</h1>
<p class="lead">Krótko i konkretnie, z przykładami wyliczonymi naszym kalkulatorem i aktualnymi ofertami banków.</p>
<ul class="artlist">{lista}</ul>
{R.stopka('../')}
</main>
</body>
</html>
"""
    return out

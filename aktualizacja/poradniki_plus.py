"""Dodatki do poradników: ramka „W skrócie”, spis treści, mini-kalkulator dopasowany do tematu,
ramka z aktualnymi najlepszymi ofertami i obrazek do udostępniania.

Kalkulatory działają w przeglądarce czytelnika (nic nie wysyłają), a domyślne stawki biorą z aktualnych danych.
"""
import json, os, re

R = None  # moduł rankingi

SKROT = {
    'co-to-jest-rrso': ['RRSO to całkowity roczny koszt kredytu: odsetki, prowizja, obowiązkowe ubezpieczenia i opłaty.',
                        'Niskie oprocentowanie nie oznacza taniego kredytu: wysoka prowizja potrafi go mocno podrożyć.',
                        'Porównuj RRSO i całkowitą kwotę do zapłaty dla tej samej kwoty i okresu.'],
    'jak-obliczyc-rate-kredytu': ['Ratę równą liczy się jednym wzorem z kwoty, oprocentowania miesięcznego i liczby rat.',
                                  'Na początku spłaty większość raty to odsetki, z czasem rośnie część kapitałowa.',
                                  'Dłuższy okres to niższa rata, ale łącznie dużo więcej odsetek.'],
    'raty-rowne-czy-malejace': ['Raty równe są stałe i łatwiej z nimi o zdolność kredytową, ale łącznie kosztują więcej odsetek.',
                                'Raty malejące są wyższe na początku, potem spadają; łącznie płacisz mniej odsetek.',
                                'Malejące opłacają się, jeśli udźwigniesz wyższe raty na starcie.'],
    'nadplata-kredytu': ['Nadpłata zmniejsza kapitał do spłaty, więc płacisz mniej odsetek.',
                         'Skrócenie okresu zwykle daje największą oszczędność, a niższa rata większy luz w budżecie.',
                         'Przed nadpłatą sprawdź w umowie, czy bank pobiera opłatę, i porównaj ją z zyskiem z lokaty.'],
    'kapitalizacja-odsetek': ['Kapitalizacja to dopisanie odsetek do kapitału: potem one też zarabiają.',
                              'Częstsza kapitalizacja daje trochę więcej przy tym samym oprocentowaniu.',
                              'Na rok różnice są małe; ważniejsze są oprocentowanie, limit kwoty i warunki.'],
    'podatek-belki': ['Podatek Belki to 19% od odsetek z lokat, kont oszczędnościowych i obligacji.',
                      'Bank pobiera go sam przy dopisaniu odsetek, więc nie rozliczasz go w PIT.',
                      'Lokata 5% daje na rękę około 4,05% w skali roku.'],
    'jak-wybrac-lokate': ['Porównuj zysk na rękę, a nie samo oprocentowanie: liczą się okres, limit kwoty i kapitalizacja.',
                          'Sprawdź warunki: nowe środki, konto w banku, zgody marketingowe, jedna lokata na klienta.',
                          'Zerwanie lokaty przed terminem zwykle oznacza utratę odsetek.'],
    'stala-czy-zmienna-stopa': ['Stała stopa daje przewidywalną ratę przez kilka lat, potem oprocentowanie się zmienia.',
                                'Zmienna stopa idzie za rynkiem: rata może spaść, ale może też wyraźnie wzrosnąć.',
                                'Sprawdź, czy budżet wytrzyma ratę przy oprocentowaniu wyższym o kilka punktów.'],
    'konto-oszczednosciowe-czy-lokata': ['Konto: pieniądze od ręki, ale bank może w każdej chwili zmienić oprocentowanie.',
                                         'Lokata: stałe oprocentowanie do końca okresu, ale zerwanie zwykle oznacza utratę odsetek.',
                                         'Promocje kont często mają limit kwoty i czas trwania: sprawdź stawkę po promocji.'],
    'obligacje-skarbowe-ktore-wybrac': ['Obligacje skarbowe gwarantuje Skarb Państwa, a jedna kosztuje 100 zł.',
                                        'Krótkie serie są na krótko, a indeksowane inflacją (COI, EDO) chronią oszczędności na lata.',
                                        'Wcześniejszy wykup większości serii wiąże się z opłatą.'],
    'kredyt-konsolidacyjny': ['Konsolidacja łączy kilka kredytów, kart i pożyczek w jedną ratę.',
                              'Niższa rata często wynika z dłuższego okresu, więc łączny koszt może wzrosnąć.',
                              'Porównaj RRSO i całkowitą kwotę do zapłaty przed konsolidacją i po niej.'],
    'obligacje-edo-czy-lokata': ['Na rok lub dwa zwykle lepsza jest lokata: wcześniejszy wykup EDO kosztuje.',
                                 'Na wiele lat EDO chroni przed inflacją: oprocentowanie to inflacja plus marża.',
                                 'Rozsądny kompromis to podział: część elastycznie, część w obligacjach.'],
    'oszczedzanie-dla-dziecka': ['Banki mają konta i lokaty dla dzieci i nastolatków, często wyżej oprocentowane, ale z niskim limitem.',
                                 'Do 13 lat konto prowadzi rodzic; nastolatek może z niego korzystać za zgodą rodzica.',
                                 'Przy oszczędzaniu przez 18 lat kilka punktów procentowych różnicy to kilkanaście tysięcy złotych.'],
    'poduszka-finansowa': ['Odłóż 3–6 miesięcy wydatków na nieprzewidziane sytuacje.',
                           'Część trzymaj na koncie oszczędnościowym, resztę w krótkich lokatach lub obligacjach.',
                           'Nie trzymaj poduszki w inwestycjach, których wartość się waha.'],
    'obligacje-rodzinne-ros-rod': ['ROS (6 lat) i ROD (12 lat) są tylko dla rodzin pobierających 800+.',
                                   'Po pierwszym roku dają inflację plus marżę, więc chronią oszczędności przed inflacją.',
                                   'To pieniądze na długo: wcześniejszy wykup kosztuje.'],
}

KALK = {  # rodzaj kalkulatora
    'co-to-jest-rrso': 'rrso', 'jak-obliczyc-rate-kredytu': 'rata', 'raty-rowne-czy-malejace': 'rata',
    'nadplata-kredytu': 'nadplata', 'kapitalizacja-odsetek': 'lokata', 'podatek-belki': 'lokata', 'jak-wybrac-lokate': 'lokata',
    'stala-czy-zmienna-stopa': 'rata', 'konto-oszczednosciowe-czy-lokata': 'lokata', 'obligacje-skarbowe-ktore-wybrac': 'obligacje',
    'kredyt-konsolidacyjny': 'rrso', 'obligacje-edo-czy-lokata': 'obligacje', 'oszczedzanie-dla-dziecka': 'odkladanie',
    'poduszka-finansowa': 'poduszka', 'obligacje-rodzinne-ros-rod': 'obligacje',
}
OFERTY = {  # ramka z aktualnymi ofertami
    'co-to-jest-rrso': 'gotowkowe', 'jak-obliczyc-rate-kredytu': 'hipoteczne', 'raty-rowne-czy-malejace': 'hipoteczne',
    'nadplata-kredytu': 'lokaty', 'kapitalizacja-odsetek': 'konta', 'podatek-belki': 'lokaty', 'jak-wybrac-lokate': 'lokaty',
    'stala-czy-zmienna-stopa': 'hipoteczne', 'konto-oszczednosciowe-czy-lokata': 'konta', 'obligacje-skarbowe-ktore-wybrac': 'obligacje',
    'kredyt-konsolidacyjny': 'konsolidacyjne', 'obligacje-edo-czy-lokata': 'lokaty', 'poduszka-finansowa': 'konta',
    'obligacje-rodzinne-ros-rod': 'obligacje',
}
RANK = {'lokaty': ('najlepsze-lokaty', 'Najlepsze lokaty'), 'konta': ('najlepsze-konta-oszczednosciowe', 'Najlepsze konta oszczędnościowe'),
        'obligacje': ('obligacje-skarbowe', 'Obligacje skarbowe'), 'gotowkowe': ('kredyty-gotowkowe', 'Najtańsze kredyty gotówkowe'),
        'hipoteczne': ('kredyty-hipoteczne', 'Najtańsze kredyty hipoteczne'), 'konsolidacyjne': ('kredyty-konsolidacyjne', 'Najtańsze kredyty konsolidacyjne')}


def _slug(t):
    t = re.sub('<[^>]+>', '', t).translate(str.maketrans('ąćęłńóśźżĄĆĘŁŃÓŚŹŻ', 'acelnoszzACELNOSZZ')).lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')[:50]


def spis(body):
    """Dodaje id do nagłówków h2 i zwraca (body, html spisu treści)."""
    poz, uzyte = [], set()
    def zam(m):
        tekst = m.group(1)
        s = _slug(tekst) or 'sekcja'
        while s in uzyte:
            s += '-2'
        uzyte.add(s); poz.append((s, re.sub('<[^>]+>', '', tekst)))
        return f'<h2 id="{s}">{tekst}</h2>'
    body = re.sub(r'<h2>(.*?)</h2>', zam, body)
    if len(poz) < 3:
        return body, ''
    return body, ('<nav class="toc" aria-label="Spis treści"><b>W tym poradniku</b><ol>'
                  + ''.join(f'<li><a href="#{s}">{R.e(t)}</a></li>' for s, t in poz) + '</ol></nav>')


def skrot(slug):
    p = SKROT.get(slug)
    return ('<aside class="skrot" aria-label="W skrócie"><b>W skrócie</b><ul>' + ''.join(f'<li>{R.e(x)}</li>' for x in p) + '</ul></aside>') if p else ''


def _aktualne(d, kind):
    akt = lambda o: isinstance(o, dict) and not (o.get('koniec') and o['koniec'] < R.DZIS)
    osz = kind in ('lokaty', 'konta', 'obligacje')
    pole = 'proc' if osz else 'rrso'
    L = [o for o in (d['oferty'].get(kind) or []) if akt(o) and o.get(pole) is not None and not re.search('fundusz', o.get('nazwa') or '', re.I)]
    L.sort(key=lambda o: (-o[pole] if osz else o[pole], bool(o.get('spec'))))
    return L, pole, osz


def oferty(slug, d, stan):
    kind = OFERTY.get(slug)
    if not kind:
        return ''
    e, pct = R.e, R.pct
    L, pole, osz = _aktualne(d, kind)
    if kind == 'obligacje' and slug != 'obligacje-rodzinne-ros-rod':
        L = [o for o in L if not re.search(r'800\+|beneficjent', o.get('warunki') or '', re.I)]
    if not L:
        return ''
    rs, nazwa = RANK[kind]
    karty = ''.join(
        f'<li><span class="ob">{e(o["bank"] if o["bank"] != "Skarb Państwa" else "Obligacje")}</span><span class="on">{e(o.get("nazwa"))}</span>'
        f'<span class="ov">{"" if osz else "RRSO "}{pct(o[pole])}</span>'
        + (f'<span class="ow">{e(R.okres(o["okres_mies"]))}</span>' if kind == 'lokaty' and o.get('okres_mies') else '')
        + ('<span class="ow">z warunkami</span>' if o.get('spec') else '') + '</li>' for o in L[:3])
    return (f'<section class="ofbox"><h2>{e(nazwa)} teraz</h2>'
            f'<ol>{karty}</ol><p class="note">Dane ze stron banków z {e(stan)}, odświeżane co tydzień. '
            f'<a href="../../{rs}/">Pełny ranking z warunkami →</a></p></section>')


def _konfig(slug, d):
    """Domyślne wartości kalkulatora z aktualnych danych (czytelnik może je zmienić)."""
    k = KALK.get(slug)
    of = d['oferty']
    c = {'typ': k}
    lok, _, _ = _aktualne(d, 'lokaty')
    lok_bez = [o for o in lok if not o.get('spec')]
    l12 = [o for o in lok if 11 <= (o.get('okres_mies') or 0) <= 13]
    if k == 'lokata':
        c['proc'] = l12[0]['proc'] if l12 else 5
    elif k in ('rata', 'nadplata'):
        hip, _, _ = _aktualne(d, 'hipoteczne')
        zp = [o for o in hip[:8] if o.get('proc')]
        c['proc'] = zp[0]['proc'] if zp else 7
        c['kwota'], c['lata'] = 400000, 25
        if slug == 'stala-czy-zmienna-stopa':
            c['wzrost'] = 2
    elif k == 'rrso':
        L, _, _ = _aktualne(d, 'konsolidacyjne')
        o = L[0] if L and slug == 'kredyt-konsolidacyjny' else {'kwota': 10000, 'proc': 10, 'prowizja': 5, 'okres_mies': 12}  # przykład z poradnika
        c['kwota'] = o.get('kwota') or 20000
        c['proc'] = o.get('proc') if o.get('proc') is not None else 10
        c['prow'] = o.get('prowizja') if o.get('prowizja') is not None else 5
        c['mies'] = int(o.get('okres_mies') or 36)
    elif k == 'obligacje':
        sym = {'obligacje-rodzinne-ros-rod': ('ROS', 'ROD', 'EDO'), 'obligacje-edo-czy-lokata': ('EDO',),
               'obligacje-skarbowe-ktore-wybrac': ('TOS', 'COI', 'EDO')}[slug]
        bs = []
        for s in sym:
            o = next((o for o in of.get('obligacje') or [] if re.search(rf'\b{s}\b', o.get('nazwa') or '') and o.get('proc') is not None), None)
            if o and o.get('okres_mies'):
                bs.append({'n': s, 'nazwa': o['nazwa'], 'p': o['proc'], 'm': o['okres_mies'], 'mz': o.get('marza') or 0,
                           'inf': bool(re.search('inflac', o.get('oprocentowanie_dalej') or '', re.I)),
                           'kap': bool(re.search('kapitaliz', o.get('odsetki') or '', re.I))})
        c['obl'] = bs
        if slug == 'obligacje-edo-czy-lokata' and l12:
            c['lok'] = l12[0]['proc']
    elif k == 'odkladanie':
        c.update(wplata=200, lata=18, proc=4)
    elif k == 'poduszka':
        konta, _, _ = _aktualne(d, 'konta')
        l3 = [o for o in lok_bez if 2.6 <= (o.get('okres_mies') or 0) <= 3.4]
        c['konto'] = konta[0]['proc'] if konta else 4
        c['lok'] = l3[0]['proc'] if l3 else 4
    return c


FORM = {
    'lokata': ('Policz zysk na rękę', [('kwota', 'Kwota', 10000, 'zł', 100), ('proc', 'Oprocentowanie', None, '%', 0.05), ('mies', 'Okres', 12, 'mies.', 1)],
               '<label>Kapitalizacja<select data-k="cap"><option value="0">na koniec</option><option value="12">roczna</option><option value="3">kwartalna</option><option value="1">miesięczna</option></select></label>'),
    'rata': ('Policz swoją ratę', [('kwota', 'Kwota kredytu', None, 'zł', 1000), ('proc', 'Oprocentowanie', None, '%', 0.05), ('lata', 'Okres', None, 'lat', 1)], ''),
    'nadplata': ('Ile zaoszczędzi nadpłata?', [('kwota', 'Kwota kredytu do spłaty', None, 'zł', 1000), ('proc', 'Oprocentowanie', None, '%', 0.05),
                                              ('lata', 'Zostało lat', None, 'lat', 1), ('nad', 'Nadpłata teraz', 20000, 'zł', 1000)], ''),
    'rrso': ('Policz RRSO', [('kwota', 'Kwota kredytu', None, 'zł', 500), ('proc', 'Oprocentowanie', None, '%', 0.05),
                             ('prow', 'Prowizja (doliczona)', None, '%', 0.1), ('mies', 'Okres', None, 'mies.', 1)], ''),
    'obligacje': ('Ile dadzą obligacje do wykupu?', [('kwota', 'Kwota', 10000, 'zł', 100), ('infl', 'Średnia inflacja w kolejnych latach', 3.5, '%', 0.1)], ''),
    'odkladanie': ('Ile uzbierasz?', [('wplata', 'Co miesiąc', None, 'zł', 10), ('lata', 'Przez', None, 'lat', 1), ('proc', 'Średnie oprocentowanie', None, '%', 0.1)], ''),
    'poduszka': ('Policz swoją poduszkę', [('wyd', 'Miesięczne wydatki', 4000, 'zł', 100), ('mies', 'Na ile miesięcy', 6, 'mies.', 1),
                                           ('konto', 'Konto oszczędnościowe', None, '%', 0.05), ('lok', 'Lokata 3-miesięczna', None, '%', 0.05)], ''),
}


def kalkulator(slug, d):
    k = KALK.get(slug)
    if not k:
        return ''
    c = _konfig(slug, d)
    if k == 'obligacje' and not c.get('obl'):
        return ''
    tyt, pola, extra = FORM[k]
    e = R.e
    for key in list(c):
        if isinstance(c[key], float):
            c[key] = int(c[key]) if c[key].is_integer() or key == 'kwota' else round(c[key], 2)
    inp = ''.join(f'<label>{e(n)}<span class="in"><input type="number" inputmode="decimal" data-k="{key}" value="{c.get(key, v) if c.get(key, v) is not None else ""}" step="{st}" min="0">'
                  f'<i>{e(u)}</i></span></label>' for key, n, v, u, st in pola)
    return (f'<section class="mk" data-cfg="{e(json.dumps(c, ensure_ascii=False))}"><h2>{e(tyt)}</h2>'
            f'<p class="note">Wpisz swoje liczby. Domyślne stawki pochodzą z aktualnych ofert. Wszystko liczy się w Twojej przeglądarce.</p>'
            f'<div class="mkf">{inp}{extra}</div><div class="mkw" aria-live="polite"></div></section>')


def obraz(slug):
    """Obrazek do udostępniania (logo/poradniki/<slug>.jpg), jeśli istnieje; inaczej wspólny."""
    if R.ROOT and os.path.exists(os.path.join(R.ROOT, 'logo', 'poradniki', slug + '.jpg')):
        return f'{R.SITE}logo/poradniki/{slug}.jpg'
    return ''


def czas_czytania(html):
    slowa = len(re.sub('<[^>]+>', ' ', html).split())
    return max(2, round(slowa / 200))


CSS = """
.skrot{background:var(--surface);border:1px solid var(--line);border-left:4px solid #0f9d6b;border-radius:12px;padding:12px 16px;margin:14px 0}
.skrot b{display:block;font-size:13px;text-transform:uppercase;letter-spacing:.08em;margin-bottom:4px}.skrot ul{margin:0;padding-left:1.1em}.skrot li{margin:4px 0}
.toc{border:1px solid var(--line);border-radius:12px;padding:10px 16px;margin:14px 0;font-size:15px}.toc b{font-size:13px;text-transform:uppercase;letter-spacing:.08em}
.toc ol{margin:6px 0 0;padding-left:1.3em;columns:2 260px;column-gap:28px}.toc li{margin:3px 0;break-inside:avoid}
.mk{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:4px 16px 14px;margin:18px 0}.mk h2{margin-top:12px}
.mkf{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px 14px;margin:10px 0}
.mkf label{font-size:13.5px;font-weight:600;display:flex;flex-direction:column;gap:4px}
.mkf .in{display:flex;align-items:center;border:1px solid var(--line);border-radius:10px;background:var(--bg);padding:0 10px}
.mkf input,.mkf select{font:inherit;font-size:16px;font-weight:600;border:0;background:transparent;color:inherit;padding:8px 0;width:100%;min-width:0}
.mkf select{border:1px solid var(--line);border-radius:10px;background:var(--bg);padding:8px 10px}
.mkf i{font-style:normal;color:var(--muted);font-size:13px;padding-left:6px;white-space:nowrap}
.mkw{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.mkw div{border-radius:12px;padding:10px 12px;background:var(--bg)}.mkw div.g{background:#0f9d6b;color:#fff}
.mkw small{display:block;font-size:12.5px;opacity:.85}.mkw b{display:block;font-size:20px;font-variant-numeric:tabular-nums;margin-top:2px}
.mkw p{grid-column:1/-1;margin:2px 0 0;font-size:13.5px;color:var(--muted)}
.ofbox{border:1px solid var(--line);border-radius:14px;padding:4px 16px 8px;margin:22px 0}.ofbox h2{margin-top:12px}
.ofbox ol{list-style:none;padding:0;margin:8px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}
.ofbox li{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:10px 12px;display:flex;flex-direction:column;gap:2px}
.ofbox .ob{font-weight:700}.ofbox .on{font-size:13.5px;color:var(--muted)}.ofbox .ov{font-size:22px;font-weight:800;color:#0f9d6b;font-variant-numeric:tabular-nums}
.ofbox .ow{font-size:12.5px;color:var(--muted)}
@media (prefers-color-scheme:dark){.ofbox .ov{color:#34d399}}
"""

JS = r"""<script>
(function(){
var zl=function(v){return new Intl.NumberFormat('pl-PL',{style:'currency',currency:'PLN'}).format(v);},
pc=function(v){return new Intl.NumberFormat('pl-PL',{maximumFractionDigits:2}).format(v)+'%';},
T=function(l,v,g){return '<div'+(g?' class="g"':'')+'><small>'+l+'</small><b>'+v+'</b></div>';},
r2=function(x){return Math.round(x*100)/100;};
function rataR(K,r,n){return r?K*r/(1-Math.pow(1+r,-n)):K/n;}
function irr(K,cf){var lo=0,hi=5;for(var i=0;i<100;i++){var m=(lo+hi)/2,s=0;for(var t=0;t<cf.length;t++)s+=cf[t]/Math.pow(1+m,(t+1)/12);if(s>K)lo=m;else hi=m;}return (lo+hi)/2*100;}
var F={
lokata:function(v){var K=v.kwota,p=v.proc/100,m=Math.round(v.mies),cap=+v.cap,s=K,ods=0,pod=0;
  if(!cap||cap>=m){ods=r2(K*p*m/12);pod=Math.round(ods*0.19);}
  else{for(var i=cap;i<=m;i+=cap){var o=r2(s*p*cap/12),t=Math.round(o*0.19);ods+=o;pod+=t;s+=o-t;}}
  var net=ods-pod;return T('Odsetki przed podatkiem',zl(ods))+T('Podatek Belki (19%)',zl(pod))+T('Zysk na rękę',zl(net),1)
   +'<p>To '+pc(r2(net/K*1200/m))+' w skali roku na rękę. Ułamki miesięcy pomijamy; bank zaokrągla podatek do pełnych złotych.</p>';},
rata:function(v,c){var K=v.kwota,n=Math.round(v.lata*12),r=v.proc/1200,R=rataR(K,r,n),o=R*n-K,m1=K/n+K*r,om=K*r*(n+1)/2;
  var h=T('Rata równa',zl(R),1)+T('Odsetki łącznie (raty równe)',zl(o))+T('Pierwsza rata malejąca',zl(m1))+T('Odsetki łącznie (raty malejące)',zl(om));
  var w=c.wzrost||1,R2=rataR(K,(v.proc+w)/1200,n);
  return h+'<p>Gdyby oprocentowanie wzrosło o '+w+' pp (do '+pc(v.proc+w)+'), rata równa wyniosłaby '+zl(R2)+', czyli o '+zl(R2-R)+' więcej.</p>';},
nadplata:function(v){var K=v.kwota,n=Math.round(v.lata*12),r=v.proc/1200,N=Math.min(v.nad,K),R=rataR(K,r,n),o0=R*n-K,K2=K-N;
  if(K2<=0)return T('Kredyt spłacony w całości',zl(K),1);
  var n2=r?Math.ceil(-Math.log(1-K2*r/R)/Math.log(1+r)):Math.ceil(K2/R),s=K2,o1=0;for(var i=0;i<n2;i++){var od=s*r;o1+=od;s-=Math.min(s,R-od);}
  var R3=rataR(K2,r,n),o2=R3*n-K2;
  return T('Krótszy okres: oszczędzasz',zl(o0-o1),1)+T('Kredyt krótszy o',Math.floor((n-n2)/12)+' l. '+((n-n2)%12)+' mies.')
   +T('Niższa rata: oszczędzasz',zl(o0-o2))+T('Nowa rata',zl(R3)+' (było '+zl(R)+')')
   +'<p>Uproszczenie: stałe oprocentowanie i nadpłata dziś, bez opłat banku.</p>';},
rrso:function(v){var K=v.kwota,n=Math.round(v.mies),r=v.proc/1200,Kk=K*(1+v.prow/100),R=rataR(Kk,r,n),cf=[];for(var i=0;i<n;i++)cf.push(R);
  return T('Rata',zl(R))+T('Do zapłaty łącznie',zl(R*n))+T('Koszt kredytu',zl(R*n-K))+T('RRSO',pc(r2(irr(K,cf))),1)
   +'<p>Prowizja jest doliczona do kredytu. Ubezpieczenia i inne opłaty dodatkowo podnoszą RRSO.</p>';},
obligacje:function(v,c){var K=Math.floor(v.kwota/100)*100,inf=v.infl,h='';if(!K)return '<p>Kwota musi wynosić co najmniej 100 zł.</p>';
  c.obl.forEach(function(b,i){var lat=b.m/12,s=K,net;
    if(lat<1){var o=K*b.p/100*lat;net=o-o*0.19;}
    else if(b.kap){for(var y=0;y<Math.round(lat);y++)s*=1+(y===0||!b.inf?b.p:Math.max(inf,0)+b.mz)/100;net=(s-K)*0.81;}
    else{net=0;for(var y=0;y<Math.round(lat);y++){var o=K*(y===0||!b.inf?b.p:Math.max(inf,0)+b.mz)/100;net+=o-o*0.19;}}
    h+=T(b.n+' po '+(lat<1?Math.round(b.m)+' mies.':Math.round(lat)===1?'roku':Math.round(lat)+' latach'),zl(K+net)+' <small>+'+zl(net)+'</small>',i===0);});
  if(c.lok){var s=K,ln=Math.round(c.obl[0].m/12);for(var y=0;y<ln;y++){var o=s*c.lok/100;s+=o-o*0.19;}
    h+=T('Lokata '+pc(c.lok)+' odnawiana przez '+ln+' lat',zl(s)+' <small>+'+zl(s-K)+'</small>');}
  return h+'<p>Na rękę po podatku Belki, przy trzymaniu do wykupu. Inflacja to założenie, nie prognoza; pierwszy rok według aktualnej stawki'+(c.lok?', lokata przy założeniu, że stawka się nie zmieni':'')+'.</p>';},
odkladanie:function(v){var n=Math.round(v.lata*12),s=0,w=0;for(var i=0;i<n;i++){s+=v.wplata;w+=v.wplata;var o=s*v.proc/1200;s+=o-o*0.19;}
  return T('Po '+v.lata+' latach',zl(s),1)+T('Twoje wpłaty',zl(w))+T('Odsetki na rękę',zl(s-w))+'<p>Kapitalizacja miesięczna, po podatku Belki, przy stałym oprocentowaniu.</p>';},
poduszka:function(v){var cel=v.wyd*v.mies,k=Math.min(v.wyd,cel),l=cel-k,z=k*v.konto/100*0.81+l*v.lok/100*0.81;
  return T('Twoja poduszka',zl(cel),1)+T('Na koncie (od ręki)',zl(k))+T('W 3 lokatach po',zl(l/3))+T('Zysk w rok na rękę ok.',zl(z))
   +'<p>Lokaty 3-miesięczne zakładane co miesiąc: co miesiąc jedna się kończy. Zysk przy obecnych stawkach; promocje kont mają limity i czas trwania.</p>';}
};
document.querySelectorAll('.mk').forEach(function(box){var c=JSON.parse(box.getAttribute('data-cfg')),f=F[c.typ],out=box.querySelector('.mkw');
  function licz(){var v={};box.querySelectorAll('[data-k]').forEach(function(x){v[x.getAttribute('data-k')]=x.tagName==='SELECT'?x.value:parseFloat(String(x.value).replace(',','.'))||0;});
    try{out.innerHTML=f(v,c);}catch(e){out.innerHTML='';}}
  box.addEventListener('input',licz);box.addEventListener('change',licz);licz();});
})();
</script>"""

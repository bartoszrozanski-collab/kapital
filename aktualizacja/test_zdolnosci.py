"""Strona „Test zdolności kredytowej i wskaźnik wiarygodności” (samoocena w przeglądarce, bez zbierania danych)."""
import json
import re

import rankingi as R
from rankingi import e, pct

CSS = """
.tz{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:18px;align-items:start;margin-top:18px}
@media (max-width:860px){.tz{grid-template-columns:minmax(0,1fr)}}
.tzbox{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.tzbox h2{margin:0 0 10px;font-size:20px}
.q{margin:14px 0}.q>b{display:block;margin-bottom:6px;font-size:15px}
.opts{display:flex;flex-wrap:wrap;gap:6px}
.opts label{border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:14px;cursor:pointer;background:var(--bg)}
.opts input{position:absolute;opacity:0;width:1px}
.opts label:has(input:checked){background:var(--hero);border-color:var(--hero);color:#fff}
.opts label:has(input:focus-visible){outline:2px solid var(--accent);outline-offset:2px}
.f{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px 14px}
.f label{display:flex;flex-direction:column;gap:4px;font-size:14px;font-weight:600}
.f input,.f select{font:inherit;font-weight:500;padding:9px 10px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--fg);min-width:0}
.f small{font-weight:400;color:var(--muted);font-size:12.5px}
.wynik{position:sticky;top:12px;display:flex;flex-direction:column;gap:14px}
.gauge{display:flex;align-items:center;gap:16px}
.gauge svg{flex:none}
.score{font:700 44px/1 "JetBrains Mono",monospace}
.kat{font-weight:800;font-size:18px}
.bar{height:10px;border-radius:99px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;border-radius:99px}
.czynniki{list-style:none;padding:0;margin:0;display:grid;gap:8px;font-size:14px}
.czynniki li{display:grid;grid-template-columns:1fr auto;gap:2px 10px;align-items:center}
.czynniki .bar{grid-column:1/-1;height:6px}
.big2{font:700 28px "JetBrains Mono",monospace}
.porady{margin:0;padding-left:20px;display:grid;gap:6px;font-size:14.5px}
.uwaga{font-size:13px;color:var(--muted)}
.tzbar{display:none}
@media (max-width:860px){.wynik{position:static}
.tzbar{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:30;background:var(--hero);color:#fff;padding:10px 16px calc(10px + env(safe-area-inset-bottom,0px));
gap:12px;align-items:center;justify-content:space-between;font-size:14px;box-shadow:0 -4px 16px rgba(0,0,0,.2)}
.tzbar a{color:#fff;font-weight:700;white-space:nowrap}.tzbar b{font-family:"JetBrains Mono",monospace}
body{padding-bottom:64px}}
"""

PYT = [
    ('opoz', 'Czy w ostatnich 12 miesiącach spóźniłeś się ze spłatą raty kredytu, karty lub pożyczki?',
     [('nie', 'Nie', 35), ('raz30', 'Raz, do 30 dni', 25), ('kilka30', 'Kilka razy, do 30 dni', 14), ('d90', '31–90 dni', 5), ('p90', 'Ponad 90 dni lub windykacja', 0)]),
    ('stare', 'Czy w ostatnich 5 latach miałeś opóźnienie dłuższe niż 30 dni?', [('nie', 'Nie', 0), ('tak', 'Tak', -10)]),
    ('dlug', 'Od kiedy masz kredyty, karty kredytowe lub zakupy na raty?',
     [('brak', 'Nigdy nie miałem', 6), ('r1', 'Krócej niż rok', 8), ('r3', '1–3 lata', 11), ('r7', '3–7 lat', 14), ('r7p', 'Ponad 7 lat', 15)]),
    ('wyk', 'Jaką część limitów na kartach kredytowych i w koncie zwykle wykorzystujesz?',
     [('bk', 'Nie mam kart ani limitu', 11), ('w30', 'Do 30%', 15), ('w60', '30–60%', 10), ('w90', '60–90%', 5), ('w100', 'Ponad 90%', 0)]),
    ('zap', 'Ile razy w ostatnich 3 miesiącach składałeś wniosek o kredyt, kartę lub raty?',
     [('z0', 'Ani razu', 10), ('z2', '1–2 razy', 8), ('z5', '3–5 razy', 4), ('z6', 'Więcej niż 5', 0)]),
    ('akt', 'Ile masz teraz aktywnych kredytów, pożyczek i kart (łącznie)?',
     [('a0', 'Żadnego', 7), ('a2', '1–2', 10), ('a4', '3–4', 6), ('a5', '5 lub więcej', 2)]),
    ('chw', 'Czy w ostatnich 12 miesiącach miałeś pożyczkę pozabankową (chwilówkę)?',
     [('nie', 'Nie', 10), ('splac', 'Tak, już spłaconą', 5), ('akt', 'Tak, nadal spłacam', 0)]),
    ('nowe', 'Ile nowych kredytów, kart lub rat wziąłeś w ostatnich 6 miesiącach?', [('n0', 'Żadnego', 5), ('n1', 'Jeden', 3), ('n2', 'Dwa lub więcej', 0)]),
]

JS = r"""
const $=id=>document.getElementById(id);
const zl=new Intl.NumberFormat('pl-PL',{style:'currency',currency:'PLN',maximumFractionDigits:0});
const P=JSON.parse($('tz-dane').textContent);
const CZ={opoz:['Terminowość spłat',35],dlug:['Długość historii',15],wyk:['Wykorzystanie limitów',15],zap:['Zapytania kredytowe',10],akt:['Liczba zobowiązań',10],chw:['Chwilówki',10],nowe:['Nowe zobowiązania',5]};
const val=n=>{const r=document.querySelector(`input[name=${n}]:checked`);return r?{k:r.value,p:+r.dataset.p}:null;};
const num=id=>{const v=parseFloat(String($(id).value).replace(',','.'));return isFinite(v)?v:0;};
function kat(s){return s>=80?['bardzo dobra','#0f9d6b']:s>=65?['dobra','#3aa655']:s>=50?['przeciętna','#d59b00']:s>=35?['słaba','#e8762c']:['bardzo słaba','#d64545'];}
function pv(r,i,n){return i===0?r*n:r*(1-Math.pow(1+i,-n))/i;}
function licz(){
  let s=0,odp={};for(const [n] of P.pyt){const v=val(n);odp[n]=v;if(v)s+=v.p;}
  const ile=Object.values(odp).filter(Boolean).length,full=ile===P.pyt.length;s=Math.max(0,Math.min(100,s));
  const [kt,kc]=kat(s);
  $('sc').textContent=full?s:'–';$('kt').textContent=full?'Wiarygodność: '+kt:`Odpowiedz na pytania (${ile}/${P.pyt.length})`;$('kt').style.color=full?kc:'';
  const C=2*Math.PI*42;$('arc').setAttribute('stroke-dasharray',`${full?C*s/100:0} ${C}`);$('arc').setAttribute('stroke',kc);
  $('cz').innerHTML=Object.entries(CZ).map(([n,[t,mx]])=>{const v=odp[n];let p=v?v.p:0;if(n==='opoz'&&odp.stare)p=Math.max(0,p+odp.stare.p);const w=v?Math.max(0,p)/mx:0;
    return `<li><span>${t}</span><span>${v?Math.max(0,p)+' / '+mx:'–'}</span><span class="bar"><i style="width:${w*100}%;background:${w>=.75?'#0f9d6b':w>=.45?'#d59b00':'#d64545'}"></i></span></li>`;}).join('');
  // zdolność
  const typ=$('typ').value,hip=typ==='hip';
  const doch=num('doch'),os=Math.max(1,num('os')),opl=num('opl'),raty=num('raty'),lim=num('lim');
  const rok=num('proc')+num('buf'),n=Math.round(num('lata')*12),dsti=num('dsti')/100,kos=num('kos');
  const obc=raty+0.03*lim;
  const wolne=doch-kos*os-opl-obc,limDsti=doch*dsti-obc;
  const maxR=Math.max(0,Math.min(wolne,limDsti));
  const maxK=n>0?pv(maxR,rok/1200,n):0;
  $('b1').textContent=full?s+'/100':'–';$('b2').textContent=zl.format(Math.floor(maxK/1000)*1000);
  $('mr').textContent=zl.format(maxR);$('mk').textContent=zl.format(Math.floor(maxK/1000)*1000);
  $('mkop').textContent=`${hip?'kredyt hipoteczny':'kredyt gotówkowy'} na ${num('lata')} ${num('lata')===1?'rok':'lat'}, liczony przy oprocentowaniu ${(rok).toLocaleString('pl-PL',{maximumFractionDigits:2})}% (z buforem)`;
  $('ogr').textContent=maxR<=0?'Po kosztach życia i obecnych ratach nie zostaje nic na nową ratę.':
    (wolne<limDsti?'Ogranicza Cię budżet: dochód minus koszty życia, opłaty i obecne raty.':`Ogranicza Cię limit udziału rat w dochodzie (${Math.round(dsti*100)}%).`);
  // porady
  const T=[];
  if(odp.opoz&&odp.opoz.k!=='nie')T.push('Spłacaj wszystko w terminie. Terminowość to najważniejszy czynnik, a każdy kolejny miesiąc bez opóźnień poprawia ocenę.');
  if(odp.wyk&&['w60','w90','w100'].includes(odp.wyk.k))T.push('Zmniejsz wykorzystanie limitów na kartach i w koncie poniżej 30%. Nieużywaną kartę rozważ zamknąć: bank liczy limit jako zobowiązanie (u nas 3% limitu miesięcznie).');
  if(odp.zap&&['z5','z6'].includes(odp.zap.k))T.push('Wstrzymaj się z kolejnymi wnioskami przez kilka miesięcy. Wiele zapytań w krótkim czasie wygląda na pilną potrzebę pieniędzy.');
  if(odp.chw&&odp.chw.k!=='nie')T.push('Unikaj chwilówek. Dla banku to sygnał problemów z płynnością, a ich koszt jest bardzo wysoki.');
  if(odp.akt&&odp.akt.k==='a5')T.push('Dużo zobowiązań naraz obniża ocenę i zdolność. Rozważ konsolidację: <a href="../kredyty-konsolidacyjne/">ranking kredytów konsolidacyjnych</a>.');
  if(odp.dlug&&odp.dlug.k==='brak')T.push('Brak historii kredytowej nie jest zły, ale bank wie o Tobie mniej. Mały zakup na raty lub karta spłacana w terminie budują historię.');
  if(maxR<=0)T.push('Na razie nie stać Cię na nową ratę. Zwiększ dochód, zmniejsz stałe koszty albo spłać część obecnych zobowiązań.');
  if(full&&s>=80&&maxR>0)T.push(`Twój profil wygląda dobrze. Porównaj oferty: <a href="../${hip?'kredyty-hipoteczne':'kredyty-gotowkowe'}/">ranking ${hip?'kredytów hipotecznych':'kredytów gotówkowych'}</a>.`);
  $('rad').innerHTML=T.length?T.map(x=>`<li>${x}</li>`).join(''):'<li>Odpowiedz na pytania, a podpowiemy, co poprawić.</li>';
}
function ustawTyp(){const h=$('typ').value==='hip';$('proc').value=h?P.proc_hip:P.proc_got;$('buf').value=h?2.5:0;$('lata').value=h?25:5;licz();}
document.addEventListener('input',licz);document.addEventListener('change',e=>{if(e.target.id==='typ')ustawTyp();else licz();});
ustawTyp();
"""


def strona(d, stan):
    of = d['oferty']
    got = sorted([o for o in of.get('gotowkowe', []) if o.get('proc') is not None and o.get('rrso') is not None], key=lambda o: o['rrso'])
    hip = sorted([o for o in of.get('hipoteczne', []) if o.get('proc') is not None and not re.search('stał', o.get('rodzaj') or '', re.I)],
                 key=lambda o: o['proc'])
    proc_got = round(got[0]['proc'], 2) if got else 10.0
    proc_hip = round(hip[0]['proc'], 2) if hip else 7.0
    dane = {'pyt': [[n, [[k, p] for k, _, p in o]] for n, _, o in PYT], 'proc_got': proc_got, 'proc_hip': proc_hip}
    pytania = ''.join(
        f'<div class="q" role="radiogroup" aria-label="{e(t)}"><b>{i}. {e(t)}</b><div class="opts">'
        + ''.join(f'<label><input type="radio" name="{n}" value="{k}" data-p="{p}">{e(lab)}</label>' for k, lab, p in o) + '</div></div>'
        for i, (n, t, o) in enumerate(PYT, 1))
    url = R.SITE + 'test-zdolnosci-kredytowej/'
    title = 'Test zdolności kredytowej i wiarygodności – bezpłatnie, bez logowania | kapitał'
    desc = ('Sprawdź za darmo i anonimowo, ile możesz pożyczyć i jak bank może ocenić Twoją wiarygodność kredytową. '
            'Samoocena w 2 minuty, bez logowania, bez podawania PESEL i bez zapytania w BIK.')
    faq = [('Czy ten test to raport BIK?', 'Nie. To anonimowa samoocena na podstawie Twoich odpowiedzi. Nie mamy dostępu do danych BIK i nie wysyłamy nigdzie żadnych danych. '
            'Pokazuje, jak czynniki znane z oceny kredytowej mogą wpłynąć na decyzję banku.'),
           ('Czy test zostawia ślad w BIK?', 'Nie. Nie składasz wniosku ani zapytania kredytowego, wszystko liczy Twoja przeglądarka.'),
           ('Jak za darmo sprawdzić swoje dane w BIK?', 'Raz na 6 miesięcy możesz bezpłatnie poprosić BIK o informację o przetwarzanych o Tobie danych (tzw. informacja ustawowa). '
            'Warto to zrobić przed wnioskiem o duży kredyt, żeby wyłapać błędy.'),
           ('Od czego zależy zdolność kredytowa?', 'Od dochodu, kosztów utrzymania gospodarstwa domowego, obecnych rat i limitów na kartach, okresu kredytu i oprocentowania. '
            'Banki liczą ratę przy wyższym oprocentowaniu niż obecne (bufor) i ograniczają udział wszystkich rat w dochodzie.')]
    ld = [{'@context': 'https://schema.org', '@type': 'WebApplication', 'name': 'Test zdolności kredytowej i wiarygodności', 'url': url,
           'applicationCategory': 'FinanceApplication', 'operatingSystem': 'Dowolny (przeglądarka)', 'inLanguage': 'pl', 'isAccessibleForFree': True,
           'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'PLN'}},
          {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
              {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faq]}]
    extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n<style>{CSS}</style>\n'
    pole = lambda i, lab, v, small='', step='any': (f'<label for="{i}">{lab}<input id="{i}" type="number" inputmode="decimal" min="0" step="{step}" value="{v}">'
                                                  + (f'<small>{small}</small>' if small else '') + '</label>')
    return f"""{R.glowa(title, desc, url, '../', 'website', extra)}
<body>
{R.naglowek('../', 'test-zdolnosci-kredytowej')}
<main style="max-width:1120px">
<div class="crumb"><a href="../">Kapitał</a> › Test zdolności kredytowej</div>
<h1>Test zdolności kredytowej i wiarygodności</h1>
<p class="lead">Sprawdź w 2 minuty, ile możesz pożyczyć i jak bank może ocenić Twoją wiarygodność. Za darmo, anonimowo, bez logowania i bez zapytania w BIK.</p>
<p class="uwaga">To samoocena, a nie raport BIK: wynik liczymy z Twoich odpowiedzi według czynników, na które patrzą banki. Nic nie jest wysyłane ani zapisywane.</p>
<div class="tz">
<div>
<section class="tzbox"><h2>1. Twoja historia kredytowa</h2>{pytania}</section>
<section class="tzbox" style="margin-top:18px"><h2>2. Twój budżet</h2>
<div class="f">
<label for="typ">Rodzaj kredytu<select id="typ"><option value="got">Kredyt gotówkowy</option><option value="hip">Kredyt hipoteczny</option></select></label>
{pole('doch', 'Dochód netto gospodarstwa (zł/mies.)', 7000, 'wszystkich kredytobiorców razem', 100)}
{pole('os', 'Liczba osób w gospodarstwie', 2, '', 1)}
{pole('kos', 'Koszty utrzymania na osobę (zł/mies.)', 1000, 'jedzenie, ubrania, transport; banki przyjmują własne minimum', 50)}
{pole('opl', 'Stałe opłaty (zł/mies.)', 800, 'czynsz, media, ubezpieczenia, alimenty', 50)}
{pole('raty', 'Obecne raty (zł/mies.)', 0, 'kredyty, pożyczki, raty sklepowe', 50)}
{pole('lim', 'Suma limitów kart i w koncie (zł)', 0, 'liczymy 3% limitu jako ratę', 500)}
{pole('lata', 'Okres kredytu (lata)', 5, '', 1)}
{pole('proc', 'Oprocentowanie (%)', proc_got, 'domyślnie najniższe z naszego zestawienia', 0.01)}
{pole('buf', 'Bufor na wzrost stóp (pp)', 0, 'przy hipotece ze zmienną stopą banki doliczają bufor', 0.1)}
{pole('dsti', 'Maks. udział rat w dochodzie (%)', 40, 'zwykle 40–50%, zależnie od banku i dochodu', 1)}
</div></section>
</div>
<aside class="wynik" id="wynik" aria-live="polite">
<section class="tzbox"><h2>Wskaźnik wiarygodności</h2>
<div class="gauge"><svg width="110" height="110" viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="42" fill="none" stroke="var(--line)" stroke-width="10"/>
<circle id="arc" cx="50" cy="50" r="42" fill="none" stroke-width="10" stroke-linecap="round" transform="rotate(-90 50 50)" stroke-dasharray="0 264"/></svg>
<div><div class="score"><span id="sc">–</span><small style="font-size:16px"> / 100</small></div><div class="kat" id="kt"></div></div></div>
<ul class="czynniki" id="cz"></ul></section>
<section class="tzbox"><h2>Zdolność kredytowa</h2>
<div>Maksymalna rata: <span class="big2" id="mr"></span></div>
<div>Możesz pożyczyć ok.: <span class="big2" id="mk"></span></div>
<p class="uwaga" id="mkop"></p><p class="uwaga" id="ogr"></p></section>
<section class="tzbox"><h2>Co poprawić</h2><ul class="porady" id="rad"></ul></section>
</aside>
</div>
<h2>Jak liczymy</h2>
<div class="prose">
<p><b>Wskaźnik wiarygodności (0–100)</b> to nasz model oparty na czynnikach, które banki i biura kredytowe opisują jako najważniejsze:
terminowość spłat (do 35 pkt, minus 10 za poważne opóźnienia w ostatnich 5 latach), długość historii (15), wykorzystanie limitów (15),
liczba zapytań kredytowych (10), liczba zobowiązań (10), chwilówki (10) i nowe zobowiązania (5). Wagi są przybliżeniem: każdy bank ma własny model
i nie publikuje go, a ocena BIK opiera się na pełnej historii z banków. Traktuj wynik jako wskazówkę, a nie gwarancję decyzji.</p>
<p><b>Zdolność kredytowa</b>: od dochodu odejmujemy koszty utrzymania wszystkich osób, stałe opłaty, obecne raty i 3% limitów na kartach.
Rata nie może też przekroczyć wybranego udziału w dochodzie. Z tej raty liczymy kwotę kredytu przy oprocentowaniu powiększonym o bufor.
Banki liczą podobnie, ale z własnymi założeniami, więc ich wynik może się różnić.</p>
</div>
<h2>Najczęstsze pytania</h2>
{''.join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in faq)}
<p><a class="cta" href="../#ile-moge-pozyczyc">Policz dokładniej w kalkulatorze „Ile mogę pożyczyć”</a></p>
{R.stopka('../')}
</main>
<div class="tzbar" aria-hidden="true"><span>Wiarygodność <b id="b1">–</b> · pożyczysz ok. <b id="b2">–</b></span><a href="#wynik">Wynik ↓</a></div>
<script id="tz-dane" type="application/json">{json.dumps(dane)}</script>
<script>{JS}</script>
</body>
</html>
"""

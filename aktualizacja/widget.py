"""Widget „Lokata, konto czy obligacje?” do osadzenia na innych stronach (iframe) i strona z kodem do skopiowania.

widget/index.html          – sam widget (noindex, bez cookies), dane ofert wbudowane przy każdej aktualizacji
widget-na-strone/index.html – opis, podgląd, konfigurator kodu i zasady korzystania

Wzory liczenia zysku są kopiowane z index.html (te same funkcje co w porównywarce na stronie głównej),
więc widget zawsze liczy tak samo jak serwis.
"""
import json, re

R = None  # moduł rankingi (SITE, e, szablon, ZNAK)

FUNKCJE = ['r2', 'lokata', 'capFrom', 'zyskLok', 'belkaOf', 'promoMies', 'zyskKontoN', 'zyskOblN', 'kontaPelne']
POLA = ['bank', 'nazwa', 'proc', 'okres_mies', 'min', 'max', 'kapitalizacja', 'spec', 'koniec', 'okres_promocji_mies',
        'proc_po', 'oplata', 'symbol']


def wytnij(js, nazwa):
    """Źródło funkcji z index.html: `function nazwa(...){...}` (dopasowanie nawiasów) albo `const nazwa=...;` (jedna linia)."""
    m = re.search(r'^function ' + nazwa + r'\(', js, re.M)
    if m:
        i = js.index('{', m.end()); g = 0
        for j in range(i, len(js)):
            g += {'{': 1, '}': -1}.get(js[j], 0)
            if g == 0:
                return js[m.start():j + 1]
    m = re.search(r'^const ' + nazwa + r'=.*$', js, re.M)
    if m:
        return m.group(0)
    raise ValueError(f'widget: brak funkcji {nazwa} w index.html')


def dane(d, dzis):
    akt = lambda o: not (o.get('koniec') and o['koniec'] < dzis)
    of = d['oferty']
    maly = lambda o: {**{k: o[k] for k in POLA if o.get(k) not in (None, '', False)},
                      **({'warunki': 'austriacki'} if re.search('austriack', o.get('warunki') or '', re.I) else {})}
    return {'lokaty': [maly(o) for o in of.get('lokaty', []) if akt(o) and o.get('proc') is not None
                       and not re.search('fundusz', o.get('nazwa') or '', re.I)],
            'konta': [maly(o) for o in of.get('konta', []) if akt(o) and o.get('proc') is not None],
            'obligacje': [maly(o) for o in of.get('obligacje', []) if akt(o) and o.get('proc') is not None
                          and not re.search(r'beneficjent|800\+', o.get('warunki') or '', re.I)]}


def widget(d, stan, index_html, dzis):
    js = index_html.split('<script>\n')[1].split('</script>')[0]
    funkcje = '\n'.join(wytnij(js, n) for n in FUNKCJE)
    S, e = R.SITE, R.e
    of = json.dumps(dane(d, dzis), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Lokata, konto czy obligacje? – widget kapitał</title>
<link rel="canonical" href="{e(S)}widget-na-strone/">
<link rel="stylesheet" href="../fonts/fonts.css">
<style>
:root{{--mint:#0f9d6b;--gold:#c99400;--bg:#fff;--fg:#12235a;--mu:#5b6785;--li:#dfe4ef;--ac:#0f9d6b;--acs:#e4f5ee;--in:#f4f6fb}}
:root[data-m="ciemny"]{{--bg:#0f1a3a;--fg:#eef2ff;--mu:#a9b4d0;--li:#26335c;--ac:#34d399;--acs:#123a33;--in:#17244d}}
@media (prefers-color-scheme:dark){{:root:not([data-m="jasny"]){{--bg:#0f1a3a;--fg:#eef2ff;--mu:#a9b4d0;--li:#26335c;--ac:#34d399;--acs:#123a33;--in:#17244d}}}}
*{{box-sizing:border-box}}
html,body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.4 Manrope,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
.w{{border:1px solid var(--li);border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:10px;min-height:100vh}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:8px}}
.top a{{display:flex;align-items:center;gap:6px;color:var(--fg);text-decoration:none;font-weight:800;font-size:12px;letter-spacing:.06em;text-transform:uppercase}}
.kmark{{width:20px;height:20px;overflow:visible}}
@media (max-width:380px){{.w{{padding:10px;gap:8px}}h1{{font-size:16px}}input{{width:7.5em}}.r{{padding:8px 9px}}.r b{{font-size:17px}}}}
h1{{margin:0;font-size:17px;line-height:1.25}}
form{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px;color:var(--mu)}}
input,select{{font:inherit;font-size:15px;color:var(--fg);background:var(--in);border:1px solid var(--li);border-radius:8px;padding:6px 8px}}
input{{width:9em;font-variant-numeric:tabular-nums}}
.r{{border:1px solid var(--li);border-radius:10px;padding:9px 11px;display:grid;grid-template-columns:1fr auto;gap:2px 10px;align-items:baseline}}
.r small{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--mu);font-weight:700}}
.r b{{font-size:19px;font-variant-numeric:tabular-nums;white-space:nowrap}}
.r span{{grid-column:1/-1;font-size:12px;color:var(--mu)}}
.r.win{{border:2px solid var(--ac);background:var(--acs)}}.r.win small::after{{content:" · najwięcej na rękę";color:var(--ac)}}
.f{{font-size:11.5px;color:var(--mu);margin-top:auto}}.f a{{color:var(--ac);font-weight:700}}
</style>
</head>
<body>
<div class="w">
<div class="top"><a href="{e(S)}" target="_blank" rel="noopener">{R.ZNAK}kapitał</a></div>
<h1>Lokata, konto czy obligacje?</h1>
<form onsubmit="return false"><label>Mam <input id="k" type="number" min="100" step="1000" value="20000" inputmode="numeric"> zł</label>
<label>na <select id="n"><option value="3">3 miesiące</option><option value="6">6 miesięcy</option><option value="12" selected>12 miesięcy</option></select></label></form>
<div id="out" aria-live="polite"></div>
<p class="f">Zysk na rękę po podatku Belki, z oficjalnych stron banków i MF, stan na {e(stan)}. Promocje mogą mieć warunki.
<a id="wiecej" href="{e(S)}#oferty" target="_blank" rel="noopener">Wszystkie oferty i warunki na kapitalnie.eu →</a></p>
</div>
<script>
const DZIS={json.dumps(dzis)},OF={of};
{funkcje}
const $=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c]);
const zl=v=>Math.round(v).toLocaleString('pl-PL')+' zł',pr=v=>String(v).replace('.',',')+'%';
const p=new URLSearchParams(location.search);
if(+p.get('kwota')>=100)$('k').value=Math.round(+p.get('kwota'));if(['3','6','12'].includes(p.get('okres')))$('n').value=p.get('okres');
if(['jasny','ciemny'].includes(p.get('motyw')))document.documentElement.dataset.m=p.get('motyw');
function licz(){{const K=+$('k').value||0,N=+$('n').value;
  const best=(L,f)=>L.map(o=>({{o,z:f(o)}})).filter(x=>x.z!=null&&x.z>0).sort((a,b)=>b.z-a.z)[0];
  const w=[['Lokata','najlepsze-lokaty',best(OF.lokaty,o=>Math.abs((o.okres_mies||0)-N)<0.6?zyskLok(o,K):null)],
    ['Konto oszczędnościowe','najlepsze-konta-oszczednosciowe',best(kontaPelne(),o=>zyskKontoN(o,K,N))],
    ['Obligacje skarbowe','obligacje-skarbowe',best(OF.obligacje,o=>zyskOblN(o,K,N))]];
  const top=Math.max(...w.map(x=>x[2]?x[2].z:-1));
  $('out').innerHTML=K<100?'<p class="f">Wpisz kwotę od 100 zł.</p>':w.map(([t,s,x])=>x
    ?`<a class="r${{x.z===top?' win':''}}" href="{e(S)}${{s}}/" target="_blank" rel="noopener" style="color:inherit;text-decoration:none;margin-bottom:8px"><small>${{t}}</small><b>+${{zl(x.z)}}</b><span>${{esc(x.o.bank==='Skarb Państwa'?x.o.nazwa:x.o.bank+' · '+x.o.nazwa)}} · ${{pr(x.o.proc)}}${{x.o.spec?' · z warunkami':''}}</span></a>`
    :`<div class="r" style="margin-bottom:8px"><small>${{t}}</small><span>brak oferty na ${{N}} mies. dla tej kwoty</span></div>`).join('');}}
$('k').addEventListener('input',licz);$('n').addEventListener('input',licz);licz();
</script>
</body>
</html>
"""


def strona(stan, d):
    S, e = R.SITE, R.e
    kod = (f'<iframe src="{S}widget/?kwota=20000&amp;okres=12" title="Porównywarka: lokata, konto czy obligacje" '
           f'width="100%" height="510" style="border:0;max-width:520px" loading="lazy"></iframe>\n'
           f'<p style="font-size:13px">Porównanie stawek: <a href="{S}">kapitalnie.eu</a></p>')
    tresc = f"""<h2>Podgląd</h2>
<div class="box" style="padding:0;border:0;background:none"><iframe id="wprev" src="../widget/index.html?kwota=20000&amp;okres=12" title="Podgląd widgetu" width="100%" height="510" style="border:0;max-width:520px"></iframe></div>
<h2>Ustaw i skopiuj kod</h2>
<div class="box" style="display:flex;flex-wrap:wrap;gap:12px;align-items:end">
<label>Domyślna kwota<br><input id="wk" type="number" min="100" step="1000" value="20000" style="font:inherit;padding:6px 8px;width:9em"> zł</label>
<label>Okres<br><select id="wn" style="font:inherit;padding:6px 8px"><option value="3">3 miesiące</option><option value="6">6 miesięcy</option><option value="12" selected>12 miesięcy</option></select></label>
<label>Kolory<br><select id="wm" style="font:inherit;padding:6px 8px"><option value="">jak w systemie czytelnika</option><option value="jasny">jasne</option><option value="ciemny">ciemne</option></select></label>
</div>
<p><textarea id="wkod" readonly rows="5" style="width:100%;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;padding:10px;border:1px solid #ccd3e3;border-radius:8px">{e(kod)}</textarea></p>
<p><button id="wcopy" type="button" class="cta" style="border:0;cursor:pointer;font:inherit">Kopiuj kod</button> <span id="wok" class="note"></span></p>
<p class="note">Wklej kod w edytorze strony jako blok HTML (w WordPressie: blok „Własny HTML”). Widget sam dopasowuje szerokość, działa na telefonach i aktualizuje się co tydzień razem z serwisem.</p>
<script>
(function(){{var S={json.dumps(S)},k=document.getElementById('wk'),n=document.getElementById('wn'),m=document.getElementById('wm'),t=document.getElementById('wkod'),pv=document.getElementById('wprev');
function q(){{return 'kwota='+Math.max(100,Math.round(+k.value||20000))+'&amp;okres='+n.value+(m.value?'&amp;motyw='+m.value:'');}}
function upd(){{t.value='<iframe src="'+S+'widget/?'+q()+'" title="Porównywarka: lokata, konto czy obligacje" width="100%" height="510" style="border:0;max-width:520px" loading="lazy"></iframe>\\n<p style="font-size:13px">Porównanie stawek: <a href="'+S+'">kapitalnie.eu</a></p>';
  pv.src='../widget/index.html?'+q().replace(/&amp;/g,'&');}}
[k,n,m].forEach(function(x){{x.addEventListener('change',upd);}});
document.getElementById('wcopy').addEventListener('click',function(){{t.select();var ok=document.getElementById('wok');
  (navigator.clipboard?navigator.clipboard.writeText(t.value):Promise.reject()).then(function(){{ok.textContent='Skopiowano.';}},function(){{document.execCommand('copy');ok.textContent='Skopiowano.';}});}});
}})();
</script>
<h2>Zasady</h2>
<ul>
<li>Widget jest <b>bezpłatny</b>, także na stronach firmowych i blogach z reklamami.</li>
<li>Zostaw pod widgetem link do kapitalnie.eu (jest w kodzie). Nie zmieniaj treści ani wyników widgetu.</li>
<li>Dane pochodzą z oficjalnych stron banków i Ministerstwa Finansów i są odświeżane co tydzień. To informacja, a nie porada ani oferta: przed decyzją czytelnik powinien sprawdzić warunki na stronie banku.</li>
<li>Kolejność wyników zależy wyłącznie od zysku na rękę dla podanej kwoty i okresu. Nikt nie płaci za miejsce w widgecie.</li>
<li>Widget nie używa cookies, reklam ani narzędzi śledzących. Jak każda strona serwisu jest wyświetlany z GitHub Pages, który technicznie przetwarza adres IP (szczegóły w <a href="../polityka-prywatnosci/">polityce prywatności</a>).</li>
</ul>"""
    faq = [('Czy widget jest darmowy?', 'Tak, również do użytku komercyjnego. Prosimy tylko o pozostawienie linku do kapitalnie.eu pod widgetem.'),
           ('Jak często widget się aktualizuje?', f'Razem z serwisem, co tydzień. Ostatnie dane: {e(stan)}.'),
           ('Czy widget zbiera dane czytelników?', 'Nie używa cookies ani narzędzi analitycznych. Wpisana kwota nie jest nigdzie wysyłana, wszystko liczy się w przeglądarce czytelnika.')]
    return R.szablon('widget-na-strone', 'Widget porównywarki lokat, kont i obligacji na Twoją stronę | kapitał',
                     'Darmowy widget „Lokata, konto czy obligacje?” do wklejenia na bloga lub stronę: aktualne stawki z oficjalnych stron banków, zysk na rękę po podatku.',
                     'Widget na Twoją stronę',
                     'Darmowa porównywarka „Lokata, konto czy obligacje?” do wklejenia na bloga albo stronę firmy. Czytelnik wpisuje kwotę i od razu widzi, '
                     'gdzie dostanie najwięcej na rękę. Dane aktualizują się same co tydzień.', stan, tresc, faq, d)

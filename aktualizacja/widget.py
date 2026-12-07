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


def widget(d, stan, index_html, dzis, pro=None):
    js = index_html.split('<script>\n')[1].split('</script>')[0]
    funkcje = '\n'.join(wytnij(js, n) for n in FUNKCJE)
    S, e = R.SITE, R.e
    of = json.dumps(dane(d, dzis), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    pro = json.dumps(pro or {}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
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
:root{{--rad:12px;--ff:Manrope,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
html,body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.4 var(--ff)}}
.w{{border:1px solid var(--li);border-radius:var(--rad);padding:14px;display:flex;flex-direction:column;gap:10px;min-height:100vh}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:8px}}
.top a{{display:flex;align-items:center;gap:6px;color:var(--fg);text-decoration:none;font-weight:800;font-size:12px;letter-spacing:.06em;text-transform:uppercase}}
.kmark{{width:20px;height:20px;overflow:visible}}
@media (max-width:380px){{.w{{padding:10px;gap:8px}}h1{{font-size:16px}}input{{width:7.5em}}.r{{padding:8px 9px}}.r b{{font-size:17px}}}}
h1{{margin:0;font-size:17px;line-height:1.25}}
form{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px;color:var(--mu)}}
input,select{{font:inherit;font-size:15px;color:var(--fg);background:var(--in);border:1px solid var(--li);border-radius:max(0px,calc(var(--rad) - 4px));padding:6px 8px}}
input{{width:9em;font-variant-numeric:tabular-nums}}
.r{{border:1px solid var(--li);border-radius:max(0px,calc(var(--rad) - 2px));padding:9px 11px;display:grid;grid-template-columns:1fr auto;gap:2px 10px;align-items:baseline}}
.r small{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--mu);font-weight:700}}
.r b{{font-size:19px;font-variant-numeric:tabular-nums;white-space:nowrap}}
.r span{{grid-column:1/-1;font-size:12px;color:var(--mu)}}
.r.win{{border:2px solid var(--ac);background:var(--acs)}}.r.win small::after{{content:" · najwięcej na rękę";color:var(--ac)}}
.f{{font-size:11.5px;color:var(--mu);margin-top:auto}}.f a{{color:var(--ac);font-weight:700}}
.pp{{margin:0;font-size:13px;font-weight:600;color:var(--fg);border-left:3px solid var(--ac);padding:2px 0 2px 9px;white-space:pre-line}}
.pv{{margin:0;font-size:11px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#7a5600;background:#fff3cd;border:1px dashed #c99400;border-radius:6px;padding:4px 8px;text-align:center}}
</style>
</head>
<body>
<div class="w">
<div class="top" id="znak"><a href="{e(S)}" target="_blank" rel="noopener">{R.ZNAK}kapitał</a></div>
<h1 id="tyt">Lokata, konto czy obligacje?</h1>
<form onsubmit="return false"><label>Mam <input id="k" type="number" min="100" step="1000" value="20000" inputmode="numeric"> zł</label>
<label>na <select id="n"><option value="3">3 miesiące</option><option value="6">6 miesięcy</option><option value="12" selected>12 miesięcy</option></select></label></form>
<div id="out" aria-live="polite"></div>
<p class="pp" id="podpis" hidden></p>
<p class="f">Zysk na rękę po podatku Belki, z oficjalnych stron banków i MF, stan na {e(stan)}. Promocje mogą mieć warunki.
<a id="wiecej" href="{e(S)}#oferty" target="_blank" rel="noopener">Wszystkie oferty i warunki na kapitalnie.eu →</a></p>
</div>
<script>
const DZIS={json.dumps(dzis)},OF={of},PRO={pro};
{funkcje}
const $=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c]);
const zl=v=>Math.round(v).toLocaleString('pl-PL')+' zł',pr=v=>String(v).replace('.',',')+'%';
const p=new URLSearchParams(location.search);
// Widget Pro (patroni z widget-pro.txt): tylko wygląd i zakres, wyniki i kolejność bez zmian.
// ?podglad=… to podgląd z formularza na stronie widgetu: te same ustawienia, ale ze znakiem serwisu i paskiem „Podgląd”.
const ZAK={{'wszystko':['lokaty','konta','obligacje'],'lokaty':['lokaty'],'konta':['konta'],'obligacje':['obligacje'],'lokaty+konta':['lokaty','konta'],'lokaty+obligacje':['lokaty','obligacje'],'konta+obligacje':['konta','obligacje']}};
const FF={{'manrope':'Manrope,system-ui,-apple-system,"Segoe UI",Arial,sans-serif','systemowa':'system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif','szeryfowa':'Georgia,"Times New Roman",serif'}};
function czysc(c){{c=c&&typeof c==='object'?c:{{}};const o={{}},t=(v,n)=>String(v).replace(/[<>;\\u0000-\\u001f]/g,' ').trim().slice(0,n);
  if(/^#[0-9a-f]{{6}}$/i.test(c.kolor||''))o.kolor=c.kolor.toLowerCase();if(c.tytul)o.tytul=t(c.tytul,70);if(c.podpis)o.podpis=t(c.podpis,140);
  if(Array.isArray(c.zakres))o.zakres=c.zakres.filter(x=>['lokaty','konta','obligacje'].includes(x));else if(ZAK[c.zakres])o.zakres=ZAK[c.zakres];
  if(+c.kwota>=100&&+c.kwota<=1e8)o.kwota=Math.round(+c.kwota);if(['3','6','12'].includes(String(c.okres)))o.okres=String(c.okres);
  if(['jasny','ciemny'].includes(c.motyw))o.motyw=c.motyw;if(c.zaokraglenie!==undefined&&c.zaokraglenie!==''&&+c.zaokraglenie>=0&&+c.zaokraglenie<=24)o.zaokraglenie=Math.round(+c.zaokraglenie);
  if(FF[c.czcionka])o.czcionka=c.czcionka;return o;}}
let KL=Object.prototype.hasOwnProperty.call(PRO,p.get('klient')||'')?czysc(PRO[p.get('klient')]):null,PODGLAD=false;
if(!KL&&p.get('podglad')){{try{{KL=czysc(JSON.parse(decodeURIComponent(escape(atob(p.get('podglad'))))));PODGLAD=true;}}catch(_){{KL=null;}}}}
const root=document.documentElement.style;
if(KL){{if(KL.kwota)$('k').value=KL.kwota;if(KL.okres)$('n').value=KL.okres;if(KL.motyw)document.documentElement.dataset.m=KL.motyw;
  if(KL.tytul)$('tyt').textContent=KL.tytul;if(KL.kolor){{root.setProperty('--ac',KL.kolor);root.setProperty('--acs',KL.kolor+'1f');}}
  if(KL.zaokraglenie!==undefined)root.setProperty('--rad',KL.zaokraglenie+'px');if(KL.czcionka)root.setProperty('--ff',FF[KL.czcionka]);
  if(KL.podpis){{$('podpis').textContent=KL.podpis;$('podpis').hidden=false;}}
  if(PODGLAD){{const b=document.createElement('p');b.className='pv';b.textContent='Podgląd Widgetu Pro · wersja dla patronów';$('znak').after(b);}}
  else{{$('znak').remove();$('wiecej').textContent='Szczegóły i warunki ofert →';}}}}
if(+p.get('kwota')>=100)$('k').value=Math.round(+p.get('kwota'));if(['3','6','12'].includes(p.get('okres')))$('n').value=p.get('okres');
if(['jasny','ciemny'].includes(p.get('motyw')))document.documentElement.dataset.m=p.get('motyw');
function licz(){{const K=+$('k').value||0,N=+$('n').value;
  const best=(L,f)=>L.map(o=>({{o,z:f(o)}})).filter(x=>x.z!=null&&x.z>0).sort((a,b)=>b.z-a.z)[0];
  const w=[['Lokata','najlepsze-lokaty','lokaty',()=>best(OF.lokaty,o=>Math.abs((o.okres_mies||0)-N)<0.6?zyskLok(o,K):null)],
    ['Konto oszczędnościowe','najlepsze-konta-oszczednosciowe','konta',()=>best(kontaPelne(),o=>zyskKontoN(o,K,N))],
    ['Obligacje skarbowe','obligacje-skarbowe','obligacje',()=>best(OF.obligacje,o=>zyskOblN(o,K,N))]]
    .filter(x=>!(KL&&KL.zakres)||KL.zakres.includes(x[2])).map(([t,s,,f])=>[t,s,f()]);
  const top=Math.max(...w.map(x=>x[2]?x[2].z:-1));
  $('out').innerHTML=K<100?'<p class="f">Wpisz kwotę od 100 zł.</p>':w.map(([t,s,x])=>x
    ?`<a class="r${{x.z===top?' win':''}}" href="{e(S)}${{s}}/" target="_blank" rel="noopener" style="color:inherit;text-decoration:none;margin-bottom:8px"><small>${{t}}</small><b>+${{zl(x.z)}}</b><span>${{esc(x.o.bank==='Skarb Państwa'?x.o.nazwa:x.o.bank+' · '+x.o.nazwa)}} · ${{pr(x.o.proc)}}${{x.o.spec?' · z warunkami':''}}</span></a>`
    :`<div class="r" style="margin-bottom:8px"><small>${{t}}</small><span>brak oferty na ${{N}} mies. dla tej kwoty</span></div>`).join('');}}
$('k').addEventListener('input',licz);$('n').addEventListener('input',licz);licz();
</script>
</body>
</html>
"""


PRO_FORM = '<style>#pf label{font-size:14px}#pf input:not([type=color]):not([type=range]),#pf select{font:inherit;font-size:15px;padding:7px 9px;border:1px solid #ccd3e3;border-radius:8px;width:100%;max-width:100%;box-sizing:border-box;margin-top:4px;background:#fff;color:#12235a}</style>\n<h3 id="pro-formularz">Ustaw swój Widget Pro</h3>\n<p class="note">Wypełnij pola, a podgląd od razu pokaże efekt. Na końcu skopiuj wiadomość i wyślij ją na Patronite albo e-mailem. Formularz niczego nie wysyła sam: wszystko dzieje się w Twojej przeglądarce.</p>\n<div class="box" id="pf" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px 16px">\n<label>1. Adres strony z widgetem<br><input id="pf-www" type="url" placeholder="https://twojastrona.pl" maxlength="200"></label>\n<label>2. Nazwa firmy lub bloga<br><input id="pf-nazwa" type="text" placeholder="Biuro Kowalski" maxlength="60"></label>\n<label>3. Kolor akcentu<br><span style="display:flex;gap:8px;align-items:center"><input id="pf-kolor" type="color" value="#0f9d6b" style="width:48px;height:36px;padding:2px"><input id="pf-kolor-t" type="text" value="#0f9d6b" maxlength="7" style="width:7em"></span></label>\n<label>4. Tytuł nad widgetem (do 70 znaków)<br><input id="pf-tytul" type="text" maxlength="70" placeholder="Lokata, konto czy obligacje?"></label>\n<label>5. Co porównywać?<br><select id="pf-zakres"><option value="wszystko">wszystko: lokaty, konta, obligacje</option><option value="lokaty">tylko lokaty</option><option value="konta">tylko konta oszczędnościowe</option><option value="obligacje">tylko obligacje</option><option value="lokaty+konta">lokaty i konta</option><option value="lokaty+obligacje">lokaty i obligacje</option><option value="konta+obligacje">konta i obligacje</option></select></label>\n<label>6. Domyślna kwota<br><input id="pf-kwota" type="number" min="100" step="1000" value="20000" style="width:9em"> zł</label>\n<label>7. Domyślny okres<br><select id="pf-okres"><option value="3">3 miesiące</option><option value="6">6 miesięcy</option><option value="12" selected>12 miesięcy</option></select></label>\n<label>8. Kolory<br><select id="pf-motyw"><option value="">jak w systemie czytelnika</option><option value="jasny">jasne</option><option value="ciemny">ciemne</option></select></label>\n<label style="grid-column:1/-1">9. Podpis pod wynikami (opcjonalnie, do 140 znaków)<br><input id="pf-podpis" type="text" maxlength="140" placeholder="Masz pytania? Zadzwoń: 600 000 000" style="width:100%"></label>\n<label>10. Zaokrąglenie rogów: <b id="pf-rad-v">12</b> px<br><input id="pf-rad" type="range" min="0" max="24" value="12" style="width:100%"></label>\n<label>11. Czcionka<br><select id="pf-ff"><option value="manrope">Manrope (jak kapitał)</option><option value="systemowa">systemowa (jak większość stron)</option><option value="szeryfowa">szeryfowa (klasyczna)</option></select></label>\n</div>\n<h3>Podgląd</h3>\n<div class="box" style="padding:0;border:0;background:none"><iframe id="pf-prev" title="Podgląd Widgetu Pro" width="100%" height="560" style="border:0;max-width:520px"></iframe></div>\n<h3>Wiadomość do wysłania</h3>\n<p><textarea id="pf-msg" readonly rows="11" style="width:100%;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;padding:10px;border:1px solid #ccd3e3;border-radius:8px"></textarea></p>\n<p><button id="pf-copy" type="button" class="cta" style="border:0;cursor:pointer;font:inherit">Kopiuj wiadomość</button> __MAILBTN__ <span id="pf-ok" class="note"></span></p>\n<p class="note">Wklej wiadomość na Patronite (wiadomość do twórcy) albo wyślij e-mailem. Gotowy kod widgetu dostaniesz po ustawieniu, zwykle w ciągu kilku dni.</p>\n<script>\n(function(){\nvar S=__SITE__,M=__MAIL__,$=function(i){return document.getElementById(i);};\nfunction slug(t){var m={\'ą\':\'a\',\'ć\':\'c\',\'ę\':\'e\',\'ł\':\'l\',\'ń\':\'n\',\'ó\':\'o\',\'ś\':\'s\',\'ź\':\'z\',\'ż\':\'z\'};return String(t||\'\').toLowerCase().replace(/[ąćęłńóśźż]/g,function(c){return m[c];}).replace(/[^a-z0-9]+/g,\'-\').replace(/^-+|-+$/g,\'\').slice(0,40);}\nfunction czyste(t){return String(t||\'\').replace(/[<>;\\n\\r]/g,\' \').replace(/\\s+/g,\' \').trim();}\nfunction ust(){var k=$(\'pf-kolor-t\').value.trim();return {kolor:/^#[0-9a-fA-F]{6}$/.test(k)?k.toLowerCase():\'\',tytul:czyste($(\'pf-tytul\').value).slice(0,70),zakres:$(\'pf-zakres\').value,\n  kwota:Math.max(100,Math.round(+$(\'pf-kwota\').value||20000)),okres:$(\'pf-okres\').value,motyw:$(\'pf-motyw\').value,podpis:czyste($(\'pf-podpis\').value).slice(0,140),\n  zaokraglenie:+$(\'pf-rad\').value,czcionka:$(\'pf-ff\').value};}\nfunction upd(){var u=ust(),kl=slug($(\'pf-nazwa\').value)||\'twoja-nazwa\';$(\'pf-rad-v\').textContent=u.zaokraglenie;\n  var c={};for(var x in u){if(u[x]!==\'\'&&u[x]!==undefined)c[x]=u[x];}\n  $(\'pf-prev\').src=\'../widget/index.html?podglad=\'+encodeURIComponent(btoa(unescape(encodeURIComponent(JSON.stringify(c)))));\n  var linia=kl+\': \'+Object.keys(c).map(function(x){return x+\'=\'+c[x];}).join(\'; \');\n  var msg=\'Dzień dobry, proszę o ustawienie Widgetu Pro.\\n\\nStrona: \'+(czyste($(\'pf-www\').value)||\'(nie podano)\')+\'\\nNazwa: \'+(czyste($(\'pf-nazwa\').value)||\'(nie podano)\')+\n    \'\\n\\nLinijka do widget-pro.txt:\\n\'+linia+\'\\n\\nKod widgetu (zadziała po ustawieniu):\\n<iframe src="\'+S+\'widget/?klient=\'+kl+\'" title="Porównywarka: lokata, konto czy obligacje" width="100%" height="510" style="border:0;max-width:520px" loading="lazy"></iframe>\';\n  $(\'pf-msg\').value=msg;var mb=$(\'pf-mail\');if(mb)mb.href=\'mailto:\'+M+\'?subject=\'+encodeURIComponent(\'Widget Pro: \'+kl)+\'&body=\'+encodeURIComponent(msg);}\n$(\'pf-kolor\').addEventListener(\'input\',function(){$(\'pf-kolor-t\').value=this.value;upd();});\n$(\'pf-kolor-t\').addEventListener(\'input\',function(){if(/^#[0-9a-fA-F]{6}$/.test(this.value))$(\'pf-kolor\').value=this.value;upd();});\nArray.prototype.forEach.call(document.querySelectorAll(\'#pf input,#pf select\'),function(x){x.addEventListener(\'input\',upd);x.addEventListener(\'change\',upd);});\n$(\'pf-copy\').addEventListener(\'click\',function(){var t=$(\'pf-msg\');t.select();var ok=$(\'pf-ok\');\n  (navigator.clipboard?navigator.clipboard.writeText(t.value):Promise.reject()).then(function(){ok.textContent=\'Skopiowano.\';},function(){document.execCommand(\'copy\');ok.textContent=\'Skopiowano.\';});});\nupd();})();\n</script>'


def strona(stan, d):
    S, e = R.SITE, R.e
    ws = R.WSPARCIE
    pro = ws.get('widget_pro_cena') and ws.get('patronite')
    import prawne
    mail = prawne.wczytaj_operatora(R.ROOT).get('email', '') if getattr(R, 'ROOT', '') else ''
    pro_html = f"""<h2 id="pro">Widget Pro dla patronów</h2>
<div class="box">
<p><b>{e(ws.get('widget_pro_cena') or '')} zł miesięcznie na Patronite</b>, próg „Widget Pro”. Dla blogów, doradców, biur rachunkowych i portali, które chcą widget we własnych barwach:</p>
<ul>
<li>własny kolor i własny tytuł, np. „Gdzie odłożyć pieniądze? – Biuro Kowalski”,</li>
<li>bez znaku kapitał w nagłówku i bez obowiązkowego linku pod widgetem,</li>
<li>wybrany zakres: tylko lokaty, tylko konta, tylko obligacje albo wszystko,</li>
<li>aktualizacja danych co tydzień, jak w wersji bezpłatnej.</li>
</ul>
<p>Pro zmienia <b>wyłącznie wygląd</b>: wyniki i kolejność ofert są zawsze takie same jak w serwisie. Wersja Pro nie jest dostępna dla banków ani instytucji, których oferty porównujemy.</p>
<p><a class="cta" href="{e(ws.get('patronite') or '')}" target="_blank" rel="noopener">Zostań patronem z Widgetem Pro</a></p>
<p class="note">Po dołączeniu wypełnij formularz poniżej i wyślij wiadomość z ustawieniami. W ciągu kilku dni dostaniesz swój kod. Po zakończeniu wsparcia widget wraca do wersji bezpłatnej.
Potrzebujesz kalkulatora albo widgetu na zamówienie? Napisz{': <a href="mailto:' + e(mail) + '">' + e(mail) + '</a>' if mail else ' przez Patronite'}.</p>
</div>
{PRO_FORM.replace('__SITE__', json.dumps(S)).replace('__MAIL__', json.dumps(mail)).replace('__MAILBTN__', '<a id="pf-mail" class="cta" style="background:none;color:inherit;border:1px solid currentColor" href="#">Wyślij e-mailem</a>' if mail else '')}""" if pro else ''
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
{pro_html}
<h2>Zasady</h2>
<ul>
<li>Widget jest <b>bezpłatny</b>, także na stronach firmowych i blogach z reklamami.</li>
<li>Zostaw pod widgetem link do kapitalnie.eu (jest w kodzie). Nie zmieniaj treści ani wyników widgetu.{' Wersja Pro dla patronów nie wymaga linku.' if pro else ''}</li>
<li>Dane pochodzą z oficjalnych stron banków i Ministerstwa Finansów i są odświeżane co tydzień. To informacja, a nie porada ani oferta: przed decyzją czytelnik powinien sprawdzić warunki na stronie banku.</li>
<li>Kolejność wyników zależy wyłącznie od zysku na rękę dla podanej kwoty i okresu. Nikt nie płaci za miejsce w widgecie.</li>
<li>Widget nie używa cookies, reklam ani narzędzi śledzących. Jak każda strona serwisu jest wyświetlany z GitHub Pages, który technicznie przetwarza adres IP (szczegóły w <a href="../polityka-prywatnosci/">polityce prywatności</a>).</li>
</ul>"""
    faq = [('Czy widget jest darmowy?', 'Tak, również do użytku komercyjnego. Prosimy tylko o pozostawienie linku do kapitalnie.eu pod widgetem.'
            + (f' Wersja Pro, z własnym kolorem i tytułem i bez linku, jest dostępna dla patronów na Patronite ({e(ws.get("widget_pro_cena"))} zł miesięcznie).' if pro else '')),
           ('Jak często widget się aktualizuje?', f'Razem z serwisem, co tydzień. Ostatnie dane: {e(stan)}.'),
           ('Czy widget zbiera dane czytelników?', 'Nie używa cookies ani narzędzi analitycznych. Wpisana kwota nie jest nigdzie wysyłana, wszystko liczy się w przeglądarce czytelnika.')]
    return R.szablon('widget-na-strone', 'Widget porównywarki lokat, kont i obligacji na Twoją stronę | kapitał',
                     'Darmowy widget „Lokata, konto czy obligacje?” do wklejenia na bloga lub stronę: aktualne stawki z oficjalnych stron banków, zysk na rękę po podatku.',
                     'Widget na Twoją stronę',
                     'Darmowa porównywarka „Lokata, konto czy obligacje?” do wklejenia na bloga albo stronę firmy. Czytelnik wpisuje kwotę i od razu widzi, '
                     'gdzie dostanie najwięcej na rękę. Dane aktualizują się same co tydzień.', stan, tresc, faq, d)

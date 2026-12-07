"""Strony lokat na konkretny okres: 3 miesiące, 6 miesięcy, rok – pod najczęstsze wyszukiwania („lokata 3 miesięczna” itd.).

Te same dane co w rankingu lokat (oficjalne strony banków), kolejność wyłącznie według oprocentowania.
"""
import re

R = None  # moduł rankingi

OKRESY = [  # slug, nazwa w tytule, w zdaniu („na …”), zakres miesięcy
    ('lokata-3-miesieczna', 'Lokata 3-miesięczna', '3 miesiące', 2.6, 3.4),
    ('lokata-6-miesieczna', 'Lokata 6-miesięczna', '6 miesięcy', 5.5, 6.6),
    ('lokata-roczna', 'Lokata roczna', 'rok', 11, 13),
]
KWOTY = [10000, 50000, 100000]


def strona(slug, nazwa, na, a, b, lok, stan, mies, mies_w, d):
    e, pct, zl = R.e, R.pct, R.zl
    L = [o for o in lok if a <= (o.get('okres_mies') or 0) <= b]
    if not L:
        return None
    best = L[0]
    bez = [o for o in L if not o.get('spec')]
    banki = len({o['bank'] for o in L})
    t = ['<div class="top3">',
         f'<div class="box"><div class="note">Najwyższe oprocentowanie</div><div class="bank">{e(best["bank"])}</div>'
         f'<div class="big" style="text-align:left">{pct(best["proc"])}</div><div class="note">{e(best.get("nazwa"))}</div></div>']
    if bez:
        t.append(f'<div class="box"><div class="note">Najlepsza bez specjalnych warunków</div><div class="bank">{e(bez[0]["bank"])}</div>'
                 f'<div class="big" style="text-align:left">{pct(bez[0]["proc"])}</div><div class="note">{e(bez[0].get("nazwa"))}</div></div>')
    t.append(f'<div class="box"><div class="note">Porównujemy</div><div class="big" style="text-align:left">{len(L)}</div>'
             f'<div class="note">ofert z {banki} banków</div></div></div>')
    # ile zarobisz – trzy najlepsze oferty dla typowych kwot
    wiersze = ''
    for o in L[:5]:
        kom = ''.join(f'<td>{zl(z, True) if (z := R.zysk_lokaty(o, K)) is not None else "—"}</td>' for K in KWOTY)
        wiersze += f'<tr><th scope="row">{e(o["bank"])}<br><span class="note">{e(o.get("nazwa"))} · {pct(o["proc"])}</span></th>{kom}</tr>'
    t.append(f'<h2>Ile zarobisz na lokacie na {e(na)}?</h2>'
             '<div class="tabwrap"><table class="zt"><thead><tr><th>Oferta</th>' + ''.join(f'<th>{zl(K)}</th>' for K in KWOTY)
             + f'</tr></thead><tbody>{wiersze}</tbody></table></div>'
             '<p class="note">Zysk na rękę po podatku Belki 19% (25% przy podatku austriackim w Raiffeisen Digital Bank). '
             'Gdy kwota przekracza limit lokaty, liczymy zysk od limitu. „—” oznacza kwotę poniżej minimalnej wpłaty.</p>')
    t.append(f'<h2>Ranking: {e(nazwa.lower())} – {e(mies)}</h2>' + R.lista(L[:20], R.karta_lokaty))
    if bez and bez[0] is not best:
        t.append(f'<h2>{e(nazwa)} bez specjalnych warunków</h2><p class="note">Bez nowych środków, zakładania konta i innych dodatkowych wymagań.</p>'
                 + R.lista(bez[:5], R.karta_lokaty))
    inne = ' · '.join(f'<a href="../{s}/">{e(n.lower())}</a>' for s, n, *_ in OKRESY if s != slug)
    t.append(f'<p class="note">Inne okresy: {inne} · <a href="../najlepsze-lokaty/">wszystkie lokaty</a> · '
             '<a href="../najlepsze-konta-oszczednosciowe/">konta oszczędnościowe</a> · <a href="../obligacje-skarbowe/">obligacje skarbowe</a></p>')
    z10 = R.zysk_lokaty(best, 10000)
    faq = [(f'Jaka {nazwa.lower()} jest najlepsza w {mies_w}?',
            f'Według stron banków z {e(stan)} najwyżej oprocentowana jest {e(best.get("nazwa"))} w {e(best["bank"])}: {pct(best["proc"])}.'
            + (f' Warunki: {e(best["warunki"])}' if best.get('spec') and best.get('warunki') else '')),
           (f'Ile zarobię na lokacie na {na} z 10 000 zł?',
            (f'Przy najlepszej ofercie ({pct(best["proc"])}) po podatku Belki zostaje ok. {zl(z10, True)} zysku.' if z10 is not None else
             'To zależy od oferty; najlepsza lokata ma wyższą minimalną kwotę wpłaty.')
            + ' Bank pobiera 19% podatku od odsetek automatycznie.')]
    if bez:
        faq.append((f'Która {nazwa.lower()} nie wymaga nowych środków ani konta?',
                    f'Najwyżej oprocentowana bez specjalnych warunków jest {e(bez[0].get("nazwa"))} w {e(bez[0]["bank"])}: {pct(bez[0]["proc"])}.'))
    faq.append(('Lokata czy konto oszczędnościowe?',
                'Lokata daje stałe oprocentowanie do końca okresu, ale wcześniejsze zerwanie zwykle oznacza utratę odsetek. '
                'Konto oszczędnościowe pozwala wypłacić pieniądze w każdej chwili, za to bank może w każdej chwili zmienić oprocentowanie. '
                'Porównanie obu dla Twojej kwoty jest w <a href="../#oferty">kalkulatorze</a>.'))
    desc = (f'{nazwa} – {mies}: najwyżej {pct(best["proc"])} ({best["bank"]}). Ranking {len(L)} ofert z {banki} banków, '
            f'zysk na rękę dla 10, 50 i 100 tys. zł, warunki.')[:158]
    return R.szablon(slug, f'{nazwa} – {mies}: ranking, do {pct(best["proc"])} | kapitał', desc, f'{nazwa} – {mies}',
                     f'Najlepsze lokaty na {e(na)} ze stron {banki} banków, od najwyżej oprocentowanej. '
                     'Przy każdej ofercie zysk na rękę po podatku, warunki i data końca promocji.', stan, CSS + '\n'.join(t), faq, d)


CSS = ('<style>.tabwrap{overflow-x:auto}.zt{border-collapse:collapse;width:100%;font-size:14.5px}'
       '.zt th,.zt td{text-align:left;padding:8px 10px;border-bottom:1px solid #dfe4ef;vertical-align:top}.zt td{white-space:nowrap}'
       '.zt thead th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5b6785}'
       '@media (prefers-color-scheme:dark){.zt th,.zt td{border-color:#26335c}.zt thead th{color:#a9b4d0}}</style>\n')


def strony(d, stan, mies, mies_w, dzis):
    akt = lambda o: not (o.get('koniec') and o['koniec'] < dzis)
    lok = [o for o in d['oferty'].get('lokaty') or [] if isinstance(o, dict) and akt(o) and o.get('proc') is not None
           and not re.search('fundusz', o.get('nazwa') or '', re.I)]
    lok.sort(key=lambda o: (-o['proc'], bool(o.get('spec')), o['bank']))
    wynik = {}
    for slug, nazwa, na, a, b in OKRESY:
        h = strona(slug, nazwa, na, a, b, lok, stan, mies, mies_w, d)
        if h:
            wynik[slug] = h
    return wynik

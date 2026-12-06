# Alerty e-mail – jak je włączyć

Alerty działają tak:
1. Ktoś zapisuje się przez formularz w Brevo i podaje progi, np. „lokata od 6%”.
2. Po każdej zatwierdzonej aktualizacji ofert (Merge) GitHub sprawdza, co jest nowe albo ma wyższe oprocentowanie.
3. Do każdej osoby, której próg został przekroczony, Brevo wysyła jeden e-mail.

Wszystko jest za darmo: Brevo w darmowym planie wysyła do 300 e-maili dziennie. Dopóki nie wykonasz poniższych kroków, na stronie nie ma przycisku zapisu i nic nie jest wysyłane.

Nazwy menu w Brevo mogą się nieco różnić od opisanych.

## 1. Konto i nadawca w Brevo
1. Załóż darmowe konto na **brevo.com**.
2. Wejdź w **Ustawienia → Nadawcy, domeny** i dodaj adres, z którego będą wychodzić alerty. Potwierdź go kodem z e-maila.
   Najlepiej adres we własnej domenie (np. alerty@kapitalnie.eu), bo wiadomości z adresów gmail.com czy wp.pl częściej trafiają do spamu.

## 2. Lista i pola
1. **Kontakty → Listy → Utwórz listę**, np. „Alerty kapitał”. Zapisz jej **numer (ID)**.
2. **Kontakty → Ustawienia → Atrybuty kontaktu** i dodaj trzy pola (nazwy dokładnie takie):
   - `PROG_LOKATA`: typ **Liczba**;
   - `PROG_KONTO`: typ **Liczba**;
   - `OBLIGACJE`: typ **Logiczny (tak/nie)**.

## 3. Formularz zapisu
**Kontakty → Formularze → Utwórz formularz zapisu.**
1. Dodaj pola:
   - E-mail (wymagane);
   - PROG_LOKATA, z etykietą np. „Powiadom mnie o lokacie od … %” (niewymagane);
   - PROG_KONTO, z etykietą np. „Powiadom mnie o koncie oszczędnościowym od … %” (niewymagane);
   - OBLIGACJE, z etykietą np. „Powiadamiaj mnie o zmianie oprocentowania obligacji skarbowych”.
2. Dodaj **pole zgody (checkbox, wymagane)**, np.:
   > Chcę otrzymywać alerty e-mail o stawkach z serwisu kapitał. Mogę wypisać się w każdej chwili. Zasady przetwarzania danych: [polityka prywatności](https://kapitalnie.eu/polityka-prywatnosci/).
3. Ustaw zapis do listy „Alerty kapitał” i **włącz podwójne potwierdzenie (double opt-in)**.
4. Opublikuj formularz i skopiuj **link do formularza**.
5. (Opcjonalnie) Utwórz też **formularz wypisania** i skopiuj jego link.

## 4. Klucz API (sekret)
1. W Brevo: **Ustawienia → SMTP i API → Klucze API → Utwórz klucz**.
2. Na GitHubie: **Settings → Secrets and variables → Actions → New repository secret**.
   - Name: `BREVO_API_KEY`
   - Secret: wklej klucz.

**Klucza nie wklejaj nigdzie indziej, także w czacie.**

## 5. Uzupełnij plik alerty.txt
Na GitHubie otwórz `alerty.txt` (ikona ołówka) i wpisz:
```
formularz: https://…            (link z kroku 3)
lista: 3                        (numer listy z kroku 2)
nadawca: alerty@kapitalnie.eu  (adres z kroku 1)
wypisanie: https://…            (opcjonalnie)
```
Kliknij **Commit changes**.

## 6. Plik procesu alertów
Na GitHubie: **Add file → Create new file**.
1. Jako nazwę wpisz `.github/workflows/alerty.yml`.
2. Wklej treść pliku `alerty.yml`, który dostałeś osobno.
3. Kliknij **Commit changes**.

Ten sam plik po każdej publikacji zgłasza też strony do Binga (IndexNow). Ta część działa od razu, nawet zanim skonfigurujesz Brevo.

## 7. Uruchom
**Actions → Aktualizacja ofert banków → Run workflow**, żeby strony się przebudowały. Na stronie pojawią się wtedy:
- przycisk „Zapisz się na alerty” w ofertach i rankingach oszczędności;
- informacje o alertach w regulaminie i polityce prywatności.

Zapisz się sam jako pierwszy, żeby przetestować. Alert przyjdzie po najbliższej zatwierdzonej aktualizacji, jeśli pojawi się oferta powyżej Twojego progu.

Wynik wysyłki widać w **Actions → Alerty e-mail**: liczbę wysłanych e-maili, bez adresów.

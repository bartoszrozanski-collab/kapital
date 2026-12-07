# kapitał (kapitalnie.eu) – zasady pracy

## Poradniki: zawsze informuj właściciela
Właściciel serwisu chce **zawsze** wiedzieć, kiedy powstają nowe poradniki.

- **Przed** napisaniem nowego poradnika podaj listę tematów (tytuł + 1 zdanie, o czym będzie) i dopiero potem pisz.
- **Po** dodaniu poradnika wypisz w odpowiedzi: tytuł, adres (`/poradniki/<slug>/`), skąd pochodzą liczby (dane serwisu czy wiedza ogólna)
  oraz fragmenty, które warto sprawdzić przed publikacją.
- To samo dotyczy usuwania poradnika albo dużej zmiany jego treści.

Nowy poradnik dodaje się w `aktualizacja/artykuly.py` (lista `A`). Żeby wyglądał jak pozostałe, uzupełnij w `aktualizacja/poradniki_plus.py`:
`SKROT` (ramka „W skrócie”), `KALK` (mini-kalkulator), `OFERTY` (ramka z ofertami) i wygeneruj obrazek
`logo/poradniki/<slug>.jpg` (1200×630). Generator wypisuje ostrzeżenie, gdy czegoś brakuje.

## Inne zasady
- Liczby tylko z danych serwisu (oficjalne strony banków i MF) albo wyraźnie opisane jako przykład. Nie zmyślaj.
- Klucze API tylko w GitHub Secrets, nigdy w plikach ani w rozmowie.
- Właściciel wgrywa pliki przez stronę GitHuba: najwyżej 100 plików naraz, bez folderu `.github`.

# kapitał – kalkulator kredytów i lokat

Strona: kalkulatory kredytu, lokaty, RRSO, nadpłat, refinansowania i inne oraz oferty banków
pobierane z ich oficjalnych stron. Cała strona to jeden plik `index.html`.

## Jak działa darmowa aktualizacja ofert

Co tydzień (wtorek rano) GitHub Actions uruchamia `aktualizacja/aktualizuj.py`:

1. `sprawdz_zmiany.py` – bez AI pobiera strony banków i porównuje stawki procentowe z poprzednim tygodniem.
2. `pobierz_oferty.py` – tylko dla banków ze zmianami (w pierwszy wtorek miesiąca: dla wszystkich)
   odczytuje oferty darmowym modelem językowym. **Każda liczba musi dosłownie występować na stronie banku**,
   inaczej oferta jest odrzucana.
3. `scal_oferty.py` – scala dane, sprawdza robots.txt, zakresy wartości, RRSO i daty końca promocji.
4. Workflow tworzy **propozycję zmian (pull request)** z podsumowaniem. Po zatwierdzeniu (Merge) zmiany są na stronie.

## Konfiguracja (jednorazowo)

1. **GitHub Pages:** Settings → Pages → Source: *Deploy from a branch*, gałąź `main`, folder `/ (root)`.
2. **Klucz do darmowego modelu:** Settings → Secrets and variables → Actions → *New repository secret*,
   nazwa `LLM_API_KEY`. Domyślnie używany jest Google Gemini (klucz z Google AI Studio).
3. **Inny dostawca (opcjonalnie):** w zakładce *Variables* ustaw `LLM_BASE_URL` i `LLM_MODEL`
   (dowolne API zgodne z OpenAI, np. Groq albo OpenRouter).
4. **Zgoda na tworzenie propozycji zmian:** Settings → Actions → General → *Workflow permissions*:
   zaznacz *Read and write permissions* oraz *Allow GitHub Actions to create and approve pull requests*.
5. **Publikacja bez akceptacji (opcjonalnie, później):** zmienna `AUTOPUBLIKACJA` = `tak`.

Ręczne uruchomienie: zakładka *Actions* → *Aktualizacja ofert banków* → *Run workflow*.

## Pliki

- `index.html` – strona (dane ofert są w bloku `<script id="dane-ofert">`)
- `aktualizacja/` – skrypty aktualizacji
- `logo/` – logo, ikony, obrazek do udostępniania, opis kolorów (`CZYTAJ-MNIE.txt`)

## Licencja

Wszelkie prawa zastrzeżone, szczegóły w pliku [LICENSE](LICENSE). Kod można przeglądać, ale nie wolno go kopiować ani używać bez zgody właściciela.

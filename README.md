# Analiza struktury URL i Title z Screaming Frog (Streamlit)

Aplikacja webowa oparta o **Streamlit**, która:

- przyjmuje plik CSV lub XLSX z eksportu **Screaming Frog** (kolumny `Address` i `Title`),
- analizuje strukturę URL na podstawie ścieżki (segmenty po `/`),
- generuje plik Excel z dwiema zakładkami:
  - `Struktura_URL` – poziomy URL + pełny adres,
  - `Struktura_Title` – te same poziomy URL + odpowiadające im tagi Title.

## Funkcje

1. Obsługa plików **CSV** i **XLSX**.
2. Automatyczne wykrywanie kolumn `Address` (URL) i `Title` z możliwością ręcznej zmiany.
3. Ignorowanie parametrów zapytania (`?param=`) i fragmentów (`#anchor`).
4. Obsługa URL-i z różną głębokością (1–10+ poziomów).
5. Obsługa dużych plików z tysiącami URL-i.
6. Generowanie raportu Excel z dwoma arkuszami i spójną strukturą wierszy.

## Jak uruchomić lokalnie

1. Zainstaluj Python 3.9+.
2. Sklonuj repozytorium:

   ```bash
   git clone https://github.com/TWOJ_LOGIN/TWOJE_REPO.git
   cd TWOJE_REPO

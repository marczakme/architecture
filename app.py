import io
from urllib.parse import urlparse, unquote

import pandas as pd
import streamlit as st


# ==========================
# Funkcje pomocnicze
# ==========================

def wczytaj_plik(uploaded_file: io.BytesIO) -> pd.DataFrame:
    """
    Wczytuje plik CSV lub XLSX do DataFrame.
    Obsługuje pliki z Screaming Frog i automatycznie rozpoznaje format.
    """
    filename = uploaded_file.name.lower()

    try:
        if filename.endswith(".csv"):
            # sep=None + engine='python' -> automatyczne rozpoznanie separatora
            df = pd.read_csv(uploaded_file, sep=None, engine="python")
        elif filename.endswith(".xlsx") or filename.endswith(".xls"):
            df = pd.read_excel(uploaded_file)
        else:
            raise ValueError("Nieobsługiwany format pliku. Użyj CSV lub XLSX.")
    except Exception as e:
        raise ValueError(f"Nie udało się wczytać pliku: {e}")

    if df.empty:
        raise ValueError("Plik nie zawiera danych lub jest pusty.")

    return df


def znajdz_kolumny_automatycznie(df: pd.DataFrame):
    """
    Próbuje automatycznie wykryć kolumny z URL (Address) i Title
    na podstawie nazw kolumn (również częściowych).
    Zwraca: (nazwa_kolumny_url, nazwa_kolumny_title) lub (None, None) gdy nie znajdzie.
    """
    url_col = None
    title_col = None

    for col in df.columns:
        name = str(col).strip().lower()
        # typowe nazwy dla Screaming Frog i warianty PL
        if url_col is None and (
            "address" in name
            or name == "url"
            or "adres" in name
        ):
            url_col = col

        if title_col is None and ("title" in name or "tytuł" in name or "tytul" in name):
            title_col = col

    return url_col, title_col


def parsuj_url_do_segmentow(url: str):
    """
    Parsuje pojedynczy URL:
    - ignoruje parametry zapytania (?...) i fragmenty (#...)
    - dekoduje znaki zakodowane (%20 itp.)
    - wyodrębnia ścieżkę i zwraca listę segmentów (poziomów)
    """
    if not isinstance(url, str):
        url = str(url)

    url = url.strip()
    if not url:
        return []

    try:
        parsed = urlparse(url)
        # interesuje nas tylko ścieżka bez query/fragment
        path = parsed.path
        # usuwamy wiodące/końcowe slashe i dzielimy na segmenty
        cleaned_path = path.strip("/")
        if not cleaned_path:
            # strona główna – brak segmentów
            return []
        segments = cleaned_path.split("/")
        # dekodujemy %XX i usuwamy puste segmenty na wszelki wypadek
        segments = [unquote(seg).strip() for seg in segments if seg.strip() != ""]
        return segments
    except Exception:
        # w razie błędu traktujemy całość jako jeden segment
        return [url]


def zbuduj_hierarchie(df: pd.DataFrame, url_col: str, title_col: str):
    """
    Buduje hierarchiczną strukturę na podstawie kolumn:
    - url_col: zawiera pełne URL
    - title_col: zawiera tagi title (mogą być puste)

    Zwraca dwa DataFrame:
    - df_urls: Poziom 1..N + Pełny URL
    - df_titles: Poziom 1..N + Title
    """
    # upewniamy się, że nie mamy wartości None/NaN w URL
    df_local = df.copy()
    df_local[url_col] = df_local[url_col].astype(str)

    # parsujemy URL-e do list segmentów
    path_segments_series = df_local[url_col].apply(parsuj_url_do_segmentow)

    # maksymalna głębokość
    max_depth = path_segments_series.apply(len).max()
    if max_depth is None or max_depth == 0:
        max_depth = 1  # zabezpieczenie – jedna kolumna poziomu

    # przygotowujemy listy wierszy
    rows_urls = []
    rows_titles = []

    for url, title, segments in zip(
        df_local[url_col],
        df_local.get(title_col, pd.Series([None] * len(df_local))),
        path_segments_series,
    ):
        # upewniamy się, że tytuł jest tekstem
        if pd.isna(title):
            title = ""  # brakujące wartości w Title
        else:
            title = str(title)

        # tworzymy słownik poziomów
        row_url = {}
        row_title = {}
        for i in range(max_depth):
            col_name = f"Poziom {i + 1}"
            if i < len(segments):
                row_url[col_name] = segments[i]
                row_title[col_name] = segments[i]
            else:
                row_url[col_name] = None
                row_title[col_name] = None

        # dodajemy pełny URL i Title jako ostatnie kolumny
        row_url["Pełny URL"] = url
        row_title["Title"] = title

        rows_urls.append(row_url)
        rows_titles.append(row_title)

    df_urls = pd.DataFrame(rows_urls)
    df_titles = pd.DataFrame(rows_titles)

    return df_urls, df_titles


def generuj_plik_excel(df_urls: pd.DataFrame, df_titles: pd.DataFrame) -> bytes:
    """
    Tworzy plik Excel z dwoma arkuszami:
    - Struktura_URL
    - Struktura_Title
    Zwraca dane binarne pliku .xlsx gotowe do pobrania.
    """
    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df_urls.to_excel(writer, index=False, sheet_name="Struktura_URL")
        df_titles.to_excel(writer, index=False, sheet_name="Struktura_Title")

    output.seek(0)
    return output.read()


# ==========================
# Aplikacja Streamlit
# ==========================

def main():
    st.set_page_config(
        page_title="Analiza struktury URL z Screaming Frog",
        layout="wide",
    )

    st.title("🔍 Analiza struktury URL i Title z Screaming Frog")
    st.markdown(
        """
        Ta aplikacja pozwala na:
        1. Wgranie pliku **CSV lub XLSX** z Screaming Frog (kolumny `Address` i `Title`).
        2. Automatyczne wyodrębnienie **hierarchii URL** na podstawie ścieżek.
        3. Wygenerowanie pliku Excel z dwoma arkuszami:
           - **Struktura_URL** – poziomy URL + pełny adres,
           - **Struktura_Title** – te same poziomy URL + odpowiadające im tagi Title.
        """
    )

    st.sidebar.header("Ustawienia")
    st.sidebar.write(
        "1. Wgraj plik z eksportem Screaming Frog.\n"
        "2. Sprawdź poprawność wykrytych kolumn.\n"
        "3. Pobierz wynikowy plik Excel."
    )

    uploaded_file = st.file_uploader(
        "Wgraj plik CSV lub XLSX z Screaming Frog:",
        type=["csv", "xlsx", "xls"],
    )

    if uploaded_file is None:
        st.info("➡ Wgraj plik z danymi, aby rozpocząć analizę.")
        return

    # KROK 1: wczytanie pliku
    try:
        df = wczytaj_plik(uploaded_file)
    except ValueError as e:
        st.error(str(e))
        return

    st.success(f"Plik poprawnie wczytany. Liczba wierszy: {len(df)}")
    with st.expander("Podgląd danych wejściowych (pierwsze 20 wierszy)", expanded=False):
        st.dataframe(df.head(20))

    # KROK 2: wykrywanie kolumn
    auto_url_col, auto_title_col = znajdz_kolumny_automatycznie(df)

    st.subheader("Wybór kolumn z danymi")
    st.markdown(
        "Aplikacja spróbuje automatycznie wykryć kolumny z URL (`Address`) i Title. "
        "W razie potrzeby możesz je ręcznie zmienić."
    )

    col1, col2 = st.columns(2)

    with col1:
        url_col = st.selectbox(
            "Kolumna z adresami URL:",
            options=list(df.columns),
            index=list(df.columns).index(auto_url_col) if auto_url_col in df.columns else 0,
            help="Wybierz kolumnę zawierającą pełne adresy URL (np. `Address`).",
        )

    with col2:
        title_col = st.selectbox(
            "Kolumna z Title:",
            options=list(df.columns),
            index=list(df.columns).index(auto_title_col) if auto_title_col in df.columns else 0,
            help="Wybierz kolumnę zawierającą tagi Title.",
        )

    if not url_col:
        st.error("Nie wybrano kolumny z adresami URL.")
        return

    if not title_col:
        st.warning(
            "Nie wybrano kolumny z Title. Brakujące tytuły zostaną zastąpione pustymi wartościami."
        )

    # KROK 3: budowa hierarchii
    st.subheader("Generowanie hierarchii")
    if st.button("🔧 Przetwórz dane i zbuduj hierarchię"):
        with st.spinner("Przetwarzanie danych, proszę czekać..."):
            try:
                df_urls, df_titles = zbuduj_hierarchie(df, url_col=url_col, title_col=title_col)
            except Exception as e:
                st.error(f"Wystąpił błąd podczas budowy hierarchii: {e}")
                return

        st.success("Hierarchia została poprawnie zbudowana.")

        # podgląd wyników
        st.markdown("### Podgląd arkusza **Struktura_URL** (pierwsze 20 wierszy)")
        st.dataframe(df_urls.head(20))

        st.markdown("### Podgląd arkusza **Struktura_Title** (pierwsze 20 wierszy)")
        st.dataframe(df_titles.head(20))

        # KROK 4: generowanie pliku Excel
        try:
            excel_bytes = generuj_plik_excel(df_urls, df_titles)
        except Exception as e:
            st.error(f"Nie udało się wygenerować pliku Excel: {e}")
            return

        st.markdown("---")
        st.markdown("### 📥 Pobierz wynikowy plik Excel")

        st.download_button(
            label="Pobierz plik Excel z hierarchią",
            data=excel_bytes,
            file_name="struktura_url_title.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

        st.info(
            "Plik zawiera dwa arkusze:\n"
            "- `Struktura_URL`: kolumny Poziom 1..N + Pełny URL\n"
            "- `Struktura_Title`: kolumny Poziom 1..N + Title\n\n"
            "Struktura (układ wierszy i poziomów) jest identyczna w obu arkuszach, "
            "co pozwala na prostą analizę architektury informacji."
        )


if __name__ == "__main__":
    main()

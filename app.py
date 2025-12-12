import io
from urllib.parse import urlparse, unquote

import pandas as pd
import streamlit as st


def wczytaj_plik(uploaded_file: io.BytesIO) -> pd.DataFrame:
    filename = uploaded_file.name.lower()

    try:
        if filename.endswith(".csv"):
            # Spróbuj popularnych kodowań (Screaming Frog często daje UTF-8-SIG)
            try:
                df = pd.read_csv(uploaded_file, sep=None, engine="python", encoding="utf-8-sig")
            except Exception:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, sep=None, engine="python", encoding="utf-8")
        elif filename.endswith(".xlsx") or filename.endswith(".xls"):
            df = pd.read_excel(uploaded_file)
        else:
            raise ValueError("Nieobsługiwany format pliku. Użyj CSV lub XLSX.")
    except Exception as e:
        raise ValueError(f"Nie udało się wczytać pliku: {e}")

    if df is None or df.empty:
        raise ValueError("Plik nie zawiera danych lub jest pusty.")

    return df


def znajdz_kolumny_automatycznie(df: pd.DataFrame):
    url_col = None
    title_col = None

    for col in df.columns:
        name = str(col).strip().lower()
        if url_col is None and ("address" in name or name == "url" or "adres" in name):
            url_col = col
        if title_col is None and ("title" in name or "tytuł" in name or "tytul" in name):
            title_col = col

    return url_col, title_col


def parsuj_url_do_segmentow(url: str):
    if not isinstance(url, str):
        url = str(url)

    url = url.strip()
    if not url:
        return []

    try:
        parsed = urlparse(url)
        path = parsed.path
        cleaned_path = path.strip("/")
        if not cleaned_path:
            return []
        segments = cleaned_path.split("/")
        segments = [unquote(seg).strip() for seg in segments if seg.strip() != ""]
        return segments
    except Exception:
        return [url]


def zbuduj_hierarchie(df: pd.DataFrame, url_col: str, title_col: str):
    df_local = df.copy()
    df_local[url_col] = df_local[url_col].astype(str)

    path_segments_series = df_local[url_col].apply(parsuj_url_do_segmentow)

    max_depth = path_segments_series.apply(len).max()
    if not max_depth:
        max_depth = 1

    rows_urls = []
    rows_titles = []

    titles_series = df_local[title_col] if title_col in df_local.columns else pd.Series([None] * len(df_local))

    for url, title, segments in zip(df_local[url_col], titles_series, path_segments_series):
        title = "" if pd.isna(title) else str(title)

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

        row_url["Pełny URL"] = url
        row_title["Title"] = title

        rows_urls.append(row_url)
        rows_titles.append(row_title)

    return pd.DataFrame(rows_urls), pd.DataFrame(rows_titles)


def generuj_plik_excel(df_urls: pd.DataFrame, df_titles: pd.DataFrame) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df_urls.to_excel(writer, index=False, sheet_name="Struktura_URL")
        df_titles.to_excel(writer, index=False, sheet_name="Struktura_Title")
    output.seek(0)
    return output.read()


def main():
    st.set_page_config(page_title="Analiza struktury URL z Screaming Frog", layout="wide")
    st.title("🔍 Analiza struktury URL i Title z Screaming Frog")

    st.sidebar.header("Ustawienia podglądu")
    preview_mode = st.sidebar.radio("Podgląd tabel", ["20 wierszy", "100 wierszy", "Wszystko"], index=0)
    if preview_mode == "20 wierszy":
        preview_n = 20
    elif preview_mode == "100 wierszy":
        preview_n = 100
    else:
        preview_n = None  # pokaż wszystko

    uploaded_file = st.file_uploader("Wgraj plik CSV lub XLSX z Screaming Frog:", type=["csv", "xlsx", "xls"])
    if uploaded_file is None:
        st.info("➡ Wgraj plik z danymi, aby rozpocząć analizę.")
        return

    try:
        df = wczytaj_plik(uploaded_file)
    except ValueError as e:
        st.error(str(e))
        return

    st.success(f"Plik poprawnie wczytany. Liczba wierszy: {len(df)}")

    with st.expander("Podgląd danych wejściowych", expanded=False):
        st.dataframe(df if preview_n is None else df.head(preview_n), use_container_width=True)

    auto_url_col, auto_title_col = znajdz_kolumny_automatycznie(df)

    st.subheader("Wybór kolumn z danymi")
    col1, col2 = st.columns(2)

    with col1:
        url_col = st.selectbox(
            "Kolumna z adresami URL:",
            options=list(df.columns),
            index=list(df.columns).index(auto_url_col) if auto_url_col in df.columns else 0,
        )

    with col2:
        title_col = st.selectbox(
            "Kolumna z Title:",
            options=list(df.columns),
            index=list(df.columns).index(auto_title_col) if auto_title_col in df.columns else 0,
        )

    st.subheader("Generowanie hierarchii")
    if st.button("🔧 Przetwórz dane i zbuduj hierarchię"):
        with st.spinner("Przetwarzanie danych..."):
            try:
                df_urls, df_titles = zbuduj_hierarchie(df, url_col=url_col, title_col=title_col)
            except Exception as e:
                st.error(f"Wystąpił błąd podczas budowy hierarchii: {e}")
                return

        # KLUCZ: pokaż jawnie liczbę wierszy wyników (żeby nie było wrażenia limitu 20)
        st.success(
            f"Gotowe ✅  Struktura_URL: {len(df_urls)} wierszy | Struktura_Title: {len(df_titles)} wierszy"
        )

        st.markdown("### Podgląd arkusza **Struktura_URL**")
        st.dataframe(df_urls if preview_n is None else df_urls.head(preview_n), use_container_width=True)

        st.markdown("### Podgląd arkusza **Struktura_Title**")
        st.dataframe(df_titles if preview_n is None else df_titles.head(preview_n), use_container_width=True)

        try:
            excel_bytes = generuj_plik_excel(df_urls, df_titles)
        except Exception as e:
            st.error(f"Nie udało się wygenerować pliku Excel: {e}")
            return

        st.download_button(
            label="Pobierz plik Excel z hierarchią",
            data=excel_bytes,
            file_name="struktura_url_title.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


if __name__ == "__main__":
    main()

import streamlit as st
from google import genai
from google.genai import types
from pypdf import PdfReader
from docx import Document
from PIL import Image

# --- KONFIGURACJA BEZPIECZEŃSTWA (LIMIT ZNAKÓW) ---
# 30 000 znaków to około 15-20 stron standardowego tekstu - idealnie do testów
MAX_CHARACTERS = 30000

# 1. Konfiguracja wyglądu strony
st.set_page_config(page_title="Legalny Tłumacz Gemini", page_icon="⚖️", layout="centered")

st.title("⚖️ Tłumacz Języka Prawniczego")
st.subheader("Wgraj dokument lub wklej tekst, aby przełożyć go na ludzki język")

# --- SEKCJA WEJŚCIOWA: Wybór metody dostarczenia tekstu ---
st.markdown("### 1. Dostarcz dokument")
input_method = st.radio("Wybierz sposób dostarczenia tekstu:", ["Wgraj plik (PDF, Word, JPG, PNG)", "Wklej tekst ręcznie"])

legal_text = ""
uploaded_image = None  # Przechowa obiekt obrazu PIL dla Gemini

if input_method == "Wgraj plik (PDF, Word, JPG, PNG)":
    uploaded_file = st.file_uploader("Wybierz plik z umową lub pismem:", type=["pdf", "docx", "jpg", "jpeg", "png"])
    
    if uploaded_file is not None:
        with st.spinner("Przetwarzanie pliku..."):
            try:
                file_extension = uploaded_file.name.split(".")[-1].lower()
                
                if file_extension == "pdf":
                    reader = PdfReader(uploaded_file)
                    extracted_text = ""
                    for page in reader.pages:
                        text_page = page.extract_text()
                        if text_page:
                            extracted_text += text_page + "\n"
                    legal_text = extracted_text
                    st.success(f"Pomyślnie wgrano plik PDF! Znaleziono {len(reader.pages)} stron(y).")
                    
                elif file_extension == "docx":
                    doc = Document(uploaded_file)
                    extracted_text = ""
                    for paragraph in doc.paragraphs:
                        if paragraph.text:
                            extracted_text += paragraph.text + "\n"
                    legal_text = extracted_text
                    st.success("Pomyślnie wgrano plik Word (.docx)!")
                    
                elif file_extension in ["jpg", "jpeg", "png"]:
                    # Otwieramy obraz i zachowujemy bezpośrednio jako obiekt PIL
                    uploaded_image = Image.open(uploaded_file)
                    st.image(uploaded_image, caption="Podgląd wgranego zdjęcia", use_container_width=True)
                    st.success("Pomyślnie wgrano zdjęcie! (Zdjęcia są przetwarzane bezpośrednio przez AI i nie podlegają tekstowemu limitowi znaków)")

                # Podgląd tekstu (dla PDF/Word)
                if legal_text:
                    with st.expander("Zobacz podgląd wyciągniętego tekstu"):
                        st.text(legal_text[:1000] + ("..." if len(legal_text) > 1000 else ""))
                    
            except Exception as e:
                st.error(f"Nie udało się odczytać pliku: {e}")

else:
    legal_text = st.text_area(
        "Wklej tutaj tekst prawny:",
        height=200,
        placeholder="Np. paragraf z umowy..."
    )

# --- WALIDACJA LIMITU ZNAKÓW ---
is_text_too_long = False
if legal_text.strip():
    current_length = len(legal_text)
    if current_length > MAX_CHARACTERS:
        st.error(f"❌ Wykryto za długi tekst! Zawiera {current_length:,} znaków, a maksymalny limit dla wersji testowej wynosi {MAX_CHARACTERS:,} znaków.")
        st.info("💡 Porada: Spróbuj podzielić dokument na mniejsze części i wgrywać je partiami.")
        is_text_too_long = True
    else:
        # Wizualny licznik znaków dla użytkownika
        st.caption(f"📊 Wielkość dokumentu: **{current_length:,}** z **{MAX_CHARACTERS:,}** dopuszczalnych znaków.")

# --- SEKCJA KONFIGURACJI AI ---
st.markdown("### 2. Ustawienia tłumaczenia")
target_audience = st.selectbox(
    "Dla kogo ma być to tłumaczenie?",
    ["Dla każdego (maksymalnie uproszczone)", "Dla przedsiębiorcy", "Streszczenie w punktach"]
)

# --- URUCHOMIENIE ANALIZY ---
# Przycisk staje się nieaktywny (disabled), jeśli tekst przekracza limit
if st.button("Rozpocznij analizę", type="primary", disabled=is_text_too_long):
    if not legal_text.strip() and uploaded_image is None:
        st.warning("Nie znaleziono żadnej zawartości do analizy. Wgraj plik lub wklej tekst!")
    else:
        with st.spinner("Google Gemini analizuje Twój dokument..."):
            try:
                client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                
                system_instruction = (
                    "Jesteś genialnym, polskim tłumaczem języka prawniczego na język potoczny. "
                    "Twoim zadaniem jest wyjaśnić trudne terminy prawne, ukryte haczyki i konsekwencje tekstu "
                    "w sposób prosty, jasny i zrozumiały dla osoby, która nie jest prawnikiem. "
                    "Dbaj o nienaganną polszczyznę, poprawność gramatyczną i ortograficzną. "
                    "Zachowaj absolutną wierność merytoryczną oryginalnego dokumentu."
                )
                
                if target_audience == "Dla każdego (maksymalnie uproszczone)":
                    system_instruction += " Pisz bardzo przystępnie, unikaj żargonu, tłumacząc strukturę zdań jak laikowi."
                elif target_audience == "Streszczenie w punktach":
                    system_instruction += " Przedstaw kluczowe prawa, obowiązki i terminy zawarte w tekście w zwięzłych punktach."

                contents = []
                if uploaded_image:
                    contents.append(uploaded_image)
                    contents.append("Przeanalizuj to zdjęcie dokumentu prawnego, odczytaj z niego tekst i przetłumacz go na prosty język.")
                else:
                    contents.append(legal_text)

                response = client.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                    ),
                )
                
                st.success("Analiza zakończona sukcesem!")
                st.markdown("### Wynik tłumaczenia:")
                st.info(response.text)
                
            except Exception as e:
                st.error(f"Błąd podczas komunikacji z Gemini API: {e}")
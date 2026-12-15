import os
import json

import streamlit as st
from groq import Groq
from dotenv import load_dotenv
from pypdf import PdfReader


# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Mon Chatbot IA",
    page_icon="🤖",
    layout="centered"
)

load_dotenv()

MODEL = "openai/gpt-oss-20b"
MAX_TOKENS = 4096


# ==========================================
# 2. CONNEXION A GROQ
# ==========================================

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    try:
        api_key = st.secrets.get("GROQ_API_KEY")
    except (FileNotFoundError, KeyError):
        pass

if not api_key:
    st.error("Clé API Groq introuvable.")
    st.stop()

client = Groq(api_key=api_key)


# ==========================================
# 3. INITIALISATION DE LA SESSION
# ==========================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "response_incomplete" not in st.session_state:
    st.session_state.response_incomplete = False


# ==========================================
# 4. FONCTION DE GENERATION
# ==========================================

def generer_reponse(messages):

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7,
        max_completion_tokens=MAX_TOKENS
    )

    answer = response.choices[0].message.content

    if not answer:
        answer = "Aucune réponse générée."

    incomplete = (
        response.choices[0].finish_reason == "length"
    )

    return answer, incomplete


# ==========================================
# 5. INTERFACE
# ==========================================

st.title("🤖 Mon Chatbot IA")

st.write(
    "Bienvenue ! Posez vos questions à mon assistant IA "
    "ou importez un document PDF pour l'analyser."
)


# ==========================================
# 6. IMPORTATION PDF
# ==========================================

st.header("📄 Importer un PDF")

uploaded_file = st.file_uploader(
    "Choisissez un fichier PDF",
    type=["pdf"]
)

pdf_text = ""

if uploaded_file is not None:

    try:
        reader = PdfReader(uploaded_file)

        for page in reader.pages:
            text = page.extract_text()

            if text:
                pdf_text += text + "\n"

        if pdf_text.strip():

            st.success("✅ PDF chargé avec succès")

            with st.expander("Afficher le contenu du PDF"):
                st.write(pdf_text[:5000])

        else:
            st.warning(
                "Le PDF ne contient pas de texte extractible."
            )

    except Exception as e:
        st.error(f"Erreur de lecture du PDF : {e}")


# ==========================================
# 7. CONSTRUCTION DES MESSAGES
# ==========================================

def construire_messages():

    historique = st.session_state.messages.copy()

    if pdf_text.strip():

        system_message = {
            "role": "system",
            "content": (
                "Tu es un assistant spécialisé dans "
                "l'analyse de documents PDF.\n\n"
                "Réponds uniquement à partir du document "
                "suivant :\n\n"
                f"{pdf_text[:10000]}\n\n"
                "Si l'information n'existe pas dans "
                "le document, réponds : "
                "'Cette information ne figure pas "
                "dans le document.'"
            )
        }

    else:

        system_message = {
            "role": "system",
            "content": (
                "Tu es un assistant IA pédagogique, "
                "clair et précis. "
                "Réponds en français sauf demande contraire. "
                "Structure tes explications avec des titres "
                "et des exemples lorsque cela est utile. "
                "Privilégie des réponses complètes, "
                "mais évite les répétitions."
            )
        }

    return [system_message] + historique


# ==========================================
# 8. BOUTONS
# ==========================================

col1, col2 = st.columns(2)

with col1:

    if st.button("🗑️ Nouvelle conversation"):

        st.session_state.messages = []
        st.session_state.response_incomplete = False

        st.rerun()


with col2:

    st.download_button(
        label="📥 Télécharger la conversation",
        data=json.dumps(
            st.session_state.messages,
            ensure_ascii=False,
            indent=4
        ),
        file_name="conversation.json",
        mime="application/json"
    )


# ==========================================
# 9. AFFICHAGE DE L'HISTORIQUE
# ==========================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.write(message["content"])


# ==========================================
# 10. CONTINUER UNE REPONSE INTERROMPUE
# ==========================================

if st.session_state.response_incomplete:

    st.warning(
        "⚠️ La réponse a atteint la limite "
        "de génération."
    )

    if st.button("▶️ Continuer la réponse"):

        try:

            with st.spinner("🤔 Suite de la réponse..."):

                messages = construire_messages()

                messages.append({
                    "role": "user",
                    "content": (
                        "Continue exactement là où "
                        "tu t'es arrêté, sans répéter "
                        "les explications précédentes."
                    )
                })

                suite, incomplete = generer_reponse(messages)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": suite
                })

                st.session_state.response_incomplete = incomplete

            st.rerun()

        except Exception as e:
            st.error(
                f"Erreur lors de la continuation : {e}"
            )


# ==========================================
# 11. CHATBOT PRINCIPAL
# ==========================================

user_input = st.chat_input("Posez votre question")

if user_input:

    st.session_state.messages.append({
        "role": "user",
        "content": user_input
    })

    st.session_state.response_incomplete = False

    with st.chat_message("user"):
        st.write(user_input)

    try:

        with st.spinner("🤔 L'IA réfléchit..."):

            messages = construire_messages()

            answer, incomplete = generer_reponse(messages)

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer
        })

        st.session_state.response_incomplete = incomplete

        with st.chat_message("assistant"):
            st.write(answer)

        if incomplete:
            st.rerun()

    except Exception as e:

        st.error(
            f"❌ Erreur lors de la communication "
            f"avec Groq : {e}"
        )


# ==========================================
# 12. PIED DE PAGE
# ==========================================

st.divider()

st.caption(
    "🤖 Chatbot IA développé avec "
    "Python, Streamlit et Groq."
)
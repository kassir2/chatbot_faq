import streamlit as st
import json
import os

from groq import Groq
from dotenv import load_dotenv
from pypdf import PdfReader


# ==========================================
# CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Mon Chatbot IA",
    page_icon="🤖",
    layout="centered"
)

load_dotenv()


# ==========================================
# CONNEXION A GROQ
# ==========================================

api_key = os.getenv("GROQ_API_KEY")

# Utiliser les secrets Streamlit si disponibles
if not api_key:
    try:
        api_key = st.secrets.get("GROQ_API_KEY")
    except (FileNotFoundError, KeyError):
        pass

if not api_key:
    st.error("❌ Clé API Groq introuvable.")
    st.info("Configure GROQ_API_KEY dans ton fichier .env.")
    st.stop()

client = Groq(api_key=api_key)

MODEL = "openai/gpt-oss-20b"


# ==========================================
# HISTORIQUE DES CONVERSATIONS
# ==========================================

if "messages" not in st.session_state:
    st.session_state.messages = []


# ==========================================
# INTERFACE PRINCIPALE
# ==========================================

st.title("🤖 Mon Chatbot IA")

st.write(
    "Bienvenue ! Posez vos questions à mon assistant IA "
    "ou importez un document PDF pour l'analyser."
)


# ==========================================
# IMPORTATION PDF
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
        st.error(f"Erreur lors de la lecture du PDF : {e}")


# ==========================================
# BOUTONS
# ==========================================

col1, col2 = st.columns(2)

with col1:

    if st.button("🗑️ Nouvelle conversation"):

        st.session_state.messages = []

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
# AFFICHAGE DE L'HISTORIQUE
# ==========================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.write(message["content"])


# ==========================================
# CHATBOT
# ==========================================

user_input = st.chat_input("Posez votre question")

if user_input:

    # Enregistrer la question
    st.session_state.messages.append(
        {
            "role": "user",
            "content": user_input
        }
    )

    # Afficher la question
    with st.chat_message("user"):
        st.write(user_input)

    try:

        with st.spinner("🤔 Llama réfléchit..."):

            # ==================================
            # CONSTRUCTION DU CONTEXTE
            # ==================================

            if pdf_text.strip():

                system_message = {
                    "role": "system",
                    "content": f"""
Tu es un assistant spécialisé dans
l'analyse de documents PDF.

Réponds uniquement à partir du document
suivant :

{pdf_text[:10000]}

Si l'information demandée n'existe pas
dans le document, réponds :

"Cette information ne figure pas
dans le document."
"""
                }

                messages = (
                    [system_message]
                    + st.session_state.messages
                )

            else:

                messages = st.session_state.messages

            # ==================================
            # APPEL API GROQ
            # ==================================

            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=0.7,
                max_completion_tokens=1024
            )

            answer = response.choices[0].message.content

            if not answer:
                answer = "Aucune réponse générée."

        # ==================================
        # ENREGISTREMENT DE LA REPONSE
        # ==================================

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": answer
            }
        )

        # Afficher la réponse
        with st.chat_message("assistant"):
            st.write(answer)

    except Exception as e:

        st.error(
            f"❌ Erreur lors de la communication "
            f"avec Groq : {e}"
        )


# ==========================================
# PIED DE PAGE
# ==========================================

st.divider()

st.caption(
    "🤖 Chatbot IA développé avec "
    "Python, Streamlit et Groq."
)
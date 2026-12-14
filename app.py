import streamlit as st
import requests
import json
import os
from pypdf import PdfReader

# Configuration de la page
st.set_page_config(
    page_title="Mon Chatbot IA",
    page_icon="🤖",
    layout="centered"
)

FILENAME = "conversation.json"

# Chargement de l'historique
if "messages" not in st.session_state:

    if os.path.exists(FILENAME):
        with open(FILENAME, "r", encoding="utf-8") as f:
            st.session_state.messages = json.load(f)
    else:
        st.session_state.messages = []

st.title("🤖 Mon chatbot IA")

# =========================
# PDF
# =========================

st.header("📄 Importer un PDF")

uploaded_file = st.file_uploader(
    "Choisissez un fichier PDF",
    type=["pdf"]
)

pdf_text = ""

if uploaded_file is not None:

    reader = PdfReader(uploaded_file)

    for page in reader.pages:

        text = page.extract_text()

        if text:
            pdf_text += text + "\n"

    st.success("✅ PDF chargé avec succès")

    with st.expander("Afficher le contenu du PDF"):
        st.write(pdf_text[:5000])

# =========================
# Boutons
# =========================

col1, col2 = st.columns(2)

with col1:

    if st.button("🗑️ Nouvelle conversation"):

        st.session_state.messages = []

        with open(FILENAME, "w", encoding="utf-8") as f:
            json.dump([], f)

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

# =========================
# Historique
# =========================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.write(message["content"])

# =========================
# Chat
# =========================

user_input = st.chat_input("Posez votre question")

if user_input:

    st.session_state.messages.append(
        {
            "role": "user",
            "content": user_input
        }
    )

    with st.chat_message("user"):
        st.write(user_input)

    try:

        with st.spinner("🤔 Llama 3 réfléchit..."):

            # Si un PDF est chargé
            if pdf_text:

                system_message = {
                    "role": "system",
                    "content": f"""
Tu es un assistant spécialisé dans l'analyse de documents PDF.

Réponds uniquement à partir du document suivant :

{pdf_text[:10000]}

Si l'information n'existe pas dans le document,
réponds :
'Cette information ne figure pas dans le document.'
"""
                }

                messages = [system_message] + st.session_state.messages

            else:

                messages = st.session_state.messages

            response = requests.post(
                "http://localhost:11434/api/chat",
                json={
                    "model": "llama3",
                    "messages": messages,
                    "stream": False
                },
                timeout=300
            )

            data = response.json()

            answer = data["message"]["content"]

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": answer
            }
        )

        # Sauvegarde JSON
        with open(FILENAME, "w", encoding="utf-8") as f:

            json.dump(
                st.session_state.messages,
                f,
                ensure_ascii=False,
                indent=4
            )

        with st.chat_message("assistant"):
            st.write(answer)

    except Exception as e:

        st.error(f"Erreur : {e}")
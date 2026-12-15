import os
import json

import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader
from supabase import create_client

st.set_page_config(page_title="Mon Chatbot IA", page_icon="", layout="wide")
load_dotenv()
MODEL = "openai/gpt-oss-20b"
MAX_TOKENS = 4096


def get_config(name):
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets.get(name)
    except (FileNotFoundError, KeyError):
        return None


config = {name: get_config(name) for name in ("GROQ_API_KEY", "SUPABASE_URL", "SUPABASE_KEY")}
if not all(config.values()):
    st.error("Configuration manquante : GROQ_API_KEY, SUPABASE_URL ou SUPABASE_KEY.")
    st.stop()

# Client Supabase propre a chaque session utilisateur : ne pas mettre en cache global.
if "supabase" not in st.session_state:
    st.session_state.supabase = create_client(config["SUPABASE_URL"], config["SUPABASE_KEY"])
supabase = st.session_state.supabase
groq_client = Groq(api_key=config["GROQ_API_KEY"])

for name, initial in {
    "user": None,
    "messages": [],
    "conversation_id": None,
    "response_incomplete": False,
}.items():
    if name not in st.session_state:
        st.session_state[name] = initial


def safe_auth_error(exc):
    error_type = type(exc).__name__
    error_code = getattr(exc, "code", None)
    status_code = getattr(exc, "status", None)

    st.error(f"Type d'erreur : {error_type}")

    st.write("Code Supabase :", error_code or "Non fourni")
    st.write("Statut HTTP :", status_code or "Non fourni")

    if status_code == 400:
        st.warning(
            "Supabase a rejeté la demande. "
            "Vérifiez les identifiants et la confirmation du compte."
        )

    elif status_code == 401:
        st.warning(
            "Authentification refusée. "
            "Vérifiez la configuration Supabase."
        )

    return "Diagnostic terminé."


def new_chat():
    st.session_state.messages = []
    st.session_state.conversation_id = None
    st.session_state.response_incomplete = False


def sign_out():
    try:
        supabase.auth.sign_out()
    finally:
        st.session_state.user = None
        new_chat()


# Une reconnexion est requise apres fermeture de la session Streamlit.
if st.session_state.user is not None:
    try:
        current = supabase.auth.get_user().user
        if current is None or current.id != st.session_state.user.id:
            sign_out()
        else:
            st.session_state.user = current
    except Exception:
        st.session_state.user = None
        new_chat()

if st.session_state.user is None:
    st.title(" Mon Chatbot IA")
    st.write("Connectez-vous pour sauvegarder et retrouver vos conversations.")
    login_tab, signup_tab = st.tabs([" Connexion", " Inscription"])

    with login_tab:
        with st.form("login"):
            email = st.text_input("Adresse e-mail")
            password = st.text_input("Mot de passe", type="password")
            login = st.form_submit_button("Se connecter")
        if login:
            try:
                result = supabase.auth.sign_in_with_password({
                    "email": email.strip(), "password": password
                })
                if result.user is None or result.session is None:
                    st.error("La connexion n'a pas pu etre validee.")
                else:
                    st.session_state.user = result.user
                    new_chat()
                    st.rerun()
            except Exception as exc:
                st.error(safe_auth_error(exc))

    with signup_tab:
        with st.form("signup"):
            new_email = st.text_input("Adresse e-mail", key="signup_email")
            new_password = st.text_input("Mot de passe", type="password", key="signup_password")
            signup = st.form_submit_button("Creer mon compte")
        if signup:
            if len(new_password) < 8:
                st.warning("Choisissez au moins 8 caracteres.")
            else:
                try:
                    supabase.auth.sign_up({"email": new_email.strip(), "password": new_password})
                    st.success("Inscription demandee. Confirmez votre e-mail si necessaire.")
                except Exception as exc:
                    st.error(safe_auth_error(exc))

    st.caption("La reinitialisation du mot de passe par e-mail necessite une page de recuperation dediee.")
    st.stop()


def list_conversations():
    return (supabase.table("conversations")
            .select("id,title,created_at")
            .eq("user_id", st.session_state.user.id)
            .order("created_at", desc=True)
            .execute().data or [])


def open_conversation(conversation_id):
    owned = (supabase.table("conversations").select("id")
             .eq("id", conversation_id)
             .eq("user_id", st.session_state.user.id)
             .execute().data)
    if not owned:
        raise ValueError("Conversation introuvable ou non autorisee.")
    rows = (supabase.table("messages").select("id,role,content,created_at")
            .eq("conversation_id", conversation_id)
            .order("created_at").order("id")
            .execute().data or [])
    st.session_state.messages = [
        {"role": row["role"], "content": row["content"]} for row in rows
    ]
    st.session_state.conversation_id = conversation_id
    st.session_state.response_incomplete = False


def save_message(role, content):
    supabase.table("messages").insert({
        "conversation_id": st.session_state.conversation_id,
        "role": role,
        "content": content
    }).execute()


with st.sidebar:
    st.header(" Mes conversations")
    st.caption(f"Connecte : {st.session_state.user.email}")
    if st.button(" Nouvelle conversation", use_container_width=True):
        new_chat()
        st.rerun()
    try:
        for conv in list_conversations():
            if st.button("💬 " + conv["title"], key="conv_" + conv["id"], use_container_width=True):
                open_conversation(conv["id"])
                st.rerun()
    except Exception as exc:
        st.error(f"Chargement impossible ({type(exc).__name__}).")
    st.divider()
    if st.button(" Deconnexion", use_container_width=True):
        sign_out()
        st.rerun()

st.title(" Mon Chatbot IA")
st.write("Posez une question ou importez un PDF pour l'analyser.")
uploaded_file = st.file_uploader(" Importer un PDF", type=["pdf"])
pdf_text = ""
if uploaded_file is not None:
    try:
        reader = PdfReader(uploaded_file)
        pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        if pdf_text.strip():
            st.success("PDF charge avec succes.")
            with st.expander("Afficher le contenu du PDF"):
                st.write(pdf_text[:5000])
        else:
            st.warning("Ce PDF ne contient pas de texte extractible.")
    except Exception as exc:
        st.error(f"Lecture PDF impossible ({type(exc).__name__}).")


def build_messages(extra=None):
    if pdf_text.strip():
        instruction = (
            "Tu analyses un PDF. Reponds uniquement a partir du texte suivant. "
            "Si la reponse n'y figure pas, dis-le.\n\n" + pdf_text[:10000]
        )
    else:
        instruction = (
            "Tu es un assistant pedagogique. Reponds en francais de facon "
            "claire, structuree et sans repetitions."
        )
    messages = [{"role": "system", "content": instruction}] + list(st.session_state.messages)
    if extra:
        messages.append(extra)
    return messages


def generate(extra=None):
    response = groq_client.chat.completions.create(
        model=MODEL,
        messages=build_messages(extra),
        temperature=0.7,
        max_completion_tokens=MAX_TOKENS
    )
    choice = response.choices[0]
    return choice.message.content or "Aucune reponse generee.", choice.finish_reason == "length"


st.download_button(
    " Telecharger la conversation",
    data=json.dumps(st.session_state.messages, ensure_ascii=False, indent=4),
    file_name="conversation.json",
    mime="application/json"
)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

if st.session_state.response_incomplete:
    st.warning("La reponse a atteint la limite de generation.")
    if st.button(" Continuer la reponse"):
        try:
            with st.spinner("Generation de la suite..."):
                answer, incomplete = generate({
                    "role": "user",
                    "content": "Continue exactement ou tu t'es arrete, sans repetition."
                })
                save_message("assistant", answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
                st.session_state.response_incomplete = incomplete
                st.rerun()
        except Exception as exc:
            st.error(f"Suite impossible ({type(exc).__name__}).")

question = st.chat_input("Posez votre question")
if question:
    try:
        if st.session_state.conversation_id is None:
            result = supabase.table("conversations").insert({
                "user_id": st.session_state.user.id,
                "title": question[:100]
            }).execute()
            if not result.data:
                raise RuntimeError("Creation de conversation impossible")
            st.session_state.conversation_id = result.data[0]["id"]

        save_message("user", question)
        st.session_state.messages.append({"role": "user", "content": question})
        st.session_state.response_incomplete = False
        with st.spinner(" L'IA reflechit..."):
            answer, incomplete = generate()
        save_message("assistant", answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
        st.session_state.response_incomplete = incomplete
        st.rerun()
    except Exception as exc:
        st.error(f"Erreur de generation ou sauvegarde ({type(exc).__name__}).")
        st.info("Verifiez les politiques RLS de Supabase et la disponibilite de Groq.")

st.divider()
st.caption("Chatbot IA avec Streamlit, Groq et Supabase PostgreSQL. Les PDF ne sont pas sauvegardes.")

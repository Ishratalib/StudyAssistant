import html
import re
from pathlib import Path

import streamlit as st

from main import build_agent, build_knowledge, get_subjects, ingest_file_for_user

UPLOAD_ROOT = Path("uploads")
ALL_NOTES = "All my notes"
NEW_SUBJECT = "+ New subject"

# Line icons (Lucide, ISC licence), drawn as inline SVG so no emoji are needed.
ICONS = {
    "cap": '<path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z"/><path d="M22 10v6"/><path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5"/>',
    "board": '<path d="M2 3h20"/><path d="M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3"/><path d="m7 21 5-5 5 5"/>',
    "book": '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
    "chat": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
}

# role -> (icon name, description, accent colour)
ROLES = {
    "Student": ("cap", "Upload your notes and ask questions from them.", "#5B9BFF"),
    "Teacher": ("board", "Upload course notes and test the assistant.", "#A78BFA"),
}
st.set_page_config(
    page_title="Study Buddy",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
footer {visibility: hidden;}
[data-testid="stDecoration"] {display: none;}

/* ===== one-screen layout ===== */
.block-container {max-width: 1150px; padding: 3.4rem 2rem 0.5rem 2rem !important;}
.block-container [data-testid="stVerticalBlock"] {gap: 0.6rem;}
hr {margin: 0.6rem 0 !important;}

/* ===== sidebar: balanced spacing ===== */
[data-testid="stSidebarHeader"] {height: 2.5rem; min-height: 0; padding: 0.5rem 1rem;}
section[data-testid="stSidebar"] > div {padding: 0 1rem 0.8rem 1rem;}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top: 0.4rem;}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap: 0.9rem;}
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] {margin-bottom: 0.3rem;}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {padding: 0.8rem;}
.side-title {display: flex; align-items: center; gap: 8px; font-size: 20px; font-weight: 700; line-height: 1.4; margin-bottom: 4px;}
.side-sub {font-size: 12px; opacity: 0.65; line-height: 1.5; margin-bottom: 18px;}
.side-label {display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 700; line-height: 1.5; margin-top: 6px; margin-bottom: 2px;}

/* ===== inputs and buttons ===== */
.stTextInput input {border-radius: 10px;}
.stSelectbox div[data-baseweb="select"] > div {border-radius: 10px;}

.stButton > button, .stFormSubmitButton > button {
    width: 100%; border-radius: 10px; min-height: 40px;
    font-weight: 600; transition: 0.2s ease;
}

button[kind="primary"], button[kind="primaryFormSubmit"],
button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"],
button[data-testid="baseButton-primary"], button[data-testid="baseButton-primaryFormSubmit"] {
    background-color: #216CE8; border: none; color: #FFFFFF;
}

/* logout button */
section[data-testid="stSidebar"] button[kind="secondary"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"],
section[data-testid="stSidebar"] button[data-testid="baseButton-secondary"] {
    background-color: rgba(217, 54, 54, 0.10); color: #E5484D;
    border: 1px solid rgba(217, 54, 54, 0.35);
}

/* ===== hover and focus: light blue ===== */
.stButton > button:hover, .stFormSubmitButton > button:hover {
    border-color: #6FA3F5 !important; color: #3B82F6 !important;
    background-color: rgba(111, 163, 245, 0.14) !important;
    transform: translateY(-1px); box-shadow: 0 4px 12px rgba(33, 108, 232, 0.2);
}
.stButton > button:focus:not(:active), .stFormSubmitButton > button:focus:not(:active) {
    border-color: #6FA3F5 !important; color: #3B82F6 !important;
    box-shadow: 0 0 0 0.15rem rgba(111, 163, 245, 0.35) !important;
}
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover,
button[data-testid="stBaseButton-primary"]:hover, button[data-testid="stBaseButton-primaryFormSubmit"]:hover,
button[data-testid="baseButton-primary"]:hover, button[data-testid="baseButton-primaryFormSubmit"]:hover,
button[kind="primary"]:focus:not(:active), button[kind="primaryFormSubmit"]:focus:not(:active),
button[data-testid="stBaseButton-primary"]:focus:not(:active), button[data-testid="stBaseButton-primaryFormSubmit"]:focus:not(:active),
button[data-testid="baseButton-primary"]:focus:not(:active), button[data-testid="baseButton-primaryFormSubmit"]:focus:not(:active) {
    background-color: #4F8FF0 !important; border-color: transparent !important; color: #FFFFFF !important;
}
.stTextInput input:focus {
    border-color: #6FA3F5 !important; box-shadow: 0 0 0 0.15rem rgba(111, 163, 245, 0.30) !important;
}
div[data-baseweb="select"] > div:focus-within {border-color: #6FA3F5 !important;}

/* ===== role cards ===== */
div[data-testid="stVerticalBlockBorderWrapper"]:has(.role-card) {border-radius: 16px; transition: 0.2s ease;}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.role-card):hover {box-shadow: 0 6px 18px rgba(80, 60, 160, 0.15);}
.icon-circle {
    width: 60px; height: 60px; border-radius: 50%; margin: 0 auto;
    display: flex; align-items: center; justify-content: center;
}

/* ===== dashboard header ===== */
.dash-title {font-size: 26px; font-weight: 700; line-height: 1.2;}
.dash-sub {font-size: 13px; opacity: 0.65; margin-top: 2px;}

.profile {display: flex; align-items: center; justify-content: flex-end; gap: 8px;}
.avatar {
    width: 36px; height: 36px; min-width: 36px; border-radius: 50%; color: #FFFFFF;
    display: flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 700; letter-spacing: 0.3px;
}
.pill {
    background: rgba(127, 127, 127, 0.12); border: 1px solid rgba(127, 127, 127, 0.30);
    border-radius: 18px; padding: 3px 12px; width: fit-content;
}
.pill-name {font-size: 13px; font-weight: 600; line-height: 1.25;}
.pill-role {font-size: 11px; font-weight: 600; line-height: 1.2;}

/* ===== subject banner ===== */
.subject-banner {
    display: flex; align-items: center; gap: 10px;
    background: rgba(127, 127, 127, 0.10); border: 1px solid rgba(127, 127, 127, 0.25);
    border-radius: 12px; padding: 9px 16px; font-size: 15px; font-weight: 600;
    margin: 4px 0 18px 0; box-sizing: border-box;
}

/* ===== welcome card ===== */
.hero-card {
    border: 1px solid rgba(127, 127, 127, 0.25); background: rgba(127, 127, 127, 0.06);
    border-radius: 16px; padding: 28px 20px; margin-top: 8px; text-align: center;
    box-sizing: border-box; height: auto; min-height: calc(100vh - 360px);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
}
.hero-title {font-size: 24px; font-weight: 700; margin: 10px 0 6px 0; line-height: 1.3;}
.hero-text {font-size: 15px; opacity: 0.7; line-height: 1.5;}

@media (max-height: 760px) {
    .hero-card {padding: 16px;}
    .hero-title {font-size: 20px;}
}

/* ===== chat ===== */
div[data-testid="stChatMessage"] {
    border: 1px solid rgba(127, 127, 127, 0.20); border-radius: 14px;
    padding: 12px 14px; margin-bottom: 8px;
}
div[data-testid="stChatInput"] {border-radius: 14px;}
/* ===== DARK THEME ===== */
:root {
    --bg: #1C2438;
    --surface: #2A3552;
    --surface-2: #313E5F;
    --border: #43527A;
    --muted: #AAB6D3;
}

.stApp {background: linear-gradient(180deg, #0E1424 0%, #0A0F1C 100%);}
hr {border-color: var(--border) !important;}
::selection {background: rgba(79, 143, 240, 0.35);}

/* scrollbar */
# ::-webkit-scrollbar {width: 8px; height: 8px;}
# ::-webkit-scrollbar-thumb {background: #2A3550; border-radius: 8px;}
# ::-webkit-scrollbar-track {background: transparent;}

/* sidebar */
# section[data-testid="stSidebar"] {background: var(--surface); border-right: 1px solid var(--border);}
# section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
#     background: var(--surface-2); border: 1px dashed #34456B;
# }

/* headings and muted text */
.dash-title, .hero-title, .side-title {color: #F1F4FB;}
.dash-sub, .side-sub, .hero-text {color: var(--muted); opacity: 1;}

/* inputs */
.stTextInput input {background: var(--surface-2); border-color: var(--border);}
.stSelectbox div[data-baseweb="select"] > div {background: var(--surface-2); border-color: var(--border);}

/* login card: one border only */
[data-testid="stForm"] {border: none; padding: 0;}

/* role cards */
div[data-testid="stVerticalBlockBorderWrapper"]:has(.role-card) {
    background: var(--surface); border: 1px solid var(--border);
}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.role-card):hover {
    border-color: #4F8FF0; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}

/* header profile and banner */
.pill {background: var(--surface-2); border: 1px solid var(--border);}
.avatar {box-shadow: 0 0 0 3px rgba(79, 143, 240, 0.18);}
.subject-banner {background: var(--surface); border: 1px solid var(--border);}

/* welcome card */
.hero-card {
    background: radial-gradient(circle at 50% 0%, rgba(79, 143, 240, 0.14), transparent 65%), var(--surface);
    border: 1px solid var(--border);
}

/* chat */
div[data-testid="stChatMessage"] {background: var(--surface); border: 1px solid var(--border);}
div[data-testid="stChatInput"] {
    background: var(--surface); border: 1px solid var(--border);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
}

</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- helpers
def icon(name: str, size: int = 20, color: str = "currentColor") -> str:
    """Inline SVG icon."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0">'
        f"{ICONS[name]}</svg>"
    )


def safe_name(text: str) -> str:
    """Filesystem-safe user ID."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", text).strip("_")


def pretty_name(text: str) -> str:
    """'ali khan' or 'ALI KHAN' -> 'Ali Khan'."""
    return " ".join(word.capitalize() for word in text.split())


def initials(name: str) -> str:
    """Capital first letter of the first name and of the last name."""
    parts = name.split()
    if not parts:
        return "U"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[-1][0]).upper()


@st.cache_resource
def get_knowledge(user_id: str):
    """One database per user, created once and reused."""
    return build_knowledge(user_id)


def hide_sidebar() -> None:
    st.markdown(
        """<style>
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {display: none;}
        </style>""",
        unsafe_allow_html=True,
    )


def centered_title(icon_name: str, color: str, title: str, subtitle: str) -> None:
    st.markdown(
        "<div style='text-align:center;padding:1.2rem 0 0.8rem 0'>"
        f"<div class='icon-circle' style='background:{color}1A'>{icon(icon_name, 30, color)}</div>"
        f"<div style='font-size:28px;font-weight:700;margin-top:10px'>{title}</div>"
        f"<div style='font-size:14px;opacity:.65;margin-top:2px'>{subtitle}</div>"
        "</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------- screen 1: role
def role_screen() -> None:
    hide_sidebar()
    centered_title("book", "#216CE8", "Study Buddy", "Your personal AI-powered learning companion")

    _, middle, _ = st.columns([1, 3, 1])

    with middle:
        st.markdown(
            "<div style='text-align:center;font-size:18px;font-weight:600'>"
            "Choose your role to continue</div>",
            unsafe_allow_html=True,
        )

        for col, (name, (icon_name, text, color)) in zip(st.columns(2), ROLES.items()):
            with col, st.container(border=True):
                st.markdown(
                    "<div class='role-card' style='text-align:center;padding:6px 0 2px 0'>"
                    f"<div class='icon-circle' style='background:{color}1A'>{icon(icon_name, 30, color)}</div>"
                    f"<div style='font-size:20px;font-weight:700;margin:8px 0 2px 0'>{name}</div>"
                    f"<div style='font-size:13px;opacity:.65;min-height:38px'>{text}</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                if st.button(f"Continue as {name}", type="primary", key=f"pick_{name}"):
                    st.session_state["role"] = name
                    st.rerun()


# ---------------------------------------------------------------- screen 2: ID
def id_screen(role: str) -> None:
    hide_sidebar()
    icon_name, _, color = ROLES[role]
    centered_title(icon_name, color, f"{role} Login", "Welcome! Enter your details to continue.")

    _, middle, _ = st.columns([1, 2, 1])

    with middle:
        with st.container(border=True):
            with st.form("id_form"):
                raw_name = st.text_input("Full name", placeholder="e.g. Ali Khan")
                raw_id = st.text_input(f"{role} ID", placeholder=f"Enter your {role.lower()} ID")
                submitted = st.form_submit_button("Continue", type="primary")

            if submitted:
                uid = safe_name(raw_id)
                name = pretty_name(raw_name)

                if not name:
                    st.error("Please enter your full name.")
                elif not uid:
                    st.error("Please enter your ID.")
                else:
                    st.session_state["user_id"] = uid
                    st.session_state["display_name"] = name
                    st.rerun()

        if st.button("Back", key="back_btn"):
            st.session_state.pop("role", None)
            st.rerun()


role = st.session_state.get("role")
user_id = st.session_state.get("user_id")

if not role:
    role_screen()
    st.stop()

if not user_id:
    id_screen(role)
    st.stop()


# ---------------------------------------------------------------- screen 3: dashboard
accent = ROLES[role][2]
display_name = pretty_name(
    st.session_state.get("display_name") or user_id.replace("_", " ").replace("-", " ")
)

knowledge = get_knowledge(user_id)

# Every user's subject will be in separate Streamlit State.
subjects_key = f"subjects::{user_id}"

if subjects_key not in st.session_state:
    st.session_state[subjects_key] = get_subjects(knowledge)

subjects = st.session_state[subjects_key]

# ---------------- sidebar ----------------
st.sidebar.markdown(
    f"<div class='side-title'>{icon('book', 22, accent)}<span>Study Buddy</span></div>"
    "<div class='side-sub'>Your AI-powered learning companion</div>"
    f"<div class='side-label'>{icon('cap', 17)}<span>My Learning</span></div>",
    unsafe_allow_html=True,
)

choice = st.sidebar.selectbox("Chat subject", [ALL_NOTES] + subjects)
subject = None if choice == ALL_NOTES else choice

st.sidebar.markdown(
    f"<div class='side-label'>{icon('upload', 17)}<span>Add Notes</span></div>",
    unsafe_allow_html=True,
)

upload_choice = st.sidebar.selectbox("Save file under", [NEW_SUBJECT] + subjects)


if upload_choice == NEW_SUBJECT:
    typed = st.sidebar.text_input("New subject name", placeholder="e.g. Computer Science").strip()
    # same name in any capitalisation reuses the existing subject
    upload_subject = next((s for s in subjects if s.lower() == typed.lower()), typed)
else:
    upload_subject = upload_choice

uploaded = st.sidebar.file_uploader(
    "Upload PDF or Word document",
    type=["pdf", "docx"],
    label_visibility="collapsed",
)

upload_label = "Upload course notes" if role == "Teacher" else "Add to my notes"

if st.sidebar.button(upload_label, type="primary"):
    if uploaded is None:
        st.session_state["flash"] = ("error", "Choose a file first.")
    elif not upload_subject:
        st.session_state["flash"] = ("error", "Type a subject name first.")
    else:
        save_dir = UPLOAD_ROOT / user_id / safe_name(upload_subject)
        save_dir.mkdir(parents=True, exist_ok=True)
        save_path = save_dir / Path(uploaded.name).name
        save_path.write_bytes(uploaded.getbuffer())

        with st.spinner("Reading and indexing your file. Please wait..."):
            ok, message = ingest_file_for_user(
                knowledge=knowledge,
                file_path=str(save_path),
                user_id=user_id,
                subject=upload_subject,
            )

        st.session_state["flash"] = ("success" if ok else "error", message)
        st.session_state.pop(subjects_key, None)   # refresh subject list

    st.rerun()

flash = st.session_state.pop("flash", None)
if flash:
    getattr(st.sidebar, flash[0])(flash[1])

st.sidebar.divider()

if st.sidebar.button("Log out", key="logout"):
    for key in ("role", "user_id", "display_name"):
        st.session_state.pop(key, None)
    st.rerun()

# ---------------- agent (one per user + subject) ----------------
# Same user + same subject = same agent session/history.
agent_key = f"agent::{user_id}::{subject or 'all_notes'}"

if agent_key not in st.session_state:
    st.session_state[agent_key] = build_agent(
        knowledge=knowledge,
        user_id=user_id,
        subject=subject,
    )

agent = st.session_state[agent_key]

# ---------------- header ----------------
left, right = st.columns([7, 3], vertical_alignment="center")

with left:
    st.markdown(
        f"<div class='dash-title'>{html.escape(role)} Dashboard</div>"
        f"<div class='dash-sub'>Welcome back, {html.escape(display_name)}! "
        "Ready to learn something new?</div>",
        unsafe_allow_html=True,
    )

with right:
    st.markdown(
        "<div class='profile'>"
        f"<div class='avatar' style='background:{accent}'>{html.escape(initials(display_name))}</div>"
        "<div class='pill'>"
        f"<div class='pill-name'>{html.escape(display_name)}</div>"
        f"<div class='pill-role' style='color:{accent}'>{html.escape(role)}</div>"
        "</div></div>",
        unsafe_allow_html=True,
    )

st.divider()

st.markdown(
    f"<div class='subject-banner' style='border-left:5px solid {accent}'>"
    f"{icon('book', 18, accent)}<span>Current subject: {html.escape(choice)}</span></div>",
    unsafe_allow_html=True,
)

# ---------------- chat ----------------
# Session state becomes empty after a Streamlit restart.
# Therefore, load the stored chat history from the database for the first time.
history_key = f"history::{user_id}::{subject or 'all_notes'}"

if history_key not in st.session_state:
    try:
        saved_messages = agent.get_chat_history()

        st.session_state[history_key] = [
            {
                "role": message.role,
                "content": message.content,
            }
            for message in saved_messages
            if message.role in {"user", "assistant"}
            and isinstance(message.content, str)
            and message.content.strip()
        ]

    except Exception:
        # Agar history load mein issue aaye, app blank chat se start hogi.
        st.session_state[history_key] =  []

history = st.session_state[history_key]

if not history:
    if subjects:
        hero_icon = "chat"
        hero_title = "Ask a question about your notes"
        hero_text = "I'll help you find answers from your uploaded notes."
    else:
        hero_icon = "upload"
        hero_title = "Upload your first notes"
        hero_text = "Use the sidebar to add a PDF or Word file, then ask your questions here."

    st.markdown(
        "<div class='hero-card'>"
        f"<div class='icon-circle' style='background:{accent}1A'>{icon(hero_icon, 30, accent)}</div>"
        f"<div class='hero-title'>{hero_title}</div>"
        f"<div class='hero-text'>{hero_text}</div>"
        "</div>",
        unsafe_allow_html=True,
    )

for msg in history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

question = st.chat_input("Ask a question about your notes...")

if question:
    history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching your notes..."):
            try:
                answer = agent.run(question).content
            except Exception as error:
                answer = f"Sorry, something went wrong: {error}"
        st.markdown(answer)

    history.append({"role": "assistant", "content": answer})
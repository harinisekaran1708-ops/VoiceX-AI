import streamlit as st
import os
import io
import csv
import json
import time
import html
import textwrap
from datetime import datetime

import speech_recognition as sr

from assistant import process_command, speak
# ============================================================
# UNIVERSAL WINDOWS APPLICATION LAUNCHER
# ============================================================

import subprocess
import difflib
import re


_original_process_command = process_command


def _get_windows_apps():

    """
    Get applications registered in the Windows Start Menu.
    Works for normal desktop applications and Microsoft Store apps.
    """

    try:

        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                "Get-StartApps | ConvertTo-Json -Compress"
            ],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode != 0:
            return []

        output = result.stdout.strip()

        if not output:
            return []

        data = __import__("json").loads(output)

        if isinstance(data, dict):
            data = [data]

        apps = []

        for item in data:

            if not isinstance(item, dict):
                continue

            name = str(
                item.get("Name", "")
            ).strip()

            app_id = str(
                item.get("AppID", "")
            ).strip()

            if name and app_id:

                apps.append({
                    "name": name,
                    "appid": app_id
                })

        return apps

    except Exception:

        return []


def _normalize_app_name(text):

    text = text.lower().strip()

    # Remove words that are normally used in a voice command
    text = re.sub(
        r"\b(open|launch|start|run|execute|please|application|app)\b",
        " ",
        text
    )

    # Normalize common speech variations
    replacements = {
        "microsoft office": "office",
        "ms office": "office",
        "read for": "reader",
        "read four": "reader",
        "adobe read for": "adobe reader",
        "visual studio code": "visual studio code",
        "vs code": "visual studio code",
    }

    for old, new in replacements.items():

        text = text.replace(
            old,
            new
        )

    text = re.sub(
        r"[^a-zA-Z0-9 ]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return text


def _find_best_windows_app(command):

    apps = _get_windows_apps()

    if not apps:
        return None

    query = _normalize_app_name(command)

    if not query:
        return None

    query_words = set(
        query.split()
    )

    best_app = None
    best_score = 0

    for app in apps:

        app_name = app["name"]

        normalized_name = _normalize_app_name(
            app_name
        )

        if not normalized_name:
            continue

        name_words = set(
            normalized_name.split()
        )

        # ----------------------------------------------------
        # Exact match
        # ----------------------------------------------------

        if query == normalized_name:

            return app

        # ----------------------------------------------------
        # Query contained inside application name
        # ----------------------------------------------------

        if (
            query in normalized_name
            or normalized_name in query
        ):

            score = 90

        else:

            # ------------------------------------------------
            # Word matching
            # ------------------------------------------------

            common_words = (
                query_words
                & name_words
            )

            word_score = (
                len(common_words)
                / max(len(query_words), 1)
                * 100
            )

            # ------------------------------------------------
            # Fuzzy matching
            # ------------------------------------------------

            fuzzy_score = (
                difflib.SequenceMatcher(
                    None,
                    query,
                    normalized_name
                ).ratio()
                * 100
            )

            score = max(
                word_score,
                fuzzy_score
            )

        if score > best_score:

            best_score = score
            best_app = app

    # --------------------------------------------------------
    # Only accept a reasonably good match
    # --------------------------------------------------------

    if best_app and best_score >= 45:

        return best_app

    return None


def _open_windows_app(command):

    """
    Universal application opener.

    Searches Windows Start Menu applications and launches
    the closest matching application.
    """

    app = _find_best_windows_app(
        command
    )

    if app is None:

        return None

    try:

        app_id = app["appid"]
        app_name = app["name"]

        # ----------------------------------------------------
        # Launch the application through Windows AppsFolder
        # ----------------------------------------------------

        subprocess.Popen(
            [
                "explorer.exe",
                f"shell:AppsFolder\\{app_id}"
            ],
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        return (
            f"Opening {app_name}"
        )

    except Exception:

        return None


def process_command(command):

    """
    New universal command processor.

    First checks whether the user wants to open an application.
    If not, the original assistant.py command processor is used.
    """

    command_text = str(
        command
    ).strip()

    command_lower = command_text.lower()

    # --------------------------------------------------------
    # Detect application-opening commands
    # --------------------------------------------------------

    open_command = re.match(
        r"^\s*"
        r"(open|launch|start|run|execute)"
        r"\s+(.+?)"
        r"\s*$",
        command_lower,
        re.IGNORECASE
    )

    if open_command:

        app_request = open_command.group(2).strip()

        result = _open_windows_app(
            app_request
        )

        if result:

            return result

    # --------------------------------------------------------
    # If it is not an application command,
    # use your ORIGINAL assistant.py logic.
    # --------------------------------------------------------

    return _original_process_command(
        command_text
    )
from speaker_recognition import (
    load_speaker_model,
    load_speakers,
    register_speaker,
    identify_speaker,
)

# ------------------------------------------------------------
# FIX: Remove ALL leading indentation from multiline HTML/Markdown.
# Streamlit's Markdown parser treats lines indented by 4+ spaces
# as code blocks. This is why nested <div> elements were appearing
# as visible source code in the browser.
# ------------------------------------------------------------
_original_st_markdown = st.markdown

def _voicex_markdown(body, *args, **kwargs):
    if isinstance(body, str):
        body = "\n".join(line.lstrip() for line in body.splitlines())
    return _original_st_markdown(body, *args, **kwargs)

st.markdown = _voicex_markdown


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="VoiceX AI | Voice Intelligence",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
EVALUATION_FILE = os.path.join(DATA_DIR, "evaluation_results.json")

os.makedirs(DATA_DIR, exist_ok=True)


# ============================================================
# SESSION STATE
# ============================================================

for key, value in {
    "page": "Dashboard",
    "last_command": "",
    "last_response": "",
}.items():

    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# SPEAKER MODEL
# ============================================================

@st.cache_resource(show_spinner="Loading VoiceX AI speaker model...")
def get_speaker_model():
    return load_speaker_model()


# ============================================================
# EVALUATION FUNCTIONS
# ============================================================

def load_evaluations():

    if os.path.exists(EVALUATION_FILE):

        try:

            with open(
                EVALUATION_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                data = json.load(file)

            return data if isinstance(data, list) else []

        except (json.JSONDecodeError, OSError):

            return []

    return []


def save_evaluation(record):

    records = load_evaluations()

    records.append(record)

    with open(
        EVALUATION_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            records,
            file,
            indent=4
        )


# ============================================================
# REGISTERED SPEAKERS
# ============================================================

def get_registered_speakers():

    try:

        speakers = load_speakers()

        if isinstance(speakers, dict):

            return list(speakers.keys())

        if isinstance(speakers, list):

            return [
                item.get("name", str(item))
                if isinstance(item, dict)
                else str(item)

                for item in speakers
            ]

    except Exception:

        pass

    return []


# ============================================================
# UI FUNCTIONS
# ============================================================

def render_hero(
    title,
    subtitle,
    tag="VOICE INTELLIGENCE PLATFORM"
):

    st.markdown(
        f"""
        <section class="hero">

            <div class="hero-tag">
                {html.escape(tag)}
            </div>

            <div class="hero-title">
                {html.escape(title)}
            </div>

            <div class="hero-subtitle">
                {html.escape(subtitle)}
            </div>

        </section>
        """,
        unsafe_allow_html=True,
    )


def render_card(
    icon,
    title,
    description
):

    st.markdown(
        f"""
        <div class="feature-card">

            <div class="feature-icon">
                {icon}
            </div>

            <div class="feature-title">
                {html.escape(title)}
            </div>

            <div class="feature-desc">
                {html.escape(description)}
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# CUSTOM CSS
# ============================================================

st.markdown(
    """
    <style>

    .stApp {

        background:
            radial-gradient(
                ellipse at 8% 0%,
                rgba(99,102,241,.19),
                transparent 38%
            ),

            radial-gradient(
                ellipse at 95% 18%,
                rgba(6,182,212,.10),
                transparent 30%
            ),

            linear-gradient(
                135deg,
                #080D1B 0%,
                #10172C 55%,
                #090E1C 100%
            );

        color:#F8FAFC;
    }


    .block-container {

        max-width:1450px;
        padding-top:2rem;
        padding-bottom:3rem;
    }


    [data-testid="stSidebar"] {

        background:
            linear-gradient(
                180deg,
                #111A30,
                #090F1F
            );

        border-right:1px solid #2A395B;
    }


    [data-testid="stSidebar"] * {

        color:#EAF0FF;
    }


    h1,
    h2,
    h3 {

        color:#F8FAFC !important;
        font-weight:750 !important;
    }


    p,
    li,
    label {

        color:#E2E8F0;
    }


    .hero {

        background:
            linear-gradient(
                115deg,
                #4338CA 0%,
                #7C3AED 52%,
                #0891B2 100%
            );

        padding:42px;
        border-radius:24px;
        margin-bottom:28px;

        box-shadow:
            0 15px 50px
            rgba(79,70,229,.25);

        border:
            1px solid
            rgba(255,255,255,.15);
    }


    .hero-tag {

        color:#E0E7FF;
        font-size:12px;
        font-weight:800;
        letter-spacing:3px;
    }


    .hero-title {

        color:#fff;
        font-size:clamp(30px,4vw,46px);
        font-weight:850;
        margin:15px 0;
        line-height:1.15;
    }


    .hero-subtitle {

        color:#F0F4FF;
        font-size:16px;
        line-height:1.8;
        max-width:850px;
    }


    .section-label {

        color:#A5B4FC;
        font-size:12px;
        font-weight:800;
        letter-spacing:2px;
        margin:10px 0 16px;
    }


    .feature-card {

        background:
            linear-gradient(
                145deg,
                #17223D,
                #111A2E
            );

        border:
            1px solid
            #34466C;

        border-radius:18px;
        padding:25px;

        min-height:165px;
        margin-bottom:16px;

        transition:all .22s ease;
    }


    .feature-card:hover {

        border-color:#A5B4FC;

        transform:translateY(-3px);

        box-shadow:
            0 8px 28px
            rgba(99,102,241,.2);
    }


    .feature-icon {

        font-size:32px;
        margin-bottom:12px;
    }


    .feature-title {

        color:#fff;
        font-size:19px;
        font-weight:750;
        margin-bottom:8px;
    }


    .feature-desc {

        color:#C5D2E8;
        font-size:14px;
        line-height:1.7;
    }


    [data-testid="stMetric"] {

        background:
            linear-gradient(
                145deg,
                #17223D,
                #111A2E
            );

        border:
            1px solid
            #34466C;

        padding:20px;
        border-radius:16px;
    }


    [data-testid="stMetricLabel"] {

        color:#C5D2E8 !important;
    }


    [data-testid="stMetricValue"] {

        color:#FFFFFF !important;
    }


    .stButton>button {

        background:
            linear-gradient(
                100deg,
                #6366F1,
                #8B5CF6
            );

        color:#fff;

        border:
            1px solid
            #8B8CF8;

        border-radius:12px;

        padding:10px 18px;

        font-weight:700;

        min-height:44px;

        transition:all .2s ease;
    }


    .stButton>button:hover {

        background:
            linear-gradient(
                100deg,
                #4F46E5,
                #7C3AED
            );

        color:#fff;

        border-color:#C4B5FD;

        box-shadow:
            0 5px 20px
            rgba(124,58,237,.3);
    }


    .stTextInput input,
    .stTextArea textarea {

        background:#17223D !important;
        color:#FFFFFF !important;

        border:
            1px solid
            #6479A5 !important;

        border-radius:10px !important;
    }


    .stTextInput input::placeholder,
    .stTextArea textarea::placeholder {

        color:#AAB8D0 !important;
        opacity:1 !important;
    }


    [data-testid="stWidgetLabel"] p {

        color:#E2E8F0 !important;
        font-weight:600 !important;
    }


    [data-baseweb="select"]>div {

        background:#17223D;
        color:#fff;
        border-color:#6479A5;
        border-radius:10px;
    }


    [data-testid="stFileUploader"] {

        background:#111A2E;
        border:
            1px dashed
            #6479A5;

        border-radius:14px;
        padding:12px;
    }


    [data-testid="stAudioInput"] {

        background:#17223D;
        border:
            1px solid
            #6479A5;

        border-radius:14px;
        padding:14px;
    }


    [data-testid="stExpander"] {

        background:#111A2E;

        border:
            1px solid
            #34466C;

        border-radius:12px;
    }


    .stTabs [data-baseweb="tab"] {

        background:#151F36;
        border-radius:10px 10px 0 0;
        color:#CBD5E1;
        padding:12px 18px;
    }


    .stTabs [aria-selected="true"] {

        background:#4F46E5 !important;
        color:#fff !important;
    }


    [data-testid="stCaptionContainer"] {

        color:#AAB8D0 !important;
    }


    .record-card {

        background:
            linear-gradient(
                145deg,
                #182746,
                #111A2E
            );

        border:
            1px solid
            #52658F;

        border-radius:22px;

        padding:28px;

        margin:12px 0 24px;
    }


    .record-title {

        color:#fff;
        font-size:23px;
        font-weight:800;
        margin-bottom:8px;
    }


    .record-desc {

        color:#D1DDF3;
        font-size:15px;
        line-height:1.7;
    }


    .record-status {

        color:#67E8F9;

        background:#102D43;

        border:
            1px solid
            #155E75;

        padding:12px 16px;

        border-radius:12px;

        font-weight:700;

        margin-top:12px;
    }


    .transcript-card {

        background:#111D35;

        border:
            1px solid
            #475B83;

        border-left:
            5px solid
            #A78BFA;

        border-radius:16px;

        padding:22px;

        color:#F8FAFC;

        font-size:17px;

        line-height:1.8;

        overflow-wrap:anywhere;
    }


    .footer {

        text-align:center;

        color:#AAB8D0;

        font-size:12px;

        padding:25px 0 5px;

        border-top:
            1px solid
            #25314B;

        margin-top:35px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

with st.sidebar:

    st.markdown(
        """
        <div style="padding:10px 0 20px;">

            <div style="font-size:36px;">
                🎙️
            </div>

            <div style="
                font-size:28px;
                font-weight:850;
                background:linear-gradient(
                    90deg,
                    #A78BFA,
                    #22D3EE
                );
                -webkit-background-clip:text;
                -webkit-text-fill-color:transparent;
            ">
                VoiceX AI
            </div>

            <div style="
                font-size:11px;
                color:#AAB8D0;
                letter-spacing:2px;
            ">
                VOICE INTELLIGENCE
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")

    pages = {

        "Dashboard":
            "🏠  Dashboard",

        "Voice Assistant":
            "⚡  Action Hub",

        "Speech Recognition":
            "〰️  Speech Recognition",

        "Speaker Recognition":
            "🧬  Speaker Recognition",

        "Performance Evaluation":
            "📊  Performance Lab",
    }

    for page_name, label in pages.items():

        if st.button(
            label,
            key=f"nav_{page_name}",
            use_container_width=True
        ):

            st.session_state.page = page_name
            st.rerun()

    st.markdown("---")

    st.markdown(
        """
        <div style="
            background:#151F36;
            padding:15px;
            border-radius:12px;
            border:1px solid #34466C;
        ">

            <div style="
                font-size:12px;
                color:#A5B4FC;
            ">
                SYSTEM STATUS
            </div>

            <div style="
                font-size:15px;
                font-weight:700;
                color:#34D399;
                margin-top:5px;
            ">
                ● VoiceX AI Ready
            </div>

            <div style="
                font-size:11px;
                color:#AAB8D0;
                margin-top:5px;
            ">
                AI Voice Platform
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )



# ============================================================
# WELCOME OPENING SCREEN
# ============================================================

st.markdown(
    """
<style>
.voicex-welcome {
    position: fixed;
    inset: 0;
    z-index: 99999;
    pointer-events: none;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    background: radial-gradient(circle at center, #172554 0%, #0B1020 42%, #050816 100%);
    animation: voicexWelcomeOut 4.5s ease forwards;
}
.voicex-welcome-inner {
    animation: voicexWelcomeIn 1.2s ease-out forwards;
}
.voicex-welcome-logo {
    font-size: 64px;
    margin-bottom: 12px;
    filter: drop-shadow(0 0 22px rgba(103,232,249,.55));
}
.voicex-welcome-title {
    font-size: clamp(38px, 7vw, 76px);
    font-weight: 900;
    letter-spacing: 3px;
    color: #FFFFFF;
    text-shadow: 0 0 30px rgba(129,140,248,.55);
}
.voicex-welcome-subtitle {
    margin-top: 12px;
    color: #C7D2FE;
    font-size: clamp(14px, 2vw, 20px);
    letter-spacing: 4px;
    font-weight: 700;
}
.voicex-welcome-line {
    width: 180px;
    height: 3px;
    margin: 25px auto 0;
    border-radius: 99px;
    background: linear-gradient(90deg, transparent, #67E8F9, #A78BFA, transparent);
    box-shadow: 0 0 18px rgba(103,232,249,.7);
}
@keyframes voicexWelcomeIn {
    0% { opacity: 0; transform: translateY(25px) scale(.94); }
    100% { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes voicexWelcomeOut {
    0%, 72% { opacity: 1; visibility: visible; }
    100% { opacity: 0; visibility: hidden; }
}
</style>
<div class="voicex-welcome">
    <div class="voicex-welcome-inner">
        <div class="voicex-welcome-logo">🎙️</div>
        <div class="voicex-welcome-title">Welcome to VoiceX AI</div>
        <div class="voicex-welcome-subtitle">VOICE INTELLIGENCE • READY</div>
        <div class="voicex-welcome-line"></div>
    </div>
</div>
""",
    unsafe_allow_html=True,
)


# ============================================================
# CURRENT PAGE
# ============================================================

page = st.session_state.page


# ============================================================
# DASHBOARD
# ============================================================

if page == "Dashboard":

    render_hero(
        "Welcome to VoiceX AI",

        "Experience intelligent voice interaction, "
        "speech recognition, and AI-powered speaker "
        "identification — all in one unified platform.",

        "✦ NEXT-GENERATION VOICE INTELLIGENCE",
    )


    speakers = get_registered_speakers()
    records = load_evaluations()


    col1, col2, col3 = st.columns(3)


    col1.metric(
        "Registered Speakers",
        len(speakers)
    )


    col2.metric(
        "Evaluation Samples",
        len(records)
    )


    if records:

        accuracy = (
            sum(
                r.get("correct") is True
                for r in records
            )
            / len(records)
            * 100
        )

        col3.metric(
            "Test Accuracy",
            f"{accuracy:.1f}%"
        )

    else:

        col3.metric(
            "Test Accuracy",
            "Not tested"
        )


    st.markdown(
        '<div class="section-label">'
        'YOUR AI WORKSPACE'
        '</div>',
        unsafe_allow_html=True
    )


    st.markdown("## Explore VoiceX AI")


    left, right = st.columns(
        2,
        gap="large"
    )


    with left:

        render_card(
            "🎙️",
            "Action Hub",
            "Control your computer, open applications, "
            "search the web, and interact using commands."
        )


        render_card(
            "🧬",
            "Speaker Recognition",
            "Register voice profiles and identify speakers "
            "using AI-powered voice embeddings."
        )


    with right:

        render_card(
            "〰️",
            "Speech Recognition",
            "Speak commands directly through your microphone "
            "and let VoiceX AI execute them."
        )


        render_card(
            "📊",
            "Performance Lab",
            "Explore recognition accuracy, FAR, FRR, "
            "and saved test history."
        )


    st.markdown("## Quick Launch")


    quick_cols = st.columns(4)


    quick_pages = [

        (
            "⚡ Action Hub",
            "Voice Assistant"
        ),

        (
            "〰️ Speech to Text",
            "Speech Recognition"
        ),

        (
            "🧬 Speaker ID",
            "Speaker Recognition"
        ),

        (
            "📊 Evaluation",
            "Performance Evaluation"
        ),
    ]


    for col, (label, target) in zip(
        quick_cols,
        quick_pages
    ):

        with col:

            if st.button(
                label,
                use_container_width=True
            ):

                st.session_state.page = target
                st.rerun()


# ============================================================
# ACTION HUB
# ============================================================

elif page == "Voice Assistant":

    render_hero(
        "Action Hub",
        "Give a command and let VoiceX AI turn it into an action.",
        "✦ INTELLIGENT VOICE COMMANDS"
    )


    st.markdown("## Command Center")


    st.info(
        "Try: Calculator, Open Notepad, Paint, "
        "Open YouTube, Google"
    )


    command = st.text_input(
        "Enter your command",
        placeholder="Type Calculator, Notepad, YouTube..."
    )


    if st.button(
        "🚀 Execute Command",
        use_container_width=True
    ):

        if command.strip():

            try:

                response = process_command(
                    command.strip()
                )


                st.session_state.last_command = command

                st.session_state.last_response = str(
                    response
                )


                response_lower = str(
                    response
                ).lower()


                launch_success = (

                    "opened successfully"
                    in response_lower

                    or response_lower.startswith(
                        "opening "
                    )

                    or response_lower.startswith(
                        "searching google"
                    )

                    or "launching"
                    in response_lower
                )


                if launch_success:

                    st.success(response)

                    st.balloons()

                elif (
                    "sorry"
                    in response_lower
                    or "unable"
                    in response_lower
                ):

                    st.warning(response)

                else:

                    st.info(response)


            except Exception as e:

                st.error(
                    f"Command error: {e}"
                )


        else:

            st.warning(
                "Please enter a command."
            )


    if st.session_state.last_response:

        st.markdown("---")

        st.markdown(
            "## Last Interaction"
        )


        st.markdown(
            f"**You:** "
            f"{st.session_state.last_command}"
        )


        st.markdown(
            f"**VoiceX AI:** "
            f"{st.session_state.last_response}"
        )


        if st.button(
            "🔊 Speak Response"
        ):

            speak(
                st.session_state.last_response
            )


# ============================================================
# SPEECH RECOGNITION - VOICE COMMANDS
# ============================================================

elif page == "Speech Recognition":

    render_hero(
        "Voice Command Center",

        "Speak a command and VoiceX AI will perform "
        "the action directly.",

        "✦ SPEAK • EXECUTE • CONTROL"
    )


    st.markdown(
        """
        <div class="record-card">

            <div class="record-title">
                🎙️ Voice Command Studio
            </div>

            <div class="record-desc">

                Speak a command such as
                <b>Calculator</b>,
                <b>YouTube</b>,
                <b>Notepad</b>,
                <b>Paint</b>, or
                <b>Google</b>.

                VoiceX AI will recognize your command
                and open it automatically.

            </div>

            <div class="record-status">
                ● MICROPHONE READY
            </div>

        </div>
        """,
        unsafe_allow_html=True,
    )


    st.markdown(
        "### 🎤 Speak Your Command"
    )


    st.info(
        "Try saying: Calculator • YouTube • "
        "Notepad • Paint • Google"
    )


    # ========================================================
    # MICROPHONE
    # ========================================================

    recorded_audio = st.audio_input(
        "🎙️ Click here and speak your command",
        key="voice_command_recorder"
    )


    if recorded_audio is not None:

        st.audio(recorded_audio)


        st.markdown(
            "### 🚀 Ready to Execute"
        )


        if st.button(
            "🚀 Recognize & Execute Command",
            use_container_width=True
        ):

            recognizer = sr.Recognizer()


            try:

                # ------------------------------------------------
                # Convert recorded audio to SpeechRecognition audio
                # ------------------------------------------------

                with sr.AudioFile(
                    io.BytesIO(
                        recorded_audio.getvalue()
                    )
                ) as source:

                    audio_data = recognizer.record(
                        source
                    )


                # ------------------------------------------------
                # Speech → Text
                # ------------------------------------------------

                with st.spinner(
                    "🎧 Listening to your command..."
                ):

                    command = recognizer.recognize_google(
                        audio_data
                    )


                # ------------------------------------------------
                # IMPORTANT
                # Send command to assistant.py
                # ------------------------------------------------

                response = process_command(
                    command
                )


                # ------------------------------------------------
                # Save command
                # ------------------------------------------------

                st.session_state.last_command = command

                st.session_state.last_response = str(
                    response
                )


                response_lower = str(
                    response
                ).lower()


                # ------------------------------------------------
                # Show result
                # ------------------------------------------------

                if (

                    "opening"
                    in response_lower

                    or "opened"
                    in response_lower

                    or "launching"
                    in response_lower

                    or "searching"
                    in response_lower

                ):

                    st.success(
                        f"✅ {response}"
                    )


                elif (

                    "sorry"
                    in response_lower

                    or "unable"
                    in response_lower

                    or "not recognize"
                    in response_lower

                ):

                    st.warning(
                        response
                    )


                else:

                    st.info(
                        response
                    )


            except sr.UnknownValueError:

                st.warning(
                    "VoiceX AI could not understand "
                    "your voice. Please speak clearly "
                    "and try again."
                )


            except sr.RequestError as e:

                st.error(
                    f"Speech recognition service error: "
                    f"{e}. Please check your internet connection."
                )


            except Exception as e:

                st.error(
                    f"Voice command error: {e}"
                )


    else:

        st.markdown(
            """
            <div class="record-status">

                🎤 Waiting for your voice command...

            </div>
            """,
            unsafe_allow_html=True
        )


    # ========================================================
    # LAST COMMAND
    # ========================================================

    if st.session_state.last_command:

        st.markdown("---")

        st.markdown(
            "### 📡 Last Command"
        )


        st.markdown(
            f"""
            <div class="transcript-card">

                🎙️ Command received:
                <b>
                    {html.escape(
                        st.session_state.last_command
                    )}
                </b>

                <br><br>

                🤖 VoiceX AI:
                <b>
                    {html.escape(
                        st.session_state.last_response
                    )}
                </b>

            </div>
            """,
            unsafe_allow_html=True
        )


        if st.button(
            "🔊 Speak Response"
        ):

            if st.session_state.last_response:

                speak(
                    st.session_state.last_response
                )


    st.caption(
        "Speak naturally. VoiceX AI recognizes your "
        "command and executes the corresponding action."
    )


# ============================================================
# SPEAKER RECOGNITION
# ============================================================

elif page == "Speaker Recognition":

    render_hero(
        "Speaker Recognition",
        "Register voices and identify speakers using AI voice embeddings.",
        "✦ AI SPEAKER IDENTIFICATION"
    )


    speakers = get_registered_speakers()


    c1, c2 = st.columns(2)


    c1.metric(
        "Enrolled Speakers",
        len(speakers)
    )


    c2.metric(
        "Recognition Engine",
        "ECAPA-TDNN"
    )


    tab1, tab2 = st.tabs(
        [
            "➕ Register Speaker",
            "🔍 Identify Speaker"
        ]
    )


    # ========================================================
    # REGISTER SPEAKER
    # ========================================================

    with tab1:

        st.markdown(
            "## Create Voice Profile"
        )


        speaker_name = st.text_input(
            "Speaker Name",
            placeholder="Enter full name",
            key="speaker_name"
        )


        reg_audio = st.audio_input(
            "🎙️ Record speaker voice",
            key="register_audio"
        )


        if reg_audio:

            st.audio(
                reg_audio
            )


        if st.button(
            "🧬 Register Voice"
        ):

            if not speaker_name.strip():

                st.warning(
                    "Enter a speaker name."
                )


            elif reg_audio is None:

                st.warning(
                    "Record a voice sample first."
                )


            else:

                try:

                    with st.spinner(
                        "Registering voice profile..."
                    ):

                        model = get_speaker_model()

                        result = register_speaker(
                            speaker_name.strip(),
                            reg_audio.getvalue(),
                            model
                        )


                    if result is False:

                        st.error(
                            "Registration failed. "
                            "Check the recording and try again."
                        )

                    else:

                        st.success(
                            f"Voice profile registered "
                            f"for {speaker_name}!"
                        )

                        st.balloons()

                        st.rerun()


                except Exception as e:

                    st.error(
                        f"Registration error: {e}"
                    )


        st.markdown(
            "### Enrolled Voice Profiles"
        )


        speakers = get_registered_speakers()


        if speakers:

            for name in speakers:

                st.markdown(
                    f"🟢 **{html.escape(str(name))}**"
                )

        else:

            st.info(
                "No speaker profiles registered yet."
            )


    # ========================================================
    # IDENTIFY SPEAKER
    # ========================================================

    with tab2:

        st.markdown(
            "## Identify a Speaker"
        )


        st.write(
            "Record a voice sample and compare it "
            "with enrolled profiles."
        )


        speakers = get_registered_speakers()


        actual_speaker = st.selectbox(
            "Actual speaker (for evaluation)",
            ["Unknown Speaker"] + speakers,
            key="actual_speaker"
        )


        id_audio = st.audio_input(
            "🎙️ Record voice to identify",
            key="identify_audio"
        )


        if id_audio:

            st.audio(
                id_audio
            )


        if st.button(
            "🔍 Identify Voice"
        ):

            if id_audio is None:

                st.warning(
                    "Record a voice sample first."
                )


            elif not speakers:

                st.warning(
                    "Register at least one speaker first."
                )


            else:

                try:

                    model = get_speaker_model()


                    start_time = time.time()


                    with st.spinner(
                        "Analyzing voice sample..."
                    ):

                        result = identify_speaker(
                            id_audio.getvalue(),
                            model
                        )


                    processing_time = (
                        time.time()
                        - start_time
                    )


                    predicted_speaker = (
                        "Unknown Speaker"
                    )

                    similarity = None


                    if isinstance(
                        result,
                        (tuple, list)
                    ):

                        if (
                            len(result) >= 1
                            and result[0]
                        ):

                            predicted_speaker = str(
                                result[0]
                            )


                        if len(result) >= 2:

                            try:

                                similarity = float(
                                    result[1]
                                )

                            except (
                                ValueError,
                                TypeError
                            ):

                                pass


                    elif (
                        isinstance(result, str)
                        and result
                    ):

                        predicted_speaker = result


                    st.markdown(
                        "### Recognition Result"
                    )


                    if (
                        predicted_speaker
                        != "Unknown Speaker"
                    ):

                        st.success(
                            f"🧬 Identified Speaker: "
                            f"{predicted_speaker}"
                        )

                        st.balloons()

                    else:

                        st.warning(
                            "Speaker could not be identified."
                        )


                    r1, r2 = st.columns(2)


                    r1.metric(
                        "Similarity Score",
                        (
                            f"{similarity:.4f}"
                            if similarity is not None
                            else "N/A"
                        )
                    )


                    r2.metric(
                        "Processing Time",
                        f"{processing_time:.2f} sec"
                    )


                    record = {

                        "date":
                            datetime.now().strftime(
                                "%Y-%m-%d %H:%M:%S"
                            ),

                        "actual_speaker":
                            actual_speaker,

                        "predicted_speaker":
                            predicted_speaker,

                        "similarity":
                            similarity,

                        "processing_time":
                            round(
                                processing_time,
                                4
                            ),

                        "correct":
                            actual_speaker
                            == predicted_speaker,
                    }


                    save_evaluation(
                        record
                    )


                    st.info(
                        "Evaluation result saved."
                    )


                except Exception as e:

                    st.error(
                        f"Identification error: {e}"
                    )


# ============================================================
# PERFORMANCE LAB
# ============================================================

elif page == "Performance Evaluation":

    render_hero(
        "Performance Lab",
        "Measure speaker recognition performance with saved test results.",
        "✦ RECOGNITION ANALYTICS"
    )


    records = load_evaluations()


    if not records:

        st.info(
            "No evaluation records yet. "
            "Identify speakers first to collect test results."
        )


    else:

        total = len(records)


        correct = sum(
            r.get("correct") is True
            for r in records
        )


        accuracy = (
            correct / total * 100
        )


        registered_actual = [
            r
            for r in records
            if r.get("actual_speaker")
            != "Unknown Speaker"
        ]


        unknown_actual = [
            r
            for r in records
            if r.get("actual_speaker")
            == "Unknown Speaker"
        ]


        false_rejections = sum(
            r.get("predicted_speaker")
            == "Unknown Speaker"
            for r in registered_actual
        )


        false_acceptances = sum(
            r.get("predicted_speaker")
            != "Unknown Speaker"
            for r in unknown_actual
        )


        frr = (
            false_rejections
            / len(registered_actual)
            * 100
            if registered_actual
            else 0
        )


        far = (
            false_acceptances
            / len(unknown_actual)
            * 100
            if unknown_actual
            else 0
        )


        avg_time = (
            sum(
                float(
                    r.get(
                        "processing_time",
                        0
                    )
                    or 0
                )
                for r in records
            )
            / total
        )


        st.markdown(
            "## Performance Overview"
        )


        c1, c2, c3 = st.columns(3)


        c1.metric(
            "Recognition Accuracy",
            f"{accuracy:.2f}%"
        )


        c2.metric(
            "False Acceptance Rate",
            f"{far:.2f}%"
        )


        c3.metric(
            "False Rejection Rate",
            f"{frr:.2f}%"
        )


        c4, c5 = st.columns(2)


        c4.metric(
            "Total Test Samples",
            total
        )


        c5.metric(
            "Average Processing Time",
            f"{avg_time:.2f}s"
        )


        st.markdown("---")


        st.markdown(
            "## Evaluation History"
        )


        for index, record in enumerate(
            reversed(records),
            start=1
        ):

            with st.expander(
                f"Test {total - index + 1} | "
                f"{record.get('date', 'Unknown date')}"
            ):

                st.write(
                    "**Actual Speaker:**",
                    record.get(
                        "actual_speaker",
                        "N/A"
                    )
                )


                st.write(
                    "**Predicted Speaker:**",
                    record.get(
                        "predicted_speaker",
                        "N/A"
                    )
                )


                st.write(
                    "**Similarity:**",
                    record.get(
                        "similarity",
                        "N/A"
                    )
                )


                st.write(
                    "**Processing Time:**",
                    record.get(
                        "processing_time",
                        "N/A"
                    ),
                    "seconds"
                )


                st.write(
                    "**Correct Prediction:**",
                    "Yes"
                    if record.get("correct")
                    else "No"
                )


        st.markdown("---")


        st.markdown(
            "## Export Evaluation Results"
        )


        csv_buffer = io.StringIO()


        fields = [
            "date",
            "actual_speaker",
            "predicted_speaker",
            "similarity",
            "processing_time",
            "correct"
        ]


        writer = csv.DictWriter(
            csv_buffer,
            fieldnames=fields
        )


        writer.writeheader()


        writer.writerows(
            records
        )


        st.download_button(
            "⬇️ Download Evaluation CSV",

            data=csv_buffer.getvalue(),

            file_name="voicex_evaluation.csv",

            mime="text/csv",
        )


        if st.button(
            "🗑️ Clear Evaluation History"
        ):

            with open(
                EVALUATION_FILE,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    [],
                    file
                )


            st.success(
                "Evaluation history cleared."
            )


            st.rerun()


# ============================================================
# FOOTER
# ============================================================

st.markdown(
    """
    <div class="footer">

        VOICEX AI
        &nbsp; | &nbsp;
        AI-BASED VOICE RECOGNITION SYSTEM

        <br><br>

        Intelligent Voice Technology

    </div>
    """,
    unsafe_allow_html=True,
)
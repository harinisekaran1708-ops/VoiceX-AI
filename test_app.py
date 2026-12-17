
import streamlit as st

st.set_page_config(
    page_title="VoiceX AI Test",
    page_icon="🎤",
    layout="wide"
)

st.title("VoiceX AI")
st.header("AI-Based Voice Recognition System")

st.success("Streamlit is working successfully!")

st.write("Welcome to VoiceX AI.")

name = st.text_input("Enter your name")

if st.button("Submit"):
    st.write(f"Hello, {name}!")
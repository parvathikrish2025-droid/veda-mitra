import streamlit as st

st.title("Microphone test")

audio = st.audio_input(
    "Tap the microphone and record",
    sample_rate=16000,
    key="mic_test",
)

if audio is not None:
    st.success(f"Recorded {audio.size} bytes")
    st.audio(audio)


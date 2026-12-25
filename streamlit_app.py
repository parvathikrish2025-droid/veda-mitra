import streamlit as st

st.title("Microphone test")

st.write("Streamlit version:", st.__version__)


sample_rate=None

audio = st.audio_input(
    "Tap the microphone and record",
    sample_rate=sample_rate,
    key="mic_test",
)

if audio is not None:
    st.success(f"Recorded {audio.size} bytes")
    st.audio(audio)


import streamlit as st
from google import genai
from google.genai import types
from pydub import AudioSegment
from pydub.silence import split_on_silence
import os

st.set_page_config(page_title="Veda Mitra - Vedic Chanting Coach", page_icon="🕉️", layout="centered")

# Initialize Gemini Client using Streamlit Secrets
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

LESSONS_DIR = "lessons"
os.makedirs(LESSONS_DIR, exist_ok=True)

tab_mom, tab_admin = st.tabs(["🙏 பயிற்சி (Practice)", "⚙️ பாடம் சேர்க்க (Add Lesson)"])

# --- TAB 1: PRACTICE INTERFACE (FOR MOM / YOU) ---
with tab_mom:
    st.header("🕉️ வேத பாராயணப் பயிற்சி")
    
    lessons = sorted([d for d in os.listdir(LESSONS_DIR) if os.path.isdir(os.path.join(LESSONS_DIR, d))])
    if not lessons:
        st.info("முதலில் 'பாடம் சேர்க்க' பகுதியில் ஆசிரியரின் ஆடியோவைப் பதிவேற்றவும்.")
    else:
        selected_lesson = st.selectbox("பாடத்தைத் தேர்ந்தெடுக்கவும் (Select Lesson):", lessons)
        lesson_path = os.path.join(LESSONS_DIR, selected_lesson)
        clips = sorted([f for f in os.listdir(lesson_path) if f.endswith(".mp3")])
        
        if clips:
            selected_clip = st.selectbox("வரி எண் (Select Line):", clips)
            ref_audio_path = os.path.join(lesson_path, selected_clip)
            
            st.subheader("1. ஆசிரியரின் குரலைக் கேளுங்கள்")
            st.audio(ref_audio_path)
            
            st.subheader("2. உங்கள் குரலைப் பதிவு செய்யுங்கள் அல்லது பதிவேற்றவும்")
            input_method = st.radio(
                "முறையைத் தேர்ந்தெடுக்கவும் (Choose method):",
                ["🎙️ நேரடியாகப் பதிவு செய் (Record Live)", "📁 ஆடியோ கோப்பைப் பதிவேற்று (Upload Audio File)"],
                horizontal=True
            )

            student_bytes = None
            student_mime = "audio/wav"

            if input_method == "🎙️ நேரடியாகப் பதிவு செய் (Record Live)":
                mom_audio = st.audio_input("மைக் பட்டனை அழுத்திச் சொல்லவும்")
                if mom_audio is not None:
                    student_bytes = mom_audio.getvalue()
                    student_mime = "audio/wav"
            else:
                uploaded_practice = st.file_uploader(
                    "உங்கள் பயிற்சி ஆடியோவைத் தேர்ந்தெடுக்கவும் (WhatsApp .ogg, .m4a, .mp3, .wav)",
                    type=["ogg", "m4a", "mp3", "wav"],
                    key="student_upload"
                )
                if uploaded_practice is not None:
                    st.audio(uploaded_practice)
                    student_bytes = uploaded_practice.getvalue()
                    ext = uploaded_practice.name.split(".")[-1].lower()
                    mime_map = {
                        "mp3": "audio/mp3",
                        "wav": "audio/wav",
                        "ogg": "audio/ogg",
                        "m4a": "audio/mp4"
                    }
                    student_mime = mime_map.get(ext, "audio/mp3")

            if student_bytes is not None:
                if st.button("✅ சரிபார்க்கவும் (Check My Chanting)", type="primary", use_container_width=True):
                    with st.spinner("ஆசிரியரின் குரலுடன் ஒப்பிடுகிறது..."):
                        with open(ref_audio_path, "rb") as f:
                            teacher_bytes = f.read()
                        
                        prompt = """
                        You are a warm, respectful Vedic chanting coach helping a Tamil-speaking mother practice.
                        Audio 1 is her Guru's reference recording.
                        Audio 2 is her practice recording.
                        
                        Compare Audio 2 against Audio 1 carefully for:
                        1. Svara (pitch rises/drops - Udātta, Anudātta, Svarita)
                        2. Vowel length (Mātrā - short vs long vowels)
                        3. Consonant clarity (aspirated sounds, retroflex ḷa, visarga)
                        4. Speed and pauses.
                        
                        Respond ONLY in simple, respectful, encouraging Tamil (addressing her respectfully as 'அம்மா').
                        First praise what she chanted well, then gently point out at most 2 specific words/syllables to improve (writing Sanskrit words in Tamil script so she can read easily).
                        Keep it short and clear.
                        """
                        
                        response = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[
                                types.Part.from_bytes(data=teacher_bytes, mime_type="audio/mp3"),
                                types.Part.from_bytes(data=student_bytes, mime_type=student_mime),
                                prompt
                            ]
                        )
                        st.success("பயிற்சி குறிப்புகள்:")
                        st.markdown(response.text)

# --- TAB 2: ADMIN TAB (SPLIT TEACHER'S LONG AUDIO) ---
with tab_admin:
    st.subheader("Upload Teacher's Long Audio")
    lesson_name = st.text_input("Lesson Name (e.g., 01_Rudram_Anuvakam_1)")
    uploaded_file = st.file_uploader("Upload WhatsApp Audio (.ogg, .m4a, .mp3, .wav)", type=["ogg", "m4a", "mp3", "wav"])
    min_silence = st.slider("Pause duration between lines (ms)", 800, 3000, 1500, step=100)
    
    if uploaded_file and lesson_name and st.button("Split & Save Lesson"):
        with st.spinner("Splitting audio into lines..."):
            save_folder = os.path.join(LESSONS_DIR, lesson_name)
            os.makedirs(save_folder, exist_ok=True)
            
            audio = AudioSegment.from_file(uploaded_file)
            chunks = split_on_silence(
                audio,
                min_silence_len=min_silence,
                silence_thresh=audio.dBFS - 14,
                keep_silence=400
            )
            
            count = 0
            for chunk in chunks:
                if len(chunk) > 2000:  # Ignore clips shorter than 2 seconds
                    count += 1
                    chunk.export(os.path.join(save_folder, f"Line_{count:02d}.mp3"), format="mp3")
            
            st.success(f"Done! Created {count} practice clips in '{lesson_name}'.")
import streamlit as st
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from pydub import AudioSegment
from pydub.silence import split_on_silence
import os
import json

st.set_page_config(page_title="Veda Mitra - Vedic Chanting Coach", page_icon="🕉️", layout="centered")

# Initialize Gemini Client using Streamlit Secrets
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

LESSONS_DIR = "lessons"
os.makedirs(LESSONS_DIR, exist_ok=True)

# Structured schema with intersection check + separate bolded issue lines
class ChantingEvaluation(BaseModel):
    is_matching_verse: bool = Field(
        description="True ONLY if Audio 2 attempts to chant the same mantra/words as Audio 1. False if it is a completely different verse, silence, noise, or has no textual overlap."
    )
    mismatch_reason_tamil: str = Field(
        description="If is_matching_verse is False, explain politely in Tamil why it does not match (e.g., wrong line selected or unclear audio). Otherwise empty string."
    )
    overall_score: int = Field(description="Overall accuracy percentage from 0 to 100 (must be 0 if is_matching_verse is False)")
    svara_score: int = Field(description="Pitch and intonation (Udātta, Anudātta, Svarita) accuracy from 0 to 100 (0 if mismatch)")
    matra_score: int = Field(description="Vowel length (short vs long Mātrā) accuracy from 0 to 100 (0 if mismatch)")
    pronunciation_score: int = Field(description="Consonant clarity (aspirated sounds, retroflex ḷa, visarga) accuracy from 0 to 100 (0 if mismatch)")
    rhythm_score: int = Field(description="Pacing, speed, and pauses accuracy from 0 to 100 (0 if mismatch)")
    praise_tamil: str = Field(description="One short encouraging sentence in Tamil praising what she chanted well (addressing her as 'அம்மா').")
    issues_list: list[str] = Field(
        description="List of specific issues in Tamil, each as a separate item. Wrap the exact problematic Sanskrit sound/syllable in Tamil script in **bold** (e.g., '**நமஃ (namaḥ)** - விசர்க்கம் தெளிவாக ஒலிக்க வேண்டும்'). Empty list if no issues or mismatch."
    )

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

                        STEP 1 - INTERSECTION CHECK:
                        First verify if Audio 2 is actually chanting the same Sanskrit mantra/line as Audio 1.
                        - If Audio 2 is a completely different mantra/line, empty silence, or has no overlap with Audio 1, set 'is_matching_verse' to false, set all scores to 0, and write a gentle Tamil explanation in 'mismatch_reason_tamil' asking her to check if she selected the right line or recorded clearly.
                        - Only if Audio 2 attempts the same words as Audio 1, set 'is_matching_verse' to true and proceed to Step 2.

                        STEP 2 - EVALUATION & SCORING (0-100):
                        Compare Audio 2 against Audio 1 strictly for:
                        1. svara_score: Pitch rises/drops (Udātta, Anudātta, Svarita).
                        2. matra_score: Vowel length (short vs long Mātrā).
                        3. pronunciation_score: Consonant clarity (aspirated sounds, retroflex ḷa, visarga).
                        4. rhythm_score: Speed, flow, and pauses.
                        5. overall_score: Overall chanting accuracy.

                        STEP 3 - TAMIL FEEDBACK FORMAT:
                        - Address her respectfully as 'அம்மா'.
                        - In 'praise_tamil', write 1 encouraging sentence about what she chanted well.
                        - In 'issues_list', list each specific mistake as a separate string item in simple Tamil.
                        - CRITICAL: In every item of 'issues_list', put the exact problematic Sanskrit word/syllable in Tamil script wrapped in **double asterisks** so it appears in bold (for example: "**ருத்³ராய** - 'ரா' என்ற நெடில் எழுத்தை சற்று நீட்டி ஒலிக்கவும்").
                        """
                        
                        response = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[
                                types.Part.from_bytes(data=teacher_bytes, mime_type="audio/mp3"),
                                types.Part.from_bytes(data=student_bytes, mime_type=student_mime),
                                prompt
                            ],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                response_schema=ChantingEvaluation,
                            )
                        )
                        
                        result = json.loads(response.text)
                        st.divider()

                        # Handle non-intersecting / mismatched audio cleanly
                        if not result["is_matching_verse"]:
                            st.error("⚠️ பொருந்தாத பதிவு (Audio Mismatch)")
                            st.write(result["mismatch_reason_tamil"])
                        else:
                            # --- DISPLAY PERCENTAGE SCORECARD ---
                            st.subheader(f"📊 மொத்த மதிப்பெண் (Overall): {result['overall_score']}%")
                            st.progress(result['overall_score'] / 100)
                            
                            col1, col2 = st.columns(2)
                            with col1:
                                st.metric("🎵 ஸ்வரம் (Pitch / Svara)", f"{result['svara_score']}%")
                                st.metric("🗣️ உச்சரிப்பு (Pronunciation)", f"{result['pronunciation_score']}%")
                            with col2:
                                st.metric("⏱️ மாத்திரை (Vowel Length)", f"{result['matra_score']}%")
                                st.metric("🌊 தாளம் / வேகம் (Rhythm)", f"{result['rhythm_score']}%")
                            
                            st.divider()
                            st.success(f"👏 {result['praise_tamil']}")
                            
                            if result["issues_list"]:
                                st.subheader("🔍 திருத்த வேண்டிய இடங்கள் (Areas to Improve):")
                                for issue in result["issues_list"]:
                                    st.markdown(f"- {issue}")
                            else:
                                st.info("🌟 மிக அருமை அம்மா! எந்தப் பிழையும் இல்லை.")

# --- TAB 2: ADMIN TAB (SPLIT TEACHER'S LONG AUDIO) ---
with tab_admin:
    st.subheader("Upload Teacher's Long Audio")
    lesson_name = st.text_input("Lesson Name (e.g., 01_Rudram_Anuvakam_1)")
    uploaded_file = st.file_uploader("Upload WhatsApp Audio (.ogg, .m4a, .mp3, .wav)", type=["ogg", "m4a", "mp3", "wav"])
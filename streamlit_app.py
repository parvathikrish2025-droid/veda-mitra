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


# Structured schema supporting Tamil, English, or Bilingual feedback
class ChantingEvaluation(BaseModel):
    is_matching_verse: bool = Field(
        description="True ONLY if Audio 2 attempts to chant the same mantra/words as Audio 1. False if it is a completely different verse, silence, noise, or has no textual overlap."
    )
    mismatch_reason: str = Field(
        description="If is_matching_verse is False, explain politely in the requested language(s) why it does not match (e.g., wrong line selected or unclear audio). Otherwise empty string."
    )
    overall_score: int = Field(
        description="Overall accuracy percentage from 0 to 100 (must be 0 if is_matching_verse is False)"
    )
    svara_score: int = Field(
        description="Pitch and intonation (Udātta, Anudātta, Svarita) accuracy from 0 to 100 (0 if mismatch)"
    )
    matra_score: int = Field(
        description="Vowel length (short vs long Mātrā) accuracy from 0 to 100 (0 if mismatch)"
    )
    pronunciation_score: int = Field(
        description="Consonant clarity (aspirated sounds, retroflex ḷa, visarga) accuracy from 0 to 100 (0 if mismatch)"
    )
    rhythm_score: int = Field(
        description="Pacing, speed, and pauses accuracy from 0 to 100 (0 if mismatch)"
    )
    praise: str = Field(
        description="One short encouraging sentence in the requested language(s) praising what was chanted well."
    )
    issues_list: list[str] = Field(
        description="List of specific issues in the requested language(s), each as a separate item. Wrap the exact problematic Sanskrit sound/syllable in **bold** (e.g., '**நமஃ (namaḥ)** - ...'). Empty list if no issues or mismatch."
    )


# Top Language Selector
lang_choice = st.radio(
    "🌐 மொழி / Language:",
    ["தமிழ் (Tamil)", "English", "இரண்டும் (Both)"],
    horizontal=True,
)
is_tamil = lang_choice == "தமிழ் (Tamil)"
is_english = lang_choice == "English"

tab_mom, tab_admin = st.tabs([
    "🙏 பயிற்சி (Practice)" if not is_english else "🙏 Practice",
    "⚙️ பாடம் சேர்க்க (Add Lesson)" if not is_english else "⚙️ Add Lesson",
])

# --- TAB 1: PRACTICE INTERFACE ---
with tab_mom:
    st.header(
        "🕉️ வேத பாராயணப் பயிற்சி"
        if is_tamil
        else (
            "🕉️ Vedic Chanting Practice"
            if is_english
            else "🕉️ வேத பாராயணப் பயிற்சி / Vedic Chanting Practice"
        )
    )

    lessons = sorted(
        [d for d in os.listdir(LESSONS_DIR) if os.path.isdir(os.path.join(LESSONS_DIR, d))]
    )
    if not lessons:
        st.info(
            "முதலில் 'பாடம் சேர்க்க' பகுதியில் ஆசிரியரின் ஆடியோவைப் பதிவேற்றவும்."
            if is_tamil
            else "Please upload the teacher's audio in the 'Add Lesson' tab first."
        )
    else:
        lesson_label = (
            "பாடத்தைத் தேர்ந்தெடுக்கவும்:"
            if is_tamil
            else (
                "Select Lesson:"
                if is_english
                else "பாடத்தைத் தேர்ந்தெடுக்கவும் (Select Lesson):"
            )
        )
        selected_lesson = st.selectbox(lesson_label, lessons)
        lesson_path = os.path.join(LESSONS_DIR, selected_lesson)
        clips = sorted([f for f in os.listdir(lesson_path) if f.endswith(".mp3")])

        if clips:
            clip_label = (
                "வரி எண்:"
                if is_tamil
                else ("Select Line:" if is_english else "வரி எண் (Select Line):")
            )
            selected_clip = st.selectbox(clip_label, clips)
            ref_audio_path = os.path.join(lesson_path, selected_clip)

            st.subheader(
                "1. ஆசிரியரின் குரலைக் கேளுங்கள்"
                if is_tamil
                else (
                    "1. Listen to Teacher's Reference"
                    if is_english
                    else "1. ஆசிரியரின் குரலைக் கேளுங்கள் (Listen to Teacher)"
                )
            )
            st.audio(ref_audio_path)

            st.subheader(
                "2. உங்கள் குரலைப் பதிவு செய்யுங்கள் அல்லது பதிவேற்றவும்"
                if is_tamil
                else (
                    "2. Record or Upload Your Chanting"
                    if is_english
                    else "2. பதிவு செய்யுங்கள் / பதிவேற்றுங்கள் (Record or Upload)"
                )
            )

            opt_record = (
                "🎙️ நேரடியாகப் பதிவு செய்"
                if is_tamil
                else (
                    "🎙️ Record Live"
                    if is_english
                    else "🎙️ நேரடியாகப் பதிவு செய் (Record Live)"
                )
            )
            opt_upload = (
                "📁 ஆடியோ கோப்பைப் பதிவேற்று"
                if is_tamil
                else (
                    "📁 Upload Audio File"
                    if is_english
                    else "📁 ஆடியோ கோப்பைப் பதிவேற்று (Upload File)"
                )
            )

            input_method = st.radio(
                "முறையைத் தேர்ந்தெடுக்கவும்:"
                if is_tamil
                else (
                    "Choose input method:"
                    if is_english
                    else "முறையைத் தேர்ந்தெடுக்கவும் (Choose method):"
                ),
                [opt_record, opt_upload],
                horizontal=True,
            )

            student_bytes = None
            student_mime = "audio/wav"

            if input_method == opt_record:
                mic_label = (
                    "மைக் பட்டனை அழுத்திச் சொல்லவும்"
                    if is_tamil
                    else (
                        "Tap the mic and chant"
                        if is_english
                        else "மைக் பட்டனை அழுத்திச் சொல்லவும் (Tap mic to record)"
                    )
                )
                mom_audio = st.audio_input(mic_label,, sample_rate=16000)
                if mom_audio is not None:
                    student_bytes = mom_audio.getvalue()
                    student_mime = "audio/wav"
            else:
                upload_label = (
                    "உங்கள் பயிற்சி ஆடியோவைத் தேர்ந்தெடுக்கவும் (.ogg, .m4a, .mp3, .wav)"
                    if is_tamil
                    else (
                        "Choose your practice audio (.ogg, .m4a, .mp3, .wav)"
                        if is_english
                        else "பயிற்சி ஆடியோவைத் தேர்ந்தெடுக்கவும் / Upload Practice Audio"
                    )
                )
                uploaded_practice = st.file_uploader(
                    upload_label,
                    type=["ogg", "m4a", "mp3", "wav"],
                    key="student_upload",
                )
                if uploaded_practice is not None:
                    st.audio(uploaded_practice)
                    student_bytes = uploaded_practice.getvalue()
                    ext = uploaded_practice.name.split(".")[-1].lower()
                    mime_map = {
                        "mp3": "audio/mp3",
                        "wav": "audio/wav",
                        "ogg": "audio/ogg",
                        "m4a": "audio/mp4",
                    }
                    student_mime = mime_map.get(ext, "audio/mp3")

            if student_bytes is not None:
                btn_label = (
                    "✅ சரிபார்க்கவும்"
                    if is_tamil
                    else (
                        "✅ Check My Chanting"
                        if is_english
                        else "✅ சரிபார்க்கவும் (Check My Chanting)"
                    )
                )
                if st.button(btn_label, type="primary", use_container_width=True):
                    spinner_msg = (
                        "ஆசிரியரின் குரலுடன் ஒப்பிடுகிறது..."
                        if is_tamil
                        else (
                            "Comparing with teacher's recording..."
                            if is_english
                            else "ஆசிரியரின் குரலுடன் ஒப்பிடுகிறது / Comparing audio..."
                        )
                    )
                    with st.spinner(spinner_msg):
                        with open(ref_audio_path, "rb") as f:
                            teacher_bytes = f.read()

                        if is_tamil:
                            lang_instruction = (
                                "Respond ONLY in simple, respectful, encouraging Tamil "
                                "(addressing her respectfully as 'அம்மா'). "
                                "Write Sanskrit words/syllables in Tamil script inside **bold**."
                            )
                        elif is_english:
                            lang_instruction = (
                                "Respond ONLY in clear, warm, encouraging English. "
                                "Write Sanskrit words/syllables in clean IAST/Roman transliteration inside **bold**."
                            )
                        else:
                            lang_instruction = (
                                "Respond in BOTH Tamil (addressing her respectfully as 'அம்மா') AND English for every field. "
                                "For each item in 'issues_list', provide the Tamil explanation followed by the English explanation "
                                "on the same bullet, keeping the problematic Sanskrit sound in **bold** (both Tamil script and Roman transliteration)."
                            )

                        prompt = f"""Audio 1 is the Guru's reference recording.
                                   Audio 2 is the student's practice recording.
                                   STEP 1 - INTERSECTION CHECK:
                                   First verify if Audio 2 is actually chanting the same Sanskrit mantra/line as Audio 1.
                                   - If Audio 2 is a completely different mantra/line, empty silence, or has no overlap with Audio 1, set 'is_matching_verse' to false, set all scores to 0, and write a polite explanation in 'mismatch_reason' asking to check if the right line was selected or recorded clearly.
                                   - Only if Audio 2 attempts the same words as Audio 1, set 'is_matching_verse' to true and proceed to Step 2.
                                   STEP 2 - EVALUATION & SCORING (0-100):
                                   Compare Audio 2 against Audio 1 strictly for:
                                   1. svara_score: Pitch rises/drops (Udātta, Anudātta, Svarita).
                                   2. matra_score: Vowel length (short vs long Mātrā).
                                   3. pronunciation_score: Consonant clarity (aspirated sounds, retroflex ḷa, visarga).
                                   4. rhythm_score: Speed, flow, and pauses.
                                   5. overall_score: Overall chanting accuracy.
                                   STEP 3 - FEEDBACK LANGUAGE & FORMATTING:
                                   {lang_instruction}
                                   - In 'praise', write 1 encouraging sentence about what was chanted well.
                                   - In 'issues_list', list each specific mistake as a separate string item.
                                   - CRITICAL: In every item of 'issues_list', put the exact problematic Sanskrit word/syllable wrapped in double asterisks so it appears in bold.
                                   """
                        response = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[
                                types.Part.from_bytes(data=teacher_bytes, mime_type="audio/mp3"),
                                types.Part.from_bytes(data=student_bytes, mime_type=student_mime),
                                prompt,
                            ],
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                response_schema=ChantingEvaluation,
                            ),
                        )
                        result = json.loads(response.text)
                        st.divider()

                        if not result["is_matching_verse"]:
                            st.error(
                                "⚠️ பொருந்தாத பதிவு (Audio Mismatch)"
                                if not is_english
                                else "⚠️ Audio Mismatch"
                            )
                            st.write(result["mismatch_reason"])
                        else:
                            overall_title = (
                                f"📊 மொத்த மதிப்பெண்: {result['overall_score']}%"
                                if is_tamil
                                else (
                                    f"📊 Overall Score: {result['overall_score']}%"
                                    if is_english
                                    else f"📊 மொத்த மதிப்பெண் (Overall): {result['overall_score']}%"
                                )
                            )
                            st.subheader(overall_title)
                            st.progress(result["overall_score"] / 100)
                            col1, col2 = st.columns(2)

                            with col1:
                                st.metric(
                                    "🎵 ஸ்வரம் (Svara)"
                                    if is_tamil
                                    else (
                                        "🎵 Pitch (Svara)"
                                        if is_english
                                        else "🎵 ஸ்வரம் / Pitch"
                                    ),
                                    f"{result['svara_score']}%",
                                )
                                st.metric(
                                    "🗣️ உச்சரிப்பு"
                                    if is_tamil
                                    else (
                                        "🗣️ Pronunciation"
                                        if is_english
                                        else "🗣️ உச்சரிப்பு / Pronunciation"
                                    ),
                                    f"{result['pronunciation_score']}%",
                                )

                            with col2:
                                st.metric(
                                    "⏱️ மாத்திரை"
                                    if is_tamil
                                    else (
                                        "⏱️ Vowel Length"
                                        if is_english
                                        else "⏱️ மாத்திரை / Vowel Length"
                                    ),
                                    f"{result['matra_score']}%",
                                )
                                st.metric(
                                    "🌊 தாளம் / வேகம்"
                                    if is_tamil
                                    else (
                                        "🌊 Rhythm & Pauses"
                                        if is_english
                                        else "🌊 தாளம் / Rhythm"
                                    ),
                                    f"{result['rhythm_score']}%",
                                )

                            st.divider()
                            st.success(f"👏 {result['praise']}")

                            if result["issues_list"]:
                                issues_hdr = (
                                    "🔍 திருத்த வேண்டிய இடங்கள்:"
                                    if is_tamil
                                    else (
                                        "🔍 Areas to Improve:"
                                        if is_english
                                        else "🔍 திருத்த வேண்டிய இடங்கள் (Areas to Improve):"
                                    )
                                )
                                st.subheader(issues_hdr)
                                for issue in result["issues_list"]:
                                    st.markdown(f"- {issue}")
                            else:
                                perfect_msg = (
                                    "🌟 மிக அருமை அம்மா! எந்தப் பிழையும் இல்லை."
                                    if is_tamil
                                    else (
                                        "🌟 Excellent chanting! No issues found."
                                        if is_english
                                        else "🌟 மிக அருமை அம்மா! / Excellent chanting! No issues found."
                                    )
                                )
                                st.info(perfect_msg)

# --- TAB 2: ADMIN TAB (SPLIT TEACHER'S LONG AUDIO) ---
with tab_admin:
    st.subheader("Upload Teacher's Long Audio")
    lesson_name = st.text_input("Lesson Name (e.g., 01_Rudram_Anuvakam_1)")
    uploaded_file = st.file_uploader(
        "Upload WhatsApp Audio (.ogg, .m4a, .mp3, .wav)",
        type=["ogg", "m4a", "mp3", "wav"],
    )
    min_silence = st.slider(
        "Pause duration between lines (ms)", 800, 3000, 1500, step=100
    )

    if uploaded_file and lesson_name and st.button("Split & Save Lesson"):
        with st.spinner("Splitting audio into lines..."):
            save_folder = os.path.join(LESSONS_DIR, lesson_name)
            os.makedirs(save_folder, exist_ok=True)
            audio = AudioSegment.from_file(uploaded_file)
            chunks = split_on_silence(
                audio,
                min_silence_len=min_silence,
                silence_thresh=audio.dBFS - 14,
                keep_silence=400,
            )
            count = 0
            for chunk in chunks:
                if len(chunk) > 2000:  # Ignore clips shorter than 2 seconds
                    count += 1
                    chunk.export(
                        os.path.join(save_folder, f"Line_{count:02d}.mp3"),
                        format="mp3",
                    )
            st.success(
                f"Done! Created {count} practice clips in '{lesson_name}'."
            )

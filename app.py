"""Streamlit interface for the YouTube RAG chatbot."""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.youtube_rag.generation import answer_question
from src.youtube_rag.utils.youtube import extract_video_id

st.set_page_config(page_title="YouTube RAG Chatbot", page_icon="🎥", layout="centered")
st.title("🎥 YouTube RAG Chatbot")
st.caption("Ask questions grounded in a video's English captions and jump to the relevant moments.")

with st.form("video_question_form"):
    video_url = st.text_input("YouTube video link", placeholder="https://www.youtube.com/watch?v=...")
    question = st.text_area("Your question", placeholder="What are the main ideas?", height=120)
    submitted = st.form_submit_button("Ask the video", type="primary", use_container_width=True)

if submitted:
    video_id = extract_video_id(video_url)
    if not video_id:
        st.error("Enter a valid YouTube URL or 11-character video ID.")
    elif not question.strip():
        st.error("Enter a question about the video.")
    else:
        with st.spinner("Loading captions, checking the index, and finding an answer..."):
            try:
                answer, sources = answer_question(video_id, question.strip())
            except Exception as error:
                st.error(f"Unable to answer this question: {error}")
            else:
                st.subheader("Answer")
                st.markdown(answer)
                if sources:
                    st.subheader("Relevant moments")
                    st.markdown("  \n".join(f"- {source}" for source in dict.fromkeys(sources)))

st.divider()
st.caption("Answers use only retrieved transcript context. The video must have accessible English captions.")

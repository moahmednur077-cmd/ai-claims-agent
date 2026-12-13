import streamlit as st

st.title("AI Claims Agent")
file = st.file_uploader("Upload patient file", type=["pdf", "png", "jpg", "txt"])
if file:
    st.success(f"Uploaded: {file.name}")
    
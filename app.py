import os, json
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from policy import check

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

PROMPT = """Read this patient file and return one JSON object with:
age, gender, diagnosis, procedure, lab_tests, medicines,
icd10_code (only if written in the file), admission_date and discharge_date (YYYY-MM-DD),
total_amount_pkr (number), emergency (true/false), pre_approval_number,
doctor_justification (reason for a long stay),
excluded_treatment (true for cosmetic, non-accident dental, infertility,
experimental, or OPD without admission),
category: one of appendectomy, cholecystectomy, normal_delivery, c_section,
angiography, angioplasty, knee_hip_replacement, pneumonia, dka, dialysis, other,
documents_present: only documents actually included, from: discharge_summary,
itemized_bill (items listed separately), ultrasound, ct_scan, operative_note,
antenatal_record, ecg, cardiologist_note, cath_lab_report, xray, orthopedic_note,
implant_invoice, chest_xray, cbc_report, blood_sugar, abg,
nephrologist_prescription, renal_function_tests, emergency_note.
A test name alone is not a report. Use null if missing. Do not guess."""

st.title("AI Claims Agent")
file = st.file_uploader("Upload patient file", type=["pdf", "png", "jpg", "jpeg", "txt"])

if file and st.button("Read file"):
    with st.spinner("Reading..."):
        part = types.Part.from_bytes(data=file.getvalue(), mime_type=file.type)
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=[part, PROMPT],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        data = json.loads(response.text)
        st.json(data)
        problems = check(data)
        if problems:
            st.error("Not ready ❌")
            for p in problems:
                st.write("- " + p)
        else:
            st.success("Ready to submit ✅")
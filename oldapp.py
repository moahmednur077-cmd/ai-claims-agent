import os, json, html
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from policy import check
from dashboard import show
from mask import mask

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

PROMPT = """Read this patient file and return one JSON object with:
diagnosis_matches_procedure (true, or false if the diagnosis does not justify the procedure),
patient_name, age, gender, diagnosis, procedure, lab_tests, medicines,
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
nephrologist_prescription, renal_function_tests, emergency_note,
icd_suggestions: up to 3 billable ICD-10-CM codes for the diagnosis, best first,
each with code, confidence (0-100) and evidence (exact words copied from the file).
A test name alone is not a report. Use null if missing. Do not guess patient facts."""

@st.cache_data
def load_codes():
    codes = {}
    with open("icd10cm_codes_2027.txt", encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.split(maxsplit=1)
            if len(parts) == 2:
                codes[parts[0]] = parts[1].strip()
    return codes

def clean(code):
    return str(code or "").replace(".", "").upper()

st.title("AI Claims Agent")
file = st.file_uploader("Upload patient file", type=["pdf", "png", "jpg", "jpeg", "txt"])

if file and st.button("Read file"):
    with st.spinner("Reading..."):
        part = types.Part.from_bytes(data=file.getvalue(), mime_type=file.type)
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[part, PROMPT],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        st.session_state["data"] = json.loads(response.text)
        st.session_state["file_id"] = file.file_id

if file and st.session_state.get("file_id") == file.file_id:
    data = dict(st.session_state["data"])
    name = data.pop("patient_name", None) or ""
    st.json(data, expanded=False)
    codes = load_codes()

    if data.get("icd10_code") and clean(data["icd10_code"]) not in codes:
        st.warning(f"Code {data['icd10_code']} in the file is not valid")
        data["icd10_code"] = None

    st.subheader("ICD-10 suggestion")
    best = next((s for s in data.get("icd_suggestions") or []
                 if clean(s.get("code")) in codes), None)
    if best:
        code = clean(best["code"])
        shown = code[:3] + ("." + code[3:] if len(code) > 3 else "")
        st.write(f"**{shown}**: {codes[code]}")
        st.write(f"AI confidence: {best.get('confidence')}%")
        quote = mask(str(best.get("evidence") or ""), name)
        if file.type == "text/plain" and quote:
            raw = file.getvalue().decode("utf-8", errors="ignore")
            text = html.escape(mask(raw, name))
            q = html.escape(quote)
            text = text.replace(q, f"<mark>{q}</mark>")
            st.html(f"<pre style='white-space:pre-wrap'>{text}</pre>")
        else:
            st.info(f"Evidence: {quote}")
        if st.checkbox("Staff: I approve this code", key=file.file_id):
            data["icd10_code"] = shown
    else:
        st.warning("No valid code found. Please code it manually.")

    problems = check(data)
    if problems:
        st.error("Not ready ❌")
        for p in problems:
            st.write("- " + p)
    else:
        st.success("Ready to submit ✅")

    st.subheader("Rejection risk")
    risk = "High 🔴" if len(problems) > 1 else "Medium 🟡" if problems else "Low 🟢"
    st.write(f"**{risk}**")
    if problems:
        st.write(f"Likely rejection reason: {problems[0]}")

    st.subheader("Appeal writer")
    reason = st.text_area("Paste the rejection reason")
    if st.button("Write appeal") and reason:
        with st.spinner("Writing..."):
            part = types.Part.from_bytes(data=file.getvalue(), mime_type=file.type)
            prompt = f"""Write a short, professional insurance appeal letter.
Rejection reason: {reason}
Use only facts in the attached file. Name the document and quote the lines
you rely on. If evidence is missing, say which document must be attached.
Do not invent anything. Write [PATIENT] instead of the patient's name."""
            answer = client.models.generate_content(
                model="gemini-3.5-flash-lite", contents=[part, prompt])
            st.session_state["letter"] = (file.file_id, mask(answer.text, name))

    saved = st.session_state.get("letter")
    if saved and saved[0] == file.file_id:
        letter = st.text_area("Edit the letter", saved[1], height=350)
        if st.checkbox("Staff: I approve this letter", key="ok_" + file.file_id):
            st.download_button("Download letter", letter, "appeal.txt")

    show(data, problems, file.file_id)

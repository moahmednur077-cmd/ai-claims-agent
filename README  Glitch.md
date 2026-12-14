<h1 align="center">🩺 AI Claims Agent</h1>

<p align="center">
<img src="https://img.shields.io/badge/The%20Infinity%20Hack-'26%20Health%20Track-0f766e?style=for-the-badge" alt="Infinity Hack 26 Health Track">
<a href="https://ai-claims-agent.streamlit.app"><img src="https://img.shields.io/badge/Live%20App-Streamlit-f59e0b?style=for-the-badge" alt="Live app"></a>
</p>
<p align="center">
<img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
<img src="https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
<img src="https://img.shields.io/badge/Gemini%20AI-7c3aed" alt="Gemini AI">
<img src="https://img.shields.io/badge/CDC%20ICD--10--CM-FY2027-14b8a6" alt="CDC ICD-10-CM FY2027">
</p>

<p align="center"><em>“AI reads. Rules decide. Staff approve.”</em></p>

Hospitals lose money when insurance claims are rejected for missing papers. AI Claims Agent checks a patient file **before** the claim is submitted, tells staff exactly what is missing, and writes an evidence-based appeal letter if the claim is rejected.

**Live app:** https://ai-claims-agent.streamlit.app

> ⚠️ **Data & privacy notice:** only fake or public anonymized data is used. No real patient records are processed or stored.

---

## ✅ What it does

| Level | Core capability | How it works |
|---|---|---|
| 1 | Extraction and policy check | Upload a patient file (PDF, scanned image or text). The AI extracts age, gender, diagnosis, procedure, dates, bill total, lab tests, medicines and which documents are present. Plain Python rules check it against the Sample Panel Policy and show **Ready to submit** or **Not ready** with the reason for each problem. |
| 2 | ICD-10 and rejection risk | Suggests an ICD-10 code with a confidence score and highlights the supporting text. Every suggested code is checked against the official CDC ICD-10-CM FY2027 list. Runs consistency checks (diagnosis vs procedure, stay length, pre-approval) and gives a Low / Medium / High rejection-risk score with the likely rejection reason. |
| 3 | Appeals and governance | Appeal letter writer (cites the patient file), claims dashboard with money at risk (PKR), bilingual Urdu/English patient status message, name and ID masking, audit log, and mandatory staff approval before anything is saved. |

## 🧩 System architecture

```
Patient file (PDF / image / text)
        │
        ▼
Gemini AI reads the file  ──►  structured JSON
        │
        ├──►  Python policy rules    ──►  problems list
        ├──►  ICD-10 suggestion      ──►  checked against the CDC list
        └──►  Rejection risk score   ──►  Low / Medium / High
        │
        ▼
Checklist  ──►  Staff approve  ──►  Dashboard + audit log
        │
        └──►  If rejected: appeal writer  ──►  staff approve  ──►  download letter
```

## 📋 Policy checks (`policy.py`)

- **Required documents:** discharge summary, itemized bill, ICD-10 code, admission and discharge dates
- **Procedure-specific documents:** for example an operative note for appendectomy
- **Stay limits:** maximum stay per procedure, unless a doctor justifies it
- **Financial caps:** maximum amount per procedure and the PKR 1,000,000 annual limit
- **Approvals:** pre-approval number for planned surgery, emergency note for emergencies
- **Excluded treatments:** cosmetic, dental, infertility, experimental, OPD
- **Timeliness:** submission within 15 days of discharge
- **Clinical match:** flags a diagnosis that does not match the procedure

**Risk score rule:** 0 problems = Low · 1 problem = Medium · 2 or more = High

## 🔒 Privacy and safety guardrails

- **Automatic PII masking:** names and ID numbers (such as CNIC and phone numbers) are masked on screen and in saved logs.
- **Human in the loop:** the AI never decides alone. Staff must approve the ICD-10 code, the appeal letter and the claim.
- **Verified codes only:** every ICD-10 code the AI suggests must exist in the official CDC list.
- **Audit trail:** the audit log records who approved what, with the AI's suggested codes and the problems found.
- **Data handling:** the patient file is still sent to the AI provider, so use only fake or public data.

## ⚠️ Known limitations

- **Single-claim scope:** the annual limit is checked against one claim, not a patient's earlier claims.
- **Heuristic scoring:** the risk score is a simple rule based on the number of problems.
- **Save trigger:** the audit log is written when staff save a claim.
- **Human review:** extraction depends on the AI model, so staff should review results before submitting.

## 📁 Project files

| File | Purpose |
|---|---|
| `app.py` | Streamlit interface and AI calls |
| `policy.py` | Policy rules (plain Python, no AI) |
| `mask.py` | Hides patient names and ID numbers |
| `dashboard.py` | Staff approval, claims dashboard, audit log, patient message |
| `icd10cm_codes_2027.txt` | Official CDC ICD-10-CM code list |
| `requirements.txt` | Python libraries |

## 🚀 Quick setup

You need Python 3.10 or newer and a free Gemini API key from [aistudio.google.com](https://aistudio.google.com).

```bash
git clone https://github.com/moahmednur077-cmd/ai-claims-agent
cd ai-claims-agent
python -m venv venv
# Windows:      venv\Scripts\activate
# Mac / Linux:  source venv/bin/activate
pip install -r requirements.txt
```

Create a file named `.env` in the project folder (never commit it):

```
GEMINI_API_KEY=your_key_here
```

Run the app:

```bash
python -m streamlit run app.py
```

Open http://localhost:8501, upload a patient file and click **Read file**.

**On Streamlit Cloud:** add `GEMINI_API_KEY = "your_key"` under Settings → Secrets. If the app reports that a model is not found, change the model name in `app.py` to a current Gemini model.

## 👥 Team

| Member | GitHub | Role |
|---|---|---|
| Khadejah Sajid | [@Khadejah7](https://github.com/Khadejah7) | Team Lead · AI extraction pipeline, ICD-10 verification, Streamlit UI and deployment |
| Mohammed Ahmed Noor | [@moahmednur077-cmd](https://github.com/moahmednur077-cmd) | Co-Developer · Policy rules engine, PII masking, claims dashboard, test data and pitch deck |

## 📚 Data sources

- MTSamples medical transcriptions (public, anonymized)
- ICD-10-CM FY2027 code list (CDC / CMS)
- Sample Panel Policy from the hackathon problem statement

---

*For informational purposes only. For medical advice or diagnosis, consult a professional. AI responses may include mistakes.*

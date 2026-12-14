import os, json, html
from datetime import date, datetime, timedelta

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

from policy import check
from dashboard import show
from mask import mask

try:  # used only to draw the document checklist and the limit meters
    from policy import RULES
except ImportError:
    RULES = {}

load_dotenv()

st.set_page_config(page_title="AI Claims Agent", page_icon="🩺", layout="wide")

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# If one model hits a rate limit or is retired, add a second name here as a backup.
MODELS = ["gemini-3.5-flash-lite"]

PROMPT = """Read this patient file and return one JSON object with:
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
diagnosis_matches_procedure (true, or false if the diagnosis does not justify the procedure),
A test name alone is not a report. Use null if missing. Do not guess patient facts."""


def sample_text():
    out = date.today() - timedelta(days=2)
    adm = out - timedelta(days=4)
    f = lambda d: d.strftime("%d %B %Y")
    return f"""DISCHARGE SUMMARY (FAKE DATA)
Patient: Test Patient
CNIC: 12345-1234567-1
Age: 25 Gender: Male
Admission type: Emergency
Admission date: {f(adm)}
Discharge date: {f(out)}
Diagnosis: Acute appendicitis
Procedure: Appendectomy
Lab tests: CBC
Medicines: Ceftriaxone, Paracetamol
Total bill: PKR 190,000
"""


# ---------------------------------------------------------------- look & feel
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=Source+Sans+3:wght@400;500;600&display=swap');
:root{
  --ink:#12263a; --paper:#f4f7f6; --card:#ffffff; --line:#d8e2e0;
  --teal:#0f766e; --teal-soft:#d9f0ec; --red:#b42318; --red-soft:#fde8e6;
  --green:#1a7f4b; --green-soft:#dcf5e7; --amber:#b7791f; --amber-soft:#fdf0d5;
  --muted:#5b6b7a;
}
html, body, [class*="css"], .stApp {font-family:'Source Sans 3',system-ui,sans-serif;}
.stApp {background:var(--paper);}
.block-container {padding-top:1.4rem; max-width:1200px;}
h1,h2,h3,h4 {font-family:'Bricolage Grotesque',system-ui,sans-serif !important; color:var(--ink);}
.stApp p, .stApp li, .stApp label, .stApp span {color:var(--ink);}
[data-testid="stSidebar"] {background:var(--ink);}
[data-testid="stSidebar"] * {color:#e6f0ee !important;}
header[data-testid="stHeader"] {background:transparent;}

.hero{background:linear-gradient(120deg,#0b1f2e 0%,#12263a 45%,#0f766e 120%);
  border-radius:22px; padding:34px 38px; margin-bottom:18px; position:relative; overflow:hidden;}
.hero:after{content:"+"; position:absolute; right:34px; top:-30px; font-size:230px; font-weight:800;
  font-family:'Bricolage Grotesque',sans-serif; color:rgba(255,255,255,.07); line-height:1;}
.hero h1{font-size:2.6rem; margin:0 0 6px 0; letter-spacing:-.02em;}
.hero h1, .hero h1 *{color:#ffffff !important; -webkit-text-fill-color:#ffffff !important;}
.hero .tag{color:#9fe0d6 !important; font-size:1.15rem; margin:0 0 16px 0; font-weight:500;}
.hero .chip{display:inline-block; background:rgba(255,255,255,.12); color:#fff !important;
  border:1px solid rgba(255,255,255,.25); border-radius:999px; padding:4px 14px; margin:0 8px 6px 0; font-size:.88rem;}

.steps{display:flex; gap:10px; margin:6px 0 18px 0; flex-wrap:wrap;}
.step{flex:1; min-width:150px; background:var(--card); border:1.5px solid var(--line); border-radius:14px;
  padding:10px 14px; display:flex; align-items:center; gap:10px; color:var(--muted);}
.step b{display:inline-flex; width:28px; height:28px; border-radius:50%; align-items:center; justify-content:center;
  background:var(--line); color:var(--ink); font-size:.9rem;}
.step.done{border-color:var(--teal); color:var(--ink);}
.step.done b{background:var(--teal); color:#fff;}
.step.active{border-color:var(--ink); color:var(--ink); box-shadow:0 0 0 3px var(--teal-soft);}
.step.active b{background:var(--ink); color:#fff;}

.panel{background:var(--card); border:1.5px solid var(--line); border-radius:16px; padding:18px 20px; margin-bottom:14px;}
.panel h4{margin:0 0 8px 0;}
.muted{color:var(--muted) !important;}

.stamp-wrap{display:flex; align-items:center; gap:22px; background:var(--card); border:1.5px solid var(--line);
  border-radius:18px; padding:18px 24px; margin:6px 0 14px 0; flex-wrap:wrap;}
.stamp{font-family:'Bricolage Grotesque',sans-serif; font-weight:800; font-size:1.7rem; letter-spacing:.04em;
  padding:8px 22px; border:4px solid; border-radius:12px; transform:rotate(-4deg); display:inline-block;
  text-align:center; line-height:1.15; opacity:.93;}
.stamp.ok{color:var(--green) !important; border-color:var(--green); background:var(--green-soft);}
.stamp.bad{color:var(--red) !important; border-color:var(--red); background:var(--red-soft);}
.stamp small{display:block; font-size:.8rem; font-weight:600; letter-spacing:.02em;}
.stamp-text{flex:1; min-width:220px;}
.stamp-text h3{margin:0 0 4px 0;}

.kpis{display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:14px;}
.kpi{background:var(--card); border:1.5px solid var(--line); border-radius:14px; padding:14px 16px;}
.kpi .l{color:var(--muted) !important; font-size:.85rem;}
.kpi .v{font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.55rem; color:var(--ink) !important; margin-top:2px;}
.kpi .s{font-size:.82rem; color:var(--muted) !important;}
.kpi.low{border-left:6px solid var(--green);} .kpi.med{border-left:6px solid var(--amber);} .kpi.high{border-left:6px solid var(--red);}

.riskbar{display:flex; height:12px; border-radius:99px; overflow:hidden; gap:3px; margin:8px 0 6px 0;}
.riskbar span{flex:1; background:var(--line);}
.riskbar span.on-low{background:var(--green);} .riskbar span.on-med{background:var(--amber);} .riskbar span.on-high{background:var(--red);}

.fields{display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:10px;}
.field{background:#f8fbfa; border:1px solid var(--line); border-radius:12px; padding:10px 14px;}
.field .l{color:var(--muted) !important; font-size:.8rem;}
.field .v{font-weight:600; color:var(--ink) !important; font-size:1.02rem; word-break:break-word;}

.chip2{display:inline-block; border-radius:999px; padding:4px 12px; margin:3px 6px 3px 0; font-size:.88rem; font-weight:500;
  background:var(--teal-soft); color:#0b4f4a !important; border:1px solid #b5e0d9;}
.chip2.yes{background:var(--green-soft); color:#12603a !important; border-color:#b3e6c9;}
.chip2.no{background:var(--red-soft); color:#8c1c13 !important; border-color:#f4c1bb;}

.issue{display:flex; gap:12px; align-items:flex-start; background:var(--red-soft); border:1px solid #f4c1bb;
  border-left:6px solid var(--red); border-radius:12px; padding:10px 14px; margin-bottom:8px; color:#6e1610 !important;}
.issue *{color:#6e1610 !important;}
.good{background:var(--green-soft); border:1px solid #b3e6c9; border-left:6px solid var(--green); border-radius:12px;
  padding:12px 16px; color:#12603a !important;}
.good *{color:#12603a !important;}

.meter{margin:10px 0;}
.meter .top{display:flex; justify-content:space-between; font-size:.92rem;}
.meter .bar{height:12px; background:#e6eeec; border-radius:99px; overflow:hidden; margin-top:5px;}
.meter .fill{height:100%; border-radius:99px; background:var(--teal);}
.meter .fill.over{background:var(--red);}

.icdcode{font-family:'Bricolage Grotesque',sans-serif; font-size:2.6rem; font-weight:800; color:var(--teal) !important; line-height:1;}
.doc{background:#fbfdfc; border:1px dashed #9db5b1; border-radius:12px; padding:14px 16px; font-size:.95rem; color:var(--ink);}
.doc mark{background:#ffe27a; padding:1px 3px; border-radius:4px; color:#2a2100;}

div.stButton > button{border-radius:12px; font-weight:600; border:1.5px solid var(--ink);}
div.stButton > button[kind="primary"]{background:var(--teal); border-color:var(--teal); color:#fff;}
div.stButton > button[kind="primary"]:hover{background:#0b5a54; border-color:#0b5a54;}
button[data-baseweb="tab"]{font-family:'Bricolage Grotesque',sans-serif; font-weight:600; font-size:1rem;}
[data-testid="stFileUploader"] section{border:2px dashed var(--teal); background:#effaf8; border-radius:16px;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def esc(x):
    return "—" if x in (None, "", []) else html.escape(str(x))


def money(x):
    try:
        return f"PKR {float(x):,.0f}"
    except (TypeError, ValueError):
        return "—"


def kpi(label, value, sub="", cls=""):
    return (f"<div class='kpi {cls}'><div class='l'>{label}</div>"
            f"<div class='v'>{value}</div><div class='s'>{sub}</div></div>")


def chips(items, cls=""):
    if not items:
        return "<span class='muted'>None found in the file</span>"
    if isinstance(items, str):
        items = [items]
    return "".join(f"<span class='chip2 {cls}'>{esc(i)}</span>" for i in items)


def meter(label, value, limit, fmt):
    if not value or not limit:
        return ""
    pct = min(100, value / limit * 100)
    over = value > limit
    note = "over the limit" if over else "within the limit"
    return (f"<div class='meter'><div class='top'><span><b>{label}</b></span>"
            f"<span>{fmt(value)} of {fmt(limit)} ({note})</span></div>"
            f"<div class='bar'><div class='fill {'over' if over else ''}' style='width:{pct:.0f}%'></div></div></div>")


def stepper(active):
    names = ["Add a file", "AI reads it", "Review the checks", "Staff approve"]
    out = "<div class='steps'>"
    for i, n in enumerate(names, 1):
        cls = "done" if i < active else "active" if i == active else ""
        mark = "✓" if i < active else i
        out += f"<div class='step {cls}'><b>{mark}</b><span>{n}</span></div>"
    return out + "</div>"


def ask_ai(contents, as_json=False):
    cfg = types.GenerateContentConfig(response_mime_type="application/json") if as_json else None
    last = None
    for m in MODELS:
        try:
            return client.models.generate_content(model=m, contents=contents, config=cfg).text
        except Exception as e:  # try the next model, then report the last error
            last = e
    raise last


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


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### How it works")
    st.markdown(
        "1. **AI reads** the patient file\n"
        "2. **Python rules** check the policy\n"
        "3. **CDC list** verifies the ICD-10 code\n"
        "4. **Staff approve** before anything is saved"
    )
    st.markdown("---")
    st.markdown("### Sample Panel Policy")
    st.markdown(
        "- Stay limits per procedure\n"
        "- Amount caps per procedure\n"
        "- PKR 1,000,000 yearly limit\n"
        "- Claim within 15 days of discharge\n"
        "- Pre-approval for planned surgery\n"
        "- Emergency note for emergencies"
    )
    st.markdown("---")
    st.markdown("### Privacy")
    st.caption("Names and ID numbers are hidden on screen and in logs. "
               "The file is still sent to the AI provider, so use fake or public data only.")

# ---------------------------------------------------------------- hero
st.markdown(
    "<div class='hero'><h1>🩺 AI Claims Agent</h1>"
    "<p class='tag'>AI reads. Rules decide. Staff approve.</p>"
    "<span class='chip'>Catch missing papers before submission</span>"
    "<span class='chip'>Verified ICD-10 codes</span>"
    "<span class='chip'>Appeal letters from the file</span>"
    "<span class='chip'>Urdu and English patient updates</span></div>",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- upload
c1, c2 = st.columns([3, 2], gap="large")
with c1:
    uploaded = st.file_uploader("Drop a patient file here (PDF, image or text)",
                                type=["pdf", "png", "jpg", "jpeg", "txt"])
with c2:
    st.markdown("<div class='panel'><h4>No file handy?</h4>"
                "<p class='muted'>Load a fake appendectomy claim with a long stay, a high bill and missing reports.</p></div>",
                unsafe_allow_html=True)
    if st.button("Load the sample claim", use_container_width=True):
        st.session_state["use_sample"] = True

src = None
if uploaded:
    mime = uploaded.type or {"pdf": "application/pdf", "png": "image/png", "txt": "text/plain"}.get(
        uploaded.name.rsplit(".", 1)[-1].lower(), "image/jpeg")
    src = {"bytes": uploaded.getvalue(), "type": mime, "id": uploaded.file_id, "name": uploaded.name}
elif st.session_state.get("use_sample"):
    src = {"bytes": sample_text().encode("utf-8"), "type": "text/plain", "id": "sample01", "name": "sample_claim.txt"}

if not src:
    st.markdown(stepper(1), unsafe_allow_html=True)
    st.info("Add a patient file or load the sample claim to begin.")
    st.stop()

st.markdown(f"<span class='chip2'>📎 {html.escape(src['name'])}</span>", unsafe_allow_html=True)

if st.button("Read file", type="primary"):
    with st.spinner("The AI is reading the file..."):
        try:
            part = types.Part.from_bytes(data=src["bytes"], mime_type=src["type"])
            raw = json.loads(ask_ai([part, PROMPT], as_json=True))
            if isinstance(raw, list):
                raw = raw[0] if raw else {}
            st.session_state["data"] = raw
            st.session_state["file_id"] = src["id"]
        except Exception as e:
            st.error("The AI could not read this file. Check your internet connection and API key, then try again.")
            with st.expander("Technical details"):
                st.code(str(e))

if st.session_state.get("file_id") != src["id"]:
    st.markdown(stepper(2), unsafe_allow_html=True)
    st.info("Click **Read file** to extract the details.")
    st.stop()

# ---------------------------------------------------------------- analysis
data = dict(st.session_state["data"])
name = data.pop("patient_name", None) or ""
codes = load_codes()

if data.get("icd10_code") and clean(data["icd10_code"]) not in codes:
    st.warning(f"Code {data['icd10_code']} in the file is not valid")
    data["icd10_code"] = None

suggestions = [s for s in (data.get("icd_suggestions") or []) if clean(s.get("code")) in codes]
best = suggestions[0] if suggestions else None
shown = ""
if best:
    c = clean(best["code"])
    shown = c[:3] + ("." + c[3:] if len(c) > 3 else "")

icd_key = "icd_ok_" + str(src["id"])
icd_ok = bool(best) and st.session_state.get(icd_key, False)
if icd_ok:
    data["icd10_code"] = shown

problems = check(data)
n = len(problems)
risk = "High" if n > 1 else "Medium" if n == 1 else "Low"
risk_cls = {"High": "high", "Medium": "med", "Low": "low"}[risk]

stay = None
try:
    stay = (date.fromisoformat(data["discharge_date"]) - date.fromisoformat(data["admission_date"])).days
except Exception:
    pass

step_now = 4 if n == 0 or icd_ok else 3
st.markdown(stepper(step_now), unsafe_allow_html=True)

# Status stamp
if n == 0:
    stamp = "<div class='stamp ok'>READY<small>to submit</small></div>"
    headline, sub = "This claim passes every policy check.", "A staff member can now approve and save it."
else:
    stamp = f"<div class='stamp bad'>ON HOLD<small>{n} problem{'s' if n > 1 else ''}</small></div>"
    headline = "This claim is not ready to submit."
    sub = f"Most likely rejection reason: {html.escape(problems[0])}"
st.markdown(f"<div class='stamp-wrap'>{stamp}<div class='stamp-text'><h3>{headline}</h3>"
            f"<span class='muted'>{sub}</span></div></div>", unsafe_allow_html=True)

# KPI row
filled = {"Low": 1, "Medium": 2, "High": 3}[risk]
bar = "".join(f"<span class='{'on-' + risk_cls if i < filled else ''}'></span>" for i in range(3))
kpis = (
    kpi("Rejection risk", risk, f"<div class='riskbar'>{bar}</div>", risk_cls)
    + kpi("Problems found", str(n), "from the policy rules")
    + kpi("Length of stay", f"{stay} days" if stay is not None else "—", esc(data.get("procedure")))
    + kpi("Bill total", money(data.get("total_amount_pkr")), "as read from the file")
    + kpi("ICD-10 code", shown if icd_ok else (data.get("icd10_code") or "Pending"),
          "approved by staff" if icd_ok else "needs staff approval")
)
st.markdown(f"<div class='kpis'>{kpis}</div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["📄 Extracted details", "🧬 ICD-10 code", "✅ Policy checklist", "✍️ Appeal letter", "🗂️ Approve and dashboard"])

# ---- Tab 1: extracted details
with tab1:
    emergency = data.get("emergency")
    fields = [
        ("Patient", "[HIDDEN]" if name else "—"),
        ("Age", data.get("age")), ("Gender", data.get("gender")),
        ("Diagnosis", data.get("diagnosis")), ("Procedure", data.get("procedure")),
        ("Admitted", data.get("admission_date")), ("Discharged", data.get("discharge_date")),
        ("Admission type", "Emergency" if emergency else "Planned" if emergency is False else None),
        ("Pre-approval number", data.get("pre_approval_number")),
        ("Policy category", data.get("category")),
    ]
    grid = "".join(f"<div class='field'><div class='l'>{l}</div><div class='v'>{esc(v)}</div></div>" for l, v in fields)
    st.markdown(f"<div class='panel'><h4>Patient file summary</h4><div class='fields'>{grid}</div></div>",
                unsafe_allow_html=True)
    st.markdown(
        f"<div class='panel'><h4>Lab tests</h4>{chips(data.get('lab_tests'))}"
        f"<h4 style='margin-top:14px'>Medicines</h4>{chips(data.get('medicines'))}"
        f"<h4 style='margin-top:14px'>Documents found in the file</h4>{chips(data.get('documents_present'), 'yes')}</div>",
        unsafe_allow_html=True)
    with st.expander("See the raw AI output (JSON)"):
        st.json(data, expanded=False)

# ---- Tab 2: ICD-10
with tab2:
    if best:
        try:
            conf = max(0, min(100, float(best.get("confidence"))))
        except (TypeError, ValueError):
            conf = 0
        left, right = st.columns([1, 2], gap="large")
        with left:
            st.markdown(
                f"<div class='panel'><div class='muted'>Suggested code</div><div class='icdcode'>{shown}</div>"
                f"<p style='margin:8px 0 12px 0'><b>{html.escape(codes[clean(best['code'])])}</b></p>"
                f"<div class='meter'><div class='top'><span>AI confidence</span><span>{conf:.0f}%</span></div>"
                f"<div class='bar'><div class='fill' style='width:{conf:.0f}%'></div></div></div>"
                f"<span class='chip2 yes'>Found in the CDC FY2027 list</span></div>",
                unsafe_allow_html=True)
            if len(suggestions) > 1:
                alt = "".join(
                    f"<div style='margin:4px 0'><b>{html.escape(str(s['code']))}</b> "
                    f"<span class='muted'>{html.escape(codes[clean(s['code'])][:60])}</span></div>"
                    for s in suggestions[1:])
                st.markdown(f"<div class='panel'><h4>Other options</h4>{alt}</div>", unsafe_allow_html=True)
        with right:
            quote = mask(str(best.get("evidence") or ""), name)
            st.markdown("**Supporting text from the file**")
            if src["type"] == "text/plain" and quote:
                raw_text = src["bytes"].decode("utf-8", errors="ignore")
                text = html.escape(mask(raw_text, name))
                q = html.escape(quote)
                text = text.replace(q, f"<mark>{q}</mark>")
                st.markdown(f"<div class='doc'><pre style='white-space:pre-wrap;margin:0;font-family:inherit'>{text}</pre></div>",
                            unsafe_allow_html=True)
            else:
                st.markdown(f"<div class='doc'>“<mark>{html.escape(quote)}</mark>”</div>", unsafe_allow_html=True)
        st.checkbox("Staff: I approve this code", key=icd_key)
        if icd_ok:
            st.success("Code approved. The policy checklist is updated.")
    else:
        st.warning("No valid code found. Please code it manually.")

# ---- Tab 3: policy checklist
with tab3:
    if problems:
        st.markdown("#### What needs fixing")
        for p in problems:
            st.markdown(f"<div class='issue'><span>❌</span><span>{html.escape(p)}</span></div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='good'><b>✅ Every check passed.</b> The claim can go to staff approval.</div>",
                    unsafe_allow_html=True)

    cat = data.get("category")
    rule = RULES.get(cat) if isinstance(RULES, dict) else None
    docs = data.get("documents_present") or []
    if rule:
        try:
            max_days, max_pkr, extra = rule
            need = ["discharge_summary", "itemized_bill"] + list(extra)
            tags = ""
            for d in need:
                ok = any(o in docs for o in d.split("/"))
                tags += f"<span class='chip2 {'yes' if ok else 'no'}'>{'✓' if ok else '✗'} {html.escape(d.replace('_', ' '))}</span>"
            m = ""
            if stay is not None and max_days:
                m += meter("Length of stay", stay, max_days, lambda v: f"{v:g} days")
            m += meter("Bill amount", data.get("total_amount_pkr"), max_pkr, lambda v: f"PKR {v:,.0f}")
            st.markdown(f"<div class='panel'><h4>Required documents</h4>{tags}</div>", unsafe_allow_html=True)
            if m:
                st.markdown(f"<div class='panel'><h4>Limits for {html.escape(str(cat).replace('_', ' '))}</h4>{m}</div>",
                            unsafe_allow_html=True)
        except Exception:
            pass

# ---- Tab 4: appeal writer
with tab4:
    st.markdown("Paste the insurer's rejection reason. The AI writes a letter that only uses facts from this file.")
    reason_key = "reason_" + str(src["id"])
    if problems and st.button("Use the top problem as the reason"):
        st.session_state[reason_key] = problems[0]
    reason = st.text_area("Rejection reason", key=reason_key, height=90)
    if st.button("Write appeal", type="primary") and reason:
        with st.spinner("Writing the letter..."):
            try:
                part = types.Part.from_bytes(data=src["bytes"], mime_type=src["type"])
                prompt = f"""Write a short, professional insurance appeal letter.
Rejection reason: {reason}
Use only facts in the attached file. Name the document and quote the lines
you rely on. If evidence is missing, say which document must be attached.
Do not invent anything. Write [PATIENT] instead of the patient's name."""
                st.session_state["letter"] = (src["id"], mask(ask_ai([part, prompt]), name))
            except Exception as e:
                st.error("The letter could not be written. Check your connection and try again.")
                with st.expander("Technical details"):
                    st.code(str(e))
    saved = st.session_state.get("letter")
    if saved and saved[0] == src["id"]:
        letter = st.text_area("Edit the letter", saved[1], height=360)
        if st.checkbox("Staff: I approve this letter", key="ok_" + str(src["id"])):
            st.download_button("Download letter", letter, "appeal.txt", type="primary")
        else:
            st.caption("Tick the approval box to unlock the download.")

# ---- Tab 5: approval and dashboard
with tab5:
    show(data, problems, src["id"])

st.markdown("<p class='muted' style='text-align:center;margin-top:28px'>Built for The Infinity Hack '26 Health Track. "
            "Fake or public data only. Staff make the final decision.</p>", unsafe_allow_html=True)

from datetime import date

# name: (max days, max PKR, extra documents)
RULES = {
    "appendectomy": (3, 180000, ["ultrasound/ct_scan", "operative_note"]),
    "cholecystectomy": (3, 220000, ["ultrasound", "operative_note"]),
    "normal_delivery": (2, 80000, ["antenatal_record"]),
    "c_section": (4, 160000, ["antenatal_record", "operative_note"]),
    "angiography": (2, 150000, ["ecg", "cardiologist_note", "cath_lab_report"]),
    "angioplasty": (4, 500000, ["ecg", "cardiologist_note", "cath_lab_report"]),
    "knee_hip_replacement": (5, 600000, ["xray", "orthopedic_note", "implant_invoice"]),
    "pneumonia": (5, 120000, ["chest_xray", "cbc_report"]),
    "dka": (5, 150000, ["blood_sugar/abg"]),
    "dialysis": (0, 8000, ["nephrologist_prescription", "renal_function_tests"]),
}
SURGERY = ["appendectomy", "cholecystectomy", "c_section",
           "knee_hip_replacement", "angioplasty"]

def check(d):
    category = d.get("category")
    if category not in RULES:
        return ["Procedure is not in the covered list: check manually"]
    max_days, max_pkr, extra = RULES[category]
    docs = d.get("documents_present") or []
    problems = []

    for need in ["discharge_summary", "itemized_bill"] + extra:
        if not any(option in docs for option in need.split("/")):
            problems.append(f"Missing document: {need}")

    if not d.get("icd10_code"):
        problems.append("Missing ICD-10 code")

    start, end = d.get("admission_date"), d.get("discharge_date")
    if start and end:
        start, end = date.fromisoformat(start), date.fromisoformat(end)
        stay = (end - start).days
        if stay > max_days and not d.get("doctor_justification"):
            problems.append(f"Stay of {stay} days is over the {max_days}-day limit")
        if (date.today() - end).days > 15:
            problems.append("Late: more than 15 days after discharge")
    else:
        problems.append("Missing admission or discharge date")

    amount = d.get("total_amount_pkr")
    if amount and amount > max_pkr:
        problems.append(f"PKR {amount:,} is over the PKR {max_pkr:,} limit")
    if amount and amount > 1000000:
        problems.append("Over the PKR 1,000,000 annual limit")

    if d.get("emergency"):
        if "emergency_note" not in docs:
            problems.append("Missing emergency note")
    elif category in SURGERY and not d.get("pre_approval_number"):
        problems.append("Planned surgery without pre-approval number")

    if d.get("excluded_treatment"):
        problems.append("Treatment is excluded by the policy")
    if d.get("diagnosis_matches_procedure") is False:
        problems.append("Diagnosis does not match the procedure")
    return problems
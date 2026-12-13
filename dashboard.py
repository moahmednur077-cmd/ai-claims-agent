import os
from datetime import datetime
import pandas as pd
import streamlit as st

def add_row(path, row):
    pd.DataFrame([row]).to_csv(path, mode="a", index=False,
                               header=not os.path.exists(path))

def show(data, problems, file_id):
    claim = "CLM-" + str(file_id)[:6].upper()  # no patient name stored
    status = "On hold" if problems else "Submitted"

    st.subheader("Staff approval")
    staff = st.text_input("Staff name")
    if st.button("Approve and save claim") and staff:
        now = datetime.now().strftime("%d-%m-%Y %H:%M")
        risk = "High" if len(problems) > 1 else "Medium" if problems else "Low"
        add_row("claims.csv", {"claim": claim, "status": status, "risk": risk,
                               "amount_pkr": data.get("total_amount_pkr") or 0})
        add_row("audit_log.csv", {"time": now, "claim": claim, "staff": staff,
                                  "ai_category": data.get("category"),
                                  "ai_codes": str(data.get("icd_suggestions")),
                                  "approved_code": data.get("icd10_code"),
                                  "problems": "; ".join(problems),
                                  "action": status})
        if problems:
            st.info("Aap ka claim abhi ruka hua hai. / Your claim is on hold.")
        else:
            st.info("Aap ka claim submit ho gaya hai. / Your claim is submitted.")

    if os.path.exists("claims.csv"):
        st.subheader("Claims dashboard")
        claims = pd.read_csv("claims.csv").drop_duplicates("claim", keep="last")
        at_risk = claims.loc[claims["risk"] != "Low", "amount_pkr"].sum()
        st.metric("Money at risk", f"PKR {at_risk:,.0f}")
        st.dataframe(claims, hide_index=True)
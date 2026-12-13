import re

LABELS = r"(?im)^((?:patient name|patient|name|mr no|mrn|patient id)\s*[:#]\s*)(.*?)(?=\s{2,}|$)"
NUMBERS = [r"\d{5}-?\d{7}-?\d", r"(\+92|0)3\d{2}[- ]?\d{7}"]  # CNIC, phone

def mask(text, name=""):
    text = re.sub(LABELS, r"\1[HIDDEN]", text)
    for pattern in NUMBERS:
        text = re.sub(pattern, "[HIDDEN]", text)
    if name:
        text = text.replace(name, "[HIDDEN]")
    return text
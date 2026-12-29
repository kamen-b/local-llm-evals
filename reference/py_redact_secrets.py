import re
def redact(text):
    text = re.sub(r"(?i)\b(password|passwd|token|api_key)=[^\s&]*", lambda m: m.group(1) + "=[REDACTED]", text)
    text = re.sub(r"(Authorization: Bearer )\S+", r"\1[REDACTED]", text)
    text = re.sub(r"\bAKIA[A-Z0-9]{16}\b", "[REDACTED]", text)
    return text

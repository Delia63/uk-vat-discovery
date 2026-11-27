import re

def check_vat_math(vat_text):
    digits = ""
    for c in vat_text:
        if c.isdigit():
            digits = digits + c

    if len(digits) != 9 or digits == "000000000":
        return False

    weights = [8, 7, 6, 5, 4, 3, 2]
    total = 0

    for i in range(7):
        total += int(digits[i]) * weights[i]

    last_two = int(digits[7:9])
    total += last_two

    if total % 97 == 0 or (total + 55) % 97 == 0:
        return True

    return False

def find_vats_in_text(text):
    if not text:
        return []

    matches = re.findall(r"(?:GB|V\.?A\.?T\.?)[^0-9]{0,35}((?:\d[\s\-]?){8}\d)\b", text, re.IGNORECASE)

    valid_vats = []
    for m in matches:
        clean = m.replace(" ", "").replace("-", "")
        if check_vat_math(clean) and clean not in valid_vats:
            valid_vats.append(clean)

    return valid_vats
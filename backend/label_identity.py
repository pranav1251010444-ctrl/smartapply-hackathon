"""Read labelled personal details from financial and identity documents."""
from collections import defaultdict
import re


def read_label(text, pattern):
    """Bound values to a row/column and reject conflicting repeated labels."""
    from document_fields import labelled
    # OCR commonly merges adjacent columns using a pipe or tab.
    rows = re.split(r"[\r\n|\t]+", text)
    values = []
    for i, row in enumerate(rows):
        if not re.match(r"^\s*(?:" + pattern + r")(?:\s|[:：]|$)", row, re.I):
            continue
        value = labelled('\n'.join(rows[i:i+2]), '(?:' + pattern + ')')
        if value:
            values.append(re.sub(r'\s+', ' ', value).strip())
    unique = {v.casefold(): v for v in values}
    return next(iter(unique.values())) if len(unique) == 1 else None


PAN_NUMBER = re.compile(r"[A-Z]{5}\d{4}[A-Z]")
PASSPORT_NUMBER = re.compile(r"[A-PR-WYZ]\d{7}")
COMMON = {
    "dob": r"(?:date\s+of\s+birth|d\.?\s*o\.?\s*b\.?|जन्म\s*(?:तिथि|तारीख))(?:\s*\(\s*dd\s*[-/]\s*mm\s*[-/]\s*yyyy\s*\))?",
    "father_name": r"father(?:['’]?s)?\s+name|name\s+of\s+(?:the\s+)?father|पिता\s*का\s*नाम",
    "other": r"date\s+of\s+(?:issue|expiry|incorporation|verification)|file\s+(?:number|no\.?)|issued\s+(?:on|by)|download(?:ed)?\s+(?:on|date)|digitally\s+signed(?:\s+by)?|place\s+of\s+(?:birth|issue)|nationality|signature",
}
PAN_LABELS = {
    "birth_or_incorporation": r"date\s+of\s+birth\s*/\s*(?:date\s+of\s+)?incorporation",
    "name": r"name\s+(?:as\s+(?:per|on|in)|on)\s+pan(?:\s+card)?|name\s+of\s+(?:the\s+)?(?:pan\s+(?:card\s+)?holder|assessee)|(?:pan|card)\s+holder(?:['’]s)?\s+name|full\s+name|name|नाम",
    "doc_number": r"permanent\s+account\s+number(?:\s*\(pan\))?|pan(?:\s+(?:number|no\.?))?",
}
PASSPORT_LABELS = {
    "given": r"given\s*names?(?:\s*\(s\))?",
    "surname": r"surname",
    "name": r"name\s+as\s+(?:per|printed\s+on)\s+passport|name\s+of\s+(?:the\s+)?(?:passport\s+)?holder|passport\s+holder(?:['’]s)?\s+name|full\s+name|name",
    "doc_number": r"passport\s*(?:number|no\.?)",
}


def _headings(labels):
    patterns = {**labels, **COMMON}
    # Match "Name of Father" before the generic "Name" label.
    patterns["name"] = patterns.pop("name")
    return re.compile(r"^(?:" + "|".join(f"(?P<{key}>{pattern})" for key, pattern in patterns.items())
                      + r")(?=$|[\s:：–-])\s*[:：–-]?\s*", re.I)


PAN_HEADINGS = _headings(PAN_LABELS)
PASSPORT_HEADINGS = _headings(PASSPORT_LABELS)
FOOTER = re.compile(r"\b(?:digilocker|verification|downloaded|digitally|signature|government|department|"
                    r"permanent account|pan card|republic of india|income tax|govt|issued by|passport details)\b", re.I)


def _person(value):
    from document_fields import person
    if FOOTER.search(value) or re.match(r"(?:as per|of the|of applicant)\b", value, re.I):
        return None
    return person(value)


def identity_record(pages, passport):
    """Keep candidates on their own page and reconcile duplicate printed fields."""
    from document_fields import strict_date
    heading = PASSPORT_HEADINGS if passport else PAN_HEADINGS
    number_format = PASSPORT_NUMBER if passport else PAN_NUMBER
    found = defaultdict(dict)
    seen = set()
    old_card_names = []
    old_card_dates = []
    old_card_families = set()
    issued_record = any(re.search(r"verification\s+record|\be[ -]pan\b", p, re.I) for p in pages)
    wallet_download = any(re.search(r"digi\s*locker", p, re.I) for p in pages)
    for page in pages:
        physical_pan = not passport and not issued_record and re.search(r"income\s+tax\s+department", page, re.I)
        rows = [re.sub(r"^[\u0900-\u097f .()]+\s*[/／:]\s*(?=[A-Za-z])", "", row.strip())
                for row in re.split(r"[\r\n|\t]+", page) if row.strip()]
        for i, row in enumerate(rows):
            if passport:
                row = re.sub(r'^(given\s*names?|surname|passport\s*(?:number|no\.?))\s*[/／]\s*[\u0900-\u097f ]+', r'\1 ', row, flags=re.I)
            match = heading.match(row)
            if match:
                field = match.lastgroup
                seen.add(field)
                if field == "other":
                    continue
                value = row[match.end():].strip()
                if not value and i + 1 < len(rows) and not heading.match(rows[i + 1]):
                    value = rows[i + 1]
                if not issued_record and field == "father_name" and i and not heading.match(rows[i-1]):
                    prior = _person(rows[i-1])
                    if prior and len(prior.split()) >= 2:
                        old_card_names.append(prior)
            elif number_format.fullmatch(re.sub(r"\s+", "", row.upper())):
                field, value = "doc_number", row
            else:
                # Some physical PAN cards print a single unlabelled date. Never take
                # a following-line issue/download date as the holder's birth date.
                if physical_pan and (not i or not heading.match(rows[i - 1])):
                    standalone = strict_date(row)
                    if standalone:
                        old_card_dates.append(standalone)
                        if i >= 2:
                            holder, parent = (_person(part) for part in rows[i-2:i])
                            if holder and parent and min(len(holder.split()), len(parent.split())) >= 2:
                                old_card_families.add((holder, parent))
                continue
            if field == "doc_number":
                value = re.sub(r"\s+", "", value.upper())
                value = value if number_format.fullmatch(value) else None
            elif field in ("dob", "birth_or_incorporation"):
                value = strict_date(value)
            else:
                value = _person(value)
            if value:
                found[field][value.casefold()] = value

    combined_dates = found.pop("birth_or_incorporation", {})
    if combined_dates and len(found.get("doc_number", {})) == 1:
        number = next(iter(found["doc_number"].values()))
        if number[3] == "P":
            found["dob"].update(combined_dates)
    fields = {field: next(iter(values.values())) if len(values) == 1 else None for field, values in found.items()}
    conflicts = {field for field, values in found.items() if len(values) > 1}
    inferred = set()
    if passport:
        components = " ".join(filter(None, (fields.get("given"), fields.get("surname"))))
        printed = fields.get("name")
        if ({"given", "surname", "name"} & conflicts or
                (printed and fields.get("given") and fields.get("surname") and printed.casefold() != components.casefold())):
            fields["name"] = None
            conflicts.add("name")
        else:
            fields["name"] = printed or components or None
        fields.pop("given", None)
        fields.pop("surname", None)
    elif "name" not in seen:
        if len(set(old_card_names)) == 1:
            fields["name"] = old_card_names[0]
            inferred.add("name")
        elif (len(old_card_families) == 1 and len(found.get("doc_number", {})) == 1
              and fields["doc_number"][3] == "P" and "father_name" not in seen):
            fields["name"], fields["father_name"] = next(iter(old_card_families))
            inferred.update(("name", "father_name"))
        elif "father_name" in seen or issued_record or wallet_download:
            fields["name"] = None
    if "name" in seen:
        fields.setdefault("name", None)
    if "dob" not in seen and not passport and len(set(old_card_dates)) == 1:
        fields["dob"] = old_card_dates[0]
        inferred.add("dob")
    fields.setdefault("dob", None)
    identifier = fields.get("doc_number")
    fields["doc_number"] = {"type": "Passport" if passport else "PAN", "number": identifier} if identifier else None
    if "doc_number" in conflicts:
        for field in ("name", "father_name", "dob"):
            fields[field] = None
            conflicts.add(field)
    return fields, sorted(conflicts), inferred


def extract_label_identity(text, doc_type):
    from document_fields import person, strict_date
    if "passport" in doc_type.lower() or re.search(r"\bpan\b", doc_type, re.I):
        return identity_record([text], "passport" in doc_type.lower())[0]
    result = {}
    if doc_type == 'Caste Certificate':
        holder = read_label(text, r"beneficiary(?:'s)?\s+name|applicant(?:'s)?\s+name|name\s+of\s+(?:the\s+)?(?:beneficiary|applicant)")
        if not holder:
            match = re.search(r'\bcertify\s+that\s+(?:(?:shri|smt|kumari|mr|ms)\.?\s+)?([A-Za-z .’\x27-]+?)(?=\s*,|\s+(?:son|daughter|resident|belongs)\b)', text, re.I)
            holder = match[1] if match else None
        if person(holder):
            result['name'] = person(holder)
        number = read_label(text, r'(?:caste\s+)?certificate\s+(?:no\.?|number|id)')
        if number and re.fullmatch(r'(?=.*\d)[A-Z0-9/-]{3,40}', number, re.I):
            result.update(certificate_number=number, doc_number={'type': doc_type, 'number': number})
        return result
    if re.search(r'bank|passbook', doc_type, re.I):
        raw = read_label(text, r"(?:account\s*holders?(?:['’]s)?(?:\s*name)?|name\s*of\s*(?:the\s*)?account\s*holder|customer\s*name|name)")
        raw = re.sub(r'^(?:MR|MRS|MS|MISS|SHRI|SMT)\.?\s+', '', raw or '', flags=re.I)
        result['name'] = person(raw)
        number = read_label(text, r"(?:a\s*/\s*c|account|acct)\s*(?:number|no\.?)")
        number = re.sub(r'[ -]', '', number or '')
        result['doc_number'] = {'type':'Bank Account','number':number} if re.fullmatch(r'\d{6,20}', number) else None
    else:
        return result
    result['dob'] = strict_date(read_label(text, r'(?:date\s*of\s*birth|d\.?o\.?b\.?)') or '')
    return result


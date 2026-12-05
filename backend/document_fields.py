"""Conservative, local-only structured extraction layered over the existing parsers.

Confidence is a heuristic, not a calibrated probability. Missing, conflicting and
invalid candidates require review. Never persist text/boxes through this module.
"""
import re
import unicodedata
from datetime import date, datetime

OCR_VERSION = "5.13-bilingual-address"
FIELDS = ("name", "father_name", "guardian_name", "mother_name", "spouse_name",
          "dob", "gender", "place_of_birth", "address", "pincode", "mobile_number",
          "doc_number", "issue_date", "expiry_date", "issuing_authority",
          "document_type", "exam_level", "exam_year", "board", "roll_number", "seat_number", "certificate_number", "unique_id", "index_number", "school_name", "vehicle_classes")
LABELS = {
    "name": r"(?:full\s+name|name\s+of\s+(?:child|applicant|candidate|student)|child(?:'s)?\s+name|candidate(?:'s)?\s+name|student(?:'s)?\s+name|name|नाम|नाव)",
    "father_name": r"(?:father(?:['’]s)?(?:\s*/\s*(?:legal\s*)?guardian)?(?:\s+name)?|name\s+of\s+father|s/o|d/o|पिता(?:\s+का\s+नाम)?|वडिलांचे\s+नाव)",
    "guardian_name": r"(?:(?:legal\s+)?guardian(?:'s)?(?:\s+name)?|पालकाचे\s+नाव)",
    "mother_name": r"(?:mother(?:['’]s)?(?:\s+name)?|name\s+of\s+mother|माता(?:\s+का\s+नाम)?|आईचे\s+नाव)",
    "spouse_name": r"(?:(?:spouse|husband|wife)(?:['’]s)?(?:\s+name)?|w/o|पति(?:\s+का\s+नाम)?|पत्नी(?:\s+का\s+नाम)?)",
    "dob": r"(?:date\s+of\s+birth|birth\s+date|d\.?o\.?b\.?|जन्म\s*तिथि|जन्म\s*दिनांक|जन्मतारीख|year\s+of\s+birth|yob)",
    "gender": r"(?:gender|sex|लिंग)",
    "place_of_birth": r"(?:place\s+of\s+birth|birth\s+place|जन्म\s*स्थान|जन्मस्थळ)",
    "address": r"(?:permanent\s+address|residential\s+address|present\s+address|address|पत्ता|पता)",
    "pincode": r"(?:pin\s*(?:code)?|postal\s*code|पिन\s*कोड)",
    "mobile_number": r"(?:(?:registered|linked)?\s*mobile(?:\s+(?:number|no\.?))?|phone(?:\s+(?:number|no\.?))?|मोबाइल|मोबाईल)",
    "issue_date": r"(?:date\s+of\s+issue|issue\s+date|issued\s+on|bill\s+date|agreement\s+date|जारी\s+तिथि)",
    "expiry_date": r"(?:date\s+of\s+expiry|expiry\s+date|valid\s+(?:till|until|upto|up\s+to)|validity(?:\s+date)?|expires\s+on)",
    "issuing_authority": r"(?:issuing\s+authority|issued\s+by|authority)",
    "exam_year": r"(?:examination\s+year|exam\s+year|year\s+of\s+passing|passing\s+year)",
    "exam_level": r"(?:exam\s+level|examination\s+level|class|standard)",
}
TYPE_PATTERNS = (
    ("12th Marksheet", r"12th|class\s*xii\b|higher\s+secondary|\bhsc\b"),
    ("10th Marksheet", r"10th|class\s*x\b|secondary\s+school|\bssc\b|marksheet|icse|cbse"),
    ("Birth Certificate", r"birth\s+certificate|registration\s+of\s+birth|जन्म\s+प्रमाण"),
    ("Aadhaar Card", r"aadhaar|aadhar|uidai|आधार"),
    ("PAN Card", r"pan\s+card|permanent\s+account|income\s+tax\s+department"),
    ("Passport", r"passport|republic\s+of\s+india|P<IND"),
    ("Voter ID Card", r"voter|election\s+commission|\bepic\b"),
    ("Learner Licence", r"learner(?:'s|s)?\s+licen[cs]e|learning\s+licen[cs]e"),
    ("Driving Licence", r"driving\s+licen[cs]e"),
    ("EWS Certificate", r"\bews\b|economically\s+weaker"),
    ("Caste Certificate", r"caste\s+certificate"),
    ("Income Certificate", r"income\s+certificate"),
    ("Ration Card", r"ration\s+card"),
    ("Bank Passbook", r"passbook|bank\s+statement"),
    ("Electricity Bill", r"electricity\s+bill|electric\s+bill"),
    ("Rent Agreement", r"rent(?:al)?\s+agreement|lease\s+agreement"),
)


def normalize_digits(text):
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in str(text))


def identity_title(text):
    """An identity document title takes precedence over incidental footer references."""
    titles = {
        "Caste Certificate": r"(?:(?:scheduled caste|scheduled tribe|other backward class|caste|community)\s+certificate|जात(?:ीचा)?\s+प्रमाणपत्र)",
        "PAN Card": r"(?:e[ -]?pan(?:\s+card)?|pan\s+(?:card|verification\s+record)|permanent\s+account\s+number\s+card)",
        "Passport": r"(?:passport(?:\s+details)?|passport\s*/\s*republic\s+of\s+india)",
        "Aadhaar Card": r"(?:e[ -]?aadhaar|aadhaar\s+card|unique\s+identification\s+authority\s+of\s+india)",
    }
    for line in text.splitlines()[:12]:
        for kind, title in titles.items():
            if re.fullmatch(title, line.strip(), re.I):
                return kind
    return None


def strict_date(value, allow_year=False):
    """No date swapping or invalid-date-to-year fallback."""
    s = normalize_digits(value).strip()
    s = re.sub(r"(?<=\d)\s*([/.-])\s*(?=\d)", r"\1", s)
    named = re.fullmatch(r"(\d{1,2})\s*[-/.]\s*([A-Za-z]{3,9})\s*[-/.]\s*(\d{4})", s)
    if named:
        s = " ".join(named.groups())
    if allow_year and re.fullmatch(r"(?:19|20)\d{2}", s):
        return s if int(s) <= date.today().year else None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d", "%Y.%m.%d", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def mask_aadhaar(value):
    if isinstance(value, dict):
        return {**value, "number": mask_aadhaar(value.get("number"))} if "aadhaar" in str(value.get("type", "")).lower() else value
    if not value:
        return value
    return re.sub(r"(?<!\d)(?:\d{4}[ -]?){2}(\d{4})(?!\d)", r"XXXX XXXX \1", str(value))


def labelled(text, pattern):
    """Read explicit labels only; never take a second label as a value."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        match = re.match(r"^\s*" + pattern + r"\s*(?::|[-–])?\s+(.+)$", line, re.I)
        if not match:
            match = re.match(r"^\s*" + pattern + r"\s*[:：]\s*(.*)$", line, re.I)
        if match:
            value = match.group(1).strip()
            if value:
                return value
        if re.fullmatch(pattern + r"\s*[:：]?", line, re.I) and i + 1 < len(lines):
            candidate = lines[i + 1]
            if not any(re.match(p + r"\s*[:：]", candidate, re.I) for p in LABELS.values()):
                return candidate
    return None


def person(value):
    if not value:
        return None
    value = re.sub(r"\s+", " ", str(value)).strip(" :.-")
    if any(c.isdigit() for c in value) or len(value) > 120 or not 1 <= len(value.split()) <= 7:
        return None
    if re.search(r"\b(?:date|gender|address|certificate|department|government|number|name)\b", value, re.I):
        return None
    if re.search(r"\b(?:this is to certify|has passed|board of|school certificate|statement of marks|date of birth)\b", value, re.I):
        return None
    if not all(c.isalpha() or unicodedata.category(c).startswith("M") or c in " .'-’" for c in value):
        return None
    return value


def mrz_check(value, digit):
    if not digit.isdigit():
        return False
    def n(c):
        return 0 if c == "<" else int(c) if c.isdigit() else ord(c) - 55
    return sum(n(c) * (7, 3, 1)[i % 3] for i, c in enumerate(value)) % 10 == int(digit)


def _passport_zones(text):
    """Rejoin complete TD3 records split into spans by a PDF reader."""
    lines = [re.sub(r"\s", "", line).upper() for line in text.splitlines() if line.strip()]
    for i, first in enumerate(lines):
        if not first.startswith("P<"):
            continue
        record = first
        for part in lines[i+1:i+5]:
            if len(record) >= 88 or part.startswith("P<") or not re.fullmatch(r"[A-Z0-9<]+", part):
                break
            record += part
        line, second = record[:44], record[44:]
        if not re.fullmatch(r"P<[A-Z]{3}[A-Z<]{39}", line) or "<<" not in line[5:]:
            continue
        if not re.fullmatch(r"[A-Z0-9<]{9}\d[A-Z<]{3}\d{7}[MFX<]\d{7}[A-Z0-9<]{15}\d", second):
            continue
        checks = {"doc_number": mrz_check(second[:9], second[9]),
                  "dob": mrz_check(second[13:19], second[19]),
                  "expiry_date": mrz_check(second[21:27], second[27]),
                  "personal": mrz_check(second[28:42], second[42]) or (second[28:43] == "<" * 15),
                  "composite": mrz_check(second[:10] + second[13:20] + second[21:43], second[43])}
        surname, _, given = line[5:].partition("<<")
        result = {"name": " ".join((given.replace("<", " ") + " " + surname.replace("<", " ")).split()),
                  "doc_number": {"type": "Passport", "number": second[:9].rstrip("<")},
                  "gender": {"M": "Male", "F": "Female"}.get(second[20]), "checks": checks}
        for field, raw in (("dob", second[13:19]), ("expiry_date", second[21:27])):
            if raw.isdigit():
                year = 2000 + int(raw[:2])
                today = date.today()
                if field == "dob" and (year, int(raw[2:4]), int(raw[4:])) > (today.year, today.month, today.day):
                    year -= 100
                result[field] = strict_date(f"{year:04d}-{raw[2:4]}-{raw[4:6]}")
        yield result


def passport_mrz(text):
    return next(_passport_zones(text), None)


def _apply_passport_zones(fields, pages, meta):
    zones = [z for page in pages for z in _passport_zones(page)]
    if not zones:
        return
    checked = [z for z in zones if all(z["checks"].values())]
    zone = next(iter(checked), zones[0])
    meta["mrz_checks"] = zone["checks"]
    conflicts = set(meta.get("core_field_conflicts", []))
    numbers = {z["doc_number"]["number"] for z in checked}
    printed = fields["doc_number"]["value"]
    if printed:
        numbers.add(printed["number"])
    if len(numbers) > 1 or "doc_number" in conflicts:
        conflicts.update(("name", "dob", "gender", "doc_number", "expiry_date"))
    for field in ("name", "dob", "gender", "doc_number", "expiry_date"):
        entry = fields[field]
        value = zone.get(field)
        if field in ("dob", "expiry_date") and checked:
            # The printed century resolves the two-digit year in the MRZ.
            dates = {z[field][2:] for z in checked if z.get(field)}
            if entry["value"]:
                dates.add(entry["value"][2:])
            if len(dates) > 1:
                conflicts.add(field)
        if field in conflicts:
            entry.update(value=None, confidence=0., needs_review=True)
        elif not checked:
            entry.update(confidence=min(.4, entry["confidence"]), needs_review=True)
        elif value and not entry["value"]:
            protected = field in ("doc_number", "dob", "expiry_date")
            entry.update(value=value, confidence=.94 if protected else .75, needs_review=not protected)
            if field == "doc_number":
                entry["validation"] = "MRZ document and composite checks passed"
    if conflicts:
        meta["core_field_conflicts"] = sorted(conflicts)


def validate_number(value, doc_type, name=None):
    raw = value.get("number") if isinstance(value, dict) else value
    if not raw:
        return False, "missing"
    n = re.sub(r"[\s-]", "", str(raw)).upper()
    t = doc_type.lower()
    if "aadhaar" in t:
        if re.fullmatch(r"[X*]{8}\d{4}", n):
            return True, "masked; checksum unavailable"
        from ocr_extract import validate_verhoeff
        return bool(re.fullmatch(r"[2-9]\d{11}", n) and validate_verhoeff(n)), "Verhoeff"
    if "pan" in t:
        valid = bool(re.fullmatch(r"[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z]", n))
        if valid and n[3] == "P" and name:
            surname = str(name).split()[-1]
            if surname and surname[0].isascii() and surname[0].isalpha() and n[4] != surname[0].upper():
                return False, "surname initial differs; confirm PAN/name order"
        return valid, "PAN layout"
    if "passport" in t:
        return bool(re.fullmatch(r"[A-PR-WYZ]\d{7}", n)), "passport format; MRZ checked separately"
    if "voter" in t:
        return bool(re.fullmatch(r"[A-Z]{3}\d{7}", n)), "EPIC format"
    if "learner" in t:
        return False, "learner licence formats vary by issuer; confirm number"
    if "driving" in t:
        return bool(re.fullmatch(r"[A-Z]{2}\d{2}(?:19|20)\d{2}\d{7}", n)), "DL format"
    return bool(re.fullmatch(r"[A-Z0-9/.-]{3,35}", n)), "format only; issuer verification unavailable"


def enrich_fields(result, ocr_data, chosen_option=None):
    from field_columns import column_text, EMPTY_CELL
    text = normalize_digits((ocr_data or {}).get("text") or result.get("raw_text", ""))
    title = identity_title(text)
    detected = title or next((label for label, pat in TYPE_PATTERNS if re.search(pat, text, re.I)), None)
    doc_type = detected or chosen_option or result.get("detectedType") or "Unknown"
    # Aadhaar reconciles its front and back separately. Project its columns only
    # inside each side. Marksheets already reconstruct rows page by page.
    if ocr_data and not re.search(r"aadhaar|marksheet", doc_type, re.I):
        projected = column_text(ocr_data)
        if projected:
            text = normalize_digits(projected)
    fields = {}
    transport = {}
    if re.search(r"driving|learner|learning", doc_type, re.I):
        from transport_fields import extract_transport
        transport = extract_transport(text)
        result.setdefault("doc_meta", {})["core_field_conflicts"] = transport.pop("_conflicts", [])
        doc_type = transport["document_type"]
    academic = {}
    aadhaar = {}
    if "aadhaar" in doc_type.lower():
        from aadhaar_fields import extract_sides
        aadhaar = extract_sides(ocr_data or {"text": text})
        result.setdefault("doc_meta", {})["aadhaar_review_reasons"] = aadhaar.pop("_review_reasons", [])
    if not title and re.search(r"marksheet|statement\s+of\s+marks|secondary|\b[sh]\.?s\.?c\.?\b|\b(?:cbse|icse|isc|cisce)\b", text + " " + str(chosen_option or ""), re.I):
        from marksheet_fields import extract_marksheet_fields
        academic = extract_marksheet_fields(text, chosen_option, ocr_data)
        result.setdefault("doc_meta", {})["core_field_conflicts"] = academic.pop("_conflicts", [])
        doc_type = academic.get("document_type", doc_type)
    from label_identity import extract_label_identity, identity_record
    is_passport = "passport" in doc_type.lower()
    inferred = set()
    passport_address = None
    passport_address_confidence = 0.0
    if is_passport:
        from parsers.base import extract_clean_address
        passport_address, passport_address_confidence, _ = extract_clean_address(
            (ocr_data or {}).get("lines", []), text=text, max_lines=12
        )
    if is_passport or re.search(r"\bpan\b", doc_type, re.I):
        by_page = {}
        for line in (ocr_data or {}).get("lines", []):
            by_page.setdefault(line.get("page", 1), []).append(line)
        pages = [text]
        if len(by_page) > 1:
            pages = [normalize_digits(column_text({"lines": lines}) or "\n".join(line["text"] for line in lines))
                     for lines in by_page.values()]
        labelled_identity, conflicts, inferred = identity_record(pages, is_passport)
        if conflicts:
            result.setdefault("doc_meta", {})["core_field_conflicts"] = conflicts
    else:
        labelled_identity = extract_label_identity(text, doc_type)
    base_conf = result.get("fieldConfidence", {})
    word_conf = max(0.0, min(1.0, float((ocr_data or {}).get("mean_confidence", 0)) / 100))
    for field in FIELDS:
        value = result.get(field)
        confidence = min(float(base_conf.get(field, .55 if value else 0)), word_conf or .55)
        explicit = labelled(text, LABELS[field]) if field in LABELS else None
        if is_passport and field == "address":
            explicit = None
            if passport_address:
                value = passport_address
                confidence = min(.9, passport_address_confidence, word_conf or .55)
        if explicit:
            value, confidence = explicit, min(.92, word_conf or .55)
        if field in labelled_identity:
            value, confidence = labelled_identity[field], min(.75 if field in inferred else .90, word_conf or .55)
        if field in academic:
            value, confidence = academic[field], min(.90, word_conf or .55)
        if field in transport:
            value, confidence = transport[field], min(.85, word_conf or .55)
        if field in aadhaar:
            value, confidence = aadhaar[field], min(.85, word_conf or .55)
        if isinstance(value, str) and EMPTY_CELL in value:
            value, confidence = None, 0
        # An issue/result date must never be guessed to be a student's DOB.
        if academic and field == "dob" and not explicit and "dob" not in academic:
            value, confidence = None, 0
        if field in {"name", "father_name", "mother_name", "guardian_name", "spouse_name"}:
            value = person(value)
        if field in ("dob", "issue_date", "expiry_date"):
            value = strict_date(value, allow_year=field == "dob") if value else None
            if field == "dob" and value and len(value) == 10 and value > date.today().isoformat():
                value = None
            if field == "dob" and value and re.fullmatch(r"\d{4}", value):
                confidence = min(confidence, .5)
        if field == "gender" and value:
            value = {"m": "Male", "male": "Male", "पुरुष": "Male", "f": "Female", "female": "Female", "महिला": "Female", "स्त्री": "Female", "transgender": "Transgender", "other": "Other"}.get(str(value).strip().lower())
        if field == "pincode":
            if aadhaar:
                value = str(value) if value else None
            elif is_passport:
                source = str(passport_address or result.get("address") or labelled(text, LABELS["address"]) or "")
                pin_matches = list(re.finditer(r"(?<!\d)([1-8]\d{2})[\s-]?(\d{3})(?!\d)", source))
                value = None
                for pin_match in reversed(pin_matches):
                    trailing = source[pin_match.end():].strip(" \t,;.-")
                    if not trailing or re.fullmatch(r"(?:India|Ind)", trailing, re.I):
                        value = "".join(pin_match.groups())
                        break
            else:
                source = str(value or result.get("address") or labelled(text, LABELS["address"]) or "")
                pin_matches = list(re.finditer(r"(?<!\d)([1-8]\d{2})[\s-]?(\d{3})(?!\d)", source))
                value = None
                for pin_match in reversed(pin_matches):
                    trailing = source[pin_match.end():].strip(" \t,;.-")
                    if not trailing or re.fullmatch(r"(?:India|Ind)", trailing, re.I):
                        value = "".join(pin_match.groups())
                        break
            if value:
                confidence = min(.92, word_conf or .55)
        if field == "mobile_number" and value:
            value = re.sub(r"[\s()-]", "", value).upper()
            value = value[3:] if value.startswith("+91") else value
            if not re.fullmatch(r"[6-9]\d{9}|[X*]{2,8}\d{2,8}", value) or len(value) != 10:
                confidence = min(confidence, .4)
        if field == "document_type":
            value, confidence = doc_type, .9 if detected else .5
        if field == "exam_level":
            value = "12th" if doc_type == "12th Marksheet" else "10th" if doc_type == "10th Marksheet" else None
            confidence = min(.9, word_conf or .55) if value else 0
        if field == "exam_year" and value:
            value = str(value) if re.fullmatch(r"(?:19|20)\d{2}", str(value)) else None
        if not value:
            confidence = 0.0
        fields[field] = {"value": value, "confidence": round(confidence, 3), "needs_review": not value or confidence < .8, "user_verified": False}

    # Validated document-number recognition, independent of legacy permissive shortcuts.
    number = fields["doc_number"]["value"]
    if "aadhaar" in doc_type.lower():
        masked = re.search(r"\b[Xx*]{4}\s*[Xx*]{4}\s*\d{4}\b", text)
        if masked and not aadhaar:
            number = {"type": "Aadhaar", "number": re.sub(r"\s+", " ", masked.group()).upper()}
    if not labelled_identity and not aadhaar and not academic and not transport and (not number or re.search(r"certificate|ration|bank|bill|agreement", doc_type, re.I)):
        label = r"(?:birth\s+registration|registration|certificate|document|account|ration\s+card|consumer)(?:\s+(?:number|no\.?))"
        candidate = labelled(text, label)
        if candidate and re.fullmatch(r"[A-Z0-9/.-]{3,35}", candidate.strip(), re.I):
            number = {"type": doc_type, "number": candidate.strip()}
    if isinstance(number, str):
        number = {"type": doc_type, "number": number} if re.fullmatch(r"[A-Z0-9 /.-]{3,40}", number, re.I) else None
    valid, reason = validate_number(number, doc_type, fields["name"]["value"])
    from identity_store import enabled, identify, seal
    if valid and enabled():
        sensitive=identify(number,doc_type)
        if sensitive:result['_identity_ciphertext']=seal(sensitive,'ocr-internal')
    fields["doc_number"].update(value=mask_aadhaar(number) if "aadhaar" in doc_type.lower() else number, validation=reason)
    if number and valid:
        fields["doc_number"]["confidence"] = min(.92, word_conf or .55)
        fields["doc_number"]["needs_review"] = fields["doc_number"]["confidence"] < .8
    elif number:
        fields["doc_number"].update(confidence=.35, needs_review=True)

    if is_passport:
        _apply_passport_zones(fields, pages, result.setdefault("doc_meta", {}))

    # Preserve uncertainty when different preprocessing passes disagree on a field.
    passes = (ocr_data or {}).get("passes", [])
    for field, pattern in LABELS.items():
        votes = [labelled(normalize_digits(p.get("text", "")), pattern) for p in passes]
        votes = [v for v in votes if v]
        if len(votes) > 1 and len({v.casefold() for v in votes}) > 1:
            from collections import Counter
            value, count = Counter(votes).most_common(1)[0]
            # Vote only among identically normalized values; no fuzzy confidence inflation.
            if count <= len(votes) / 2:
                fields[field].update(confidence=min(.6, fields[field]["confidence"]), needs_review=True)

    if doc_type.lower() == "electricity bill":
        # A utility bill identifies a connection. Dates and unlabelled numbers
        # elsewhere on the page may belong to meter readings or advertisements.
        lines = (ocr_data or {}).get("lines", [])
        consumer = re.search(r"(?:consumer\s*(?:number|no\.?|id)|ग्राहक\s*क्रमांक)\s*[:#-]?\s*(\d{6,16})\b", text, re.I)
        bill_number = {"type": doc_type, "number": consumer[1]} if consumer else None
        fields["doc_number"].update(value=bill_number, confidence=.7 if consumer else 0,
                                    needs_review=True, validation="Check consumer number on bill")
        fields["dob"].update(value=None, confidence=0, needs_review=True)
        for line in lines:
            box = line.get("bbox")
            address = line.get("text", "").strip()
            if not box or box[0] > .3 or box[1] > .35 or not re.search(r"\b[1-9]\d{2}[ -]?\d{3}[., ]*$", address):
                continue
            if not re.search(r"\b(?:galli|road|lane|nagar|street|colony|village|society|sector)\b", address, re.I):
                continue
            postal = re.search(r"\b([1-9]\d{2})[ -]?(\d{3})[., ]*$", address)
            fields["pincode"].update(value="".join(postal.groups()), confidence=.7, needs_review=True)
            fields["address"].update(value=address, confidence=.7, needs_review=True)
            candidates = [row for row in lines if row.get("bbox")
                          and row.get("page", 1) == line.get("page", 1)
                          and abs(row["bbox"][0] - box[0]) < .035
                          and 0 < box[1] - row["bbox"][1] < .035
                          and re.fullmatch(r"[A-Z][A-Z.'-]*(?: +[A-Z][A-Z.'-]*){1,5}", row["text"].strip())
                          and not re.search(r"\b(?:BILL|SUPPLY|ADDRESS|CONSUMER|METER|LIMITED)\b", row["text"], re.I)]
            if candidates:
                nearest = max(candidates, key=lambda row: row["bbox"][1])
                fields["name"].update(value=nearest["text"].strip(), confidence=.7, needs_review=True)
            break
    result["doc_fields"] = fields
    result["ocr_version"] = OCR_VERSION
    result["user_verified"] = False
    result["needs_review"] = (any(f["needs_review"] for f in fields.values() if f["value"] is not None)
                              or not fields["name"]["value"] or bool(result.get("doc_meta", {}).get("core_field_conflicts")))
    for field, entry in fields.items():
        result[field] = entry["value"]
        result.setdefault("fieldConfidence", {})[field] = entry["confidence"]
        result.setdefault("needsReview", {})[field] = entry["needs_review"]
    result["fieldConfidences"] = result["fieldConfidence"]
    return result

"""Reconcile Aadhaar fields within page and column boundaries; never guess digits."""
import re
from collections import defaultdict

NAME_LABEL = r"(?:name\s+of\s+(?:the\s+)?aadhaar\s+(?:card\s+)?holder|(?:aadhaar\s+holder|resident)(?:['’]s)?\s+name|name|नाम|नाव)"
NAME_HEADING = NAME_LABEL + r"(?:\s*[/|]\s*" + NAME_LABEL + r")?"
DOB_LABEL = r"(?<![A-Za-z0-9])(?:D\.?\s*[O0]\.?\s*B\.?|date\s*of\s*birth|जन्म\s*(?:तिथि|तारीख|दिनांक)|जन्मतारीख|year\s*of\s*birth|Y[O0]B)(?![A-Za-z])"
ADDRESS_WORD = r"(?:Address|पत्ता|पता)"
ADDRESS_LABEL = ADDRESS_WORD + r"(?:\s*/\s*" + ADDRESS_WORD + r")?"
NUMBER = r"(?<![\dA-Za-z])(?:[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}|[Xx*•×]{4}[ -]?[Xx*•×]{4}[ -]?\d{4})(?![\dA-Za-z])"
VIRTUAL_NUMBER = re.compile(r"(?<!\d)\d{4}(?:[ -]?\d{4}){3}(?!\d)")
REFERENCE = r"(?:\bVID\b|\bvirtual\s+ID\b|enrol(?:l)?ment(?:\s+(?:ID|no\.?|number))?|(?:download|document|transaction|reference)\s+(?:reference|ID|no\.?|number))"
STOP = r"\b(?:VID|UIDAI|www|help|1947|download|issue|DOB|name|Aadhaar|Government|Unique|enrolment|enrollment)\b|" + NUMBER


def _visual_rows(words):
    """Rejoin separate PDF spans on one baseline, preserving visual reading order."""
    from field_columns import visual_rows
    return visual_rows(words)


def _regions(ocr_data):
    """Separate pages and clear gutters that have front/back anchors on each side.

    PSM 6 can join adjacent cards into a single line. Recover columns from word
    coordinates without another OCR pass. Do not split arbitrary address lines.
    """
    from document_fields import normalize_digits
    pages = defaultdict(list)
    for line in ocr_data.get('lines', []):
        if line.get('text', '').strip():
            pages[line.get('page', 1)].append(line)
    if not pages:
        return [[r.strip() for r in normalize_digits(ocr_data.get('text', '')).splitlines() if r.strip()]]
    regions = []
    for lines in pages.values():
        words = [word for line in lines for word in line.get('words', [])
                 if word.get('text') and len(word.get('bbox', [])) == 4]
        if not words:
            regions.append([normalize_digits(line['text']).strip() for line in
                            sorted(lines, key=lambda line: (line.get('bbox', [0, 0])[1], line.get('bbox', [0])[0]))])
            continue
        # On bilingual backs the heading is centred over the English column.
        # Locate its first body row below the heading, then follow that column.
        english = [w for w in words if re.fullmatch(r'Address[:：]?', w['text'].strip(), re.I)]
        for heading in english:
            x, y, _, bottom = heading['bbox']
            if x < .48:
                continue
            starts = [w for w in words if re.match(r'^(?:[CSDW]/[O0]|care of)\b', w['text'], re.I)
                      and .38 <= w['bbox'][0] <= x + .08 and bottom - .01 <= w['bbox'][1] <= bottom + .15]
            if starts:
                first = min(starts, key=lambda w: w['bbox'][1])
                column = [w for w in words if w['bbox'][0] >= first['bbox'][0] - .025
                          and w['bbox'][1] >= first['bbox'][1] - .01]
                region = ['Address:', *map(normalize_digits, _visual_rows(column))]
                address, pin = _address_block(region, 0, '', True)
                if address and pin:
                    regions.append(region)
                    words = [w for w in words if w['bbox'][3] < y]
                    break
        if not words:
            continue
        intervals = sorted((w['bbox'][0], w['bbox'][2]) for w in words)
        gaps, end = [], intervals[0][1]
        for start, stop in intervals[1:]:
            if start - end > .025 and .2 < (start + end) / 2 < .8:
                gaps.append((start - end, (start + end) / 2))
            end = max(end, stop)
        split = None
        for _, cut in sorted(gaps, reverse=True):
            left = [w for w in words if w['bbox'][2] <= cut]
            right = [w for w in words if w['bbox'][0] >= cut]
            texts = [' '.join(w['text'] for w in side) for side in (left, right)]
            anchored = any(re.search(DOB_LABEL, texts[i], re.I) and
                           re.search(ADDRESS_LABEL, texts[1-i], re.I) for i in (0, 1))
            if anchored and min(len(left), len(right)) >= 5:
                split = (left, right)
                break
        for side in split or (words,):
            regions.append([normalize_digits(row).strip() for row in _visual_rows(side)])
    return regions


def _holder(value):
    from document_fields import person
    value = re.sub(r'^' + NAME_HEADING + r'(?:\s*[:：]\s*|\s+)', '', value, flags=re.I)
    # Bilingual cards can place both spellings on one line. Preserve exactly the
    # English spelling that was read, without transliterating or repairing a name.
    parts = re.split(r'\s*[/|]\s*', value)
    if len(parts) == 2 and any(re.fullmatch(r'[\u0900-\u097f .’-]+', part) for part in parts):
        latin = [part for part in parts if re.fullmatch(r"[A-Za-z .’'-]+", part)]
        if len(latin) == 1:
            value = latin[0]
    name = person(value)
    if name and (name.casefold().replace('.', '').strip() in {'or', 'to', 'english', 'details'} or
                 re.search(r'\b(?:father|mother|guardian|husband|care\s+of|son\s+of|daughter\s+of)\b', name, re.I)):
        return None
    if name and not re.search(r'\b(?:government|india|authority|identification|aadhaar|uidai|download|enrol|issued|signature|male|female|gender|proof|citizenship|information|verify)\b', name, re.I):
        return name
    return None


def _prefer_latin(options):
    latin = [v for v in options if re.search(r'[A-Za-z]', v) and not re.search(r'[\u0900-\u097f]', v)]
    return latin or options


ADDRESS_START = re.compile(r'^' + ADDRESS_LABEL + r'(?=$|[\s:：-])\s*[:：-]?\s*', re.I)
CARE_OF = re.compile(r'^(?:[CSDW]\s*/\s*[O0]|care\s+of)\b', re.I)
POSTCODE = re.compile(r'(?<!\d)([1-8]\d{2})\s?(\d{3})(?!\d)')


def _address_postcode(text):
    """Use a postal code at the end of the address row or beside its PIN label."""
    matches = list(POSTCODE.finditer(text))
    for match in reversed(matches):
        before = text[:match.start()]
        after = text[match.end():].strip(' \t,;.-')
        labelled_pin = re.search(r'\b(?:pin|postal)\s*(?:code)?\s*[:#：-]?\s*$', before, re.I)
        if not after or re.fullmatch(r'(?:india|ind)', after, re.I) or labelled_pin:
            return match
    return None


def _address_block(rows, index, first, require_pin):
    parts = []
    address_rows = [first, *rows[index+1:index+13]]
    for offset, line in enumerate(address_rows):
        if offset and ADDRESS_START.match(line):
            break
        boundary = re.search(STOP + r'|\b(?:virtual ID|signature|QR code)\b', line, re.I)
        content = line[:boundary.start()] if boundary else line
        # UIDAI cards often print Hindi and English address columns on the same
        # baseline. OCR can merge both columns into one line. Keep the Latin
        # reading when present so the saved address is usable in English forms.
        had_devanagari = bool(re.search(r'[\u0900-\u097f]', content))
        if re.search(r'[A-Za-z]', content):
            content = re.sub(r'[\u0900-\u097f]+', ' ', content)
            content = re.sub(r'\s+', ' ', content).strip(' :：|/-')
            # When OCR puts both language columns on one baseline, keep the
            # English location segment containing the final PIN. This avoids
            # saving the same state/PIN twice while retaining earlier address
            # rows such as the house number and street.
            postcode_matches = list(POSTCODE.finditer(content))
            if had_devanagari and len(postcode_matches) > 1:
                last_postcode = postcode_matches[-1]
                last_comma = content.rfind(',', 0, last_postcode.start())
                if last_comma >= 0 and re.search(r'[A-Za-z]', content[last_comma + 1:last_postcode.start()]):
                    content = content[last_comma + 1:].strip(' ,')
        content = re.sub(r'^(?:(?:Address|पत्ता|पता)\s*[:：-]?\s*)+', '', content, flags=re.I)
        content = re.sub(r'\b(?:[CSDW]\s*/\s*O)\s*[:：]?\s*(?=,)', '', content, flags=re.I)
        content = re.sub(r'\s+', ' ', content).strip(' ,;')
        pin = _address_postcode(content)
        if pin:
            digits = ''.join(pin.groups())
            parts.append(content[:pin.start()] + digits)
            address = ' '.join(filter(None, parts)).strip()
            address = re.sub(r'\s*[,;]\s*', ', ', address)
            address = re.sub(r'(?:,\s*){2,}', ', ', address).strip(' ,')
            return (address, digits) if len(address.split()) >= 3 else (None, None)
        # OCR may split an end-of-address PIN across two baselines, e.g.
        # “Maharashtra - 422” / “007”. Join only the exact 3+3 digit pair.
        fragment = re.search(r'(?<!\d)([1-8]\d{2})\s*$', content)
        if fragment and offset + 1 < len(address_rows):
            next_line = address_rows[offset + 1]
            next_line = re.sub(r'[\u0900-\u097f]+', ' ', next_line)
            next_line = re.sub(r'\s+', ' ', next_line).strip(' :：|/- ,;')
            next_pin = re.fullmatch(r'(\d{3})(?:\s+(?:India|Ind))?', next_line, re.I)
            if next_pin:
                digits = fragment[1] + next_pin[1]
                prefix = content[:fragment.start()].rstrip(' ,;-')
                parts.append((prefix + ' ' if prefix else '') + digits)
                address = ' '.join(filter(None, parts)).strip()
                address = re.sub(r'\s*[,;]\s*', ', ', address)
                address = re.sub(r'(?:,\s*){2,}', ', ', address).strip(' ,')
                return (address, digits) if len(address.split()) >= 3 else (None, None)
        if content.strip():
            parts.append(content.strip())
        if boundary:
            break
    address = ' '.join(parts)
    address = re.sub(r'\s*[,;]\s*', ', ', address)
    address = re.sub(r'(?:,\s*){2,}', ', ', address).strip(' ,')
    return (address, None) if not require_pin and len(address.split()) >= 3 else (None, None)


def extract_sides(ocr_data):
    from document_fields import person, strict_date
    values = dict.fromkeys(('name', 'dob', 'gender', 'address', 'father_name', 'guardian_name', 'pincode', 'doc_number'))
    candidates = {key: [] for key in values}
    numbers, reasons = [], []
    for rows in _regions(ocr_data):
        explicit_names, nearby_names = [], []
        for idx, row in enumerate(rows):
            dob_label = re.search(DOB_LABEL + r'\s*[:：/\-]?\s*(.*)', row, re.I)
            if dob_label:
                # Keep the value after the last label in bilingual DOB headings.
                labels = list(re.finditer(DOB_LABEL, row, re.I))
                date_text = row[labels[-1].end():].lstrip(' :：/-')
                date_text = re.sub(r"^\(dd\s*[-/]\s*mm\s*[-/]\s*yyyy\)\s*[:：-]?\s*", "", date_text, flags=re.I)
                if not date_text and idx+1 < len(rows):
                    date_text = rows[idx+1]
                match = re.match(r'(\d{1,4}\s*[/\.\-]\s*(?:\d{1,2}|[A-Za-z]{3,9})\s*[/\.\-]\s*\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|(?:19|20)\d{2})\b', date_text)
                date_value = re.sub(r'\s*([/.\-])\s*', r'\1', match[1]) if match else None
                parsed = strict_date(date_value, allow_year=True) if date_value else None
                if parsed:
                    candidates['dob'].append(parsed)
                prior = []
                inline_name = _holder(row[:dob_label.start()].strip(' :|;-'))
                if inline_name:
                    explicit_names.append(inline_name)
                for before in rows[max(0, idx-3):idx][::-1]:
                    if re.search(ADDRESS_LABEL + r'|[scdw]\s*/\s*o|father|mother|guardian|' + NUMBER, before, re.I):
                        break
                    holder = _holder(before)
                    if holder:
                        prior.append(holder)
                if prior:
                    nearby_names.append(_prefer_latin(prior)[0])
            named = re.match(r'^' + NAME_HEADING + r'(?:\s*[:：]\s*|\s+|$)(.*)$', row, re.I)
            if named:
                name_text = named[1] or (rows[idx+1] if idx+1 < len(rows) else '')
                if _holder(name_text):
                    explicit_names.append(_holder(name_text))
            gender = re.search(r'\b(Male|Female|Transgender)\b|पुरुष|महिला|स्त्री', row, re.I)
            if gender:
                candidates['gender'].append({'male':'Male', 'female':'Female', 'transgender':'Transgender', 'पुरुष':'Male', 'महिला':'Female', 'स्त्री':'Female'}[gender[0].lower()])
            relation = re.search(r'\b([SDCW])\s*/\s*O\s*[:：]?\s*([^,\n]+)', row, re.I)
            if relation and relation[1].upper() in {'S', 'D'} and person(relation[2]):
                candidates['father_name'].append(person(relation[2]))
            anchor = ADDRESS_START.match(row)
            if anchor or (CARE_OF.match(row) and not any(ADDRESS_START.match(line) for line in rows)):
                address, pin = _address_block(rows, idx, row[anchor.end():] if anchor else row, not anchor)
                if address:
                    candidates['address'].append(address)
                if pin:
                    candidates['pincode'].append(pin)
            previous = rows[idx - 1].strip(" :：-") if idx else ""
            if not re.fullmatch(REFERENCE, previous, re.I) or re.search(r"aadhaar", row, re.I):
                # A VID can be on a separate line, or printed beside the Aadhaar.
                # Remove its entire 16-digit span before matching any 12 digits.
                visible = VIRTUAL_NUMBER.sub(" ", row)
                for match in re.finditer(NUMBER, visible):
                    if re.search(REFERENCE + r"\s*[:：-]?\s*$", visible[:match.start()], re.I):
                        continue
                    compact = re.sub(r"[ -]", "", match[0]).upper()
                    numbers.append(re.sub(r"[*•×]", "X", compact))
        candidates['name'].extend(explicit_names or nearby_names)

    unique = set(numbers)
    if len({n[-4:] for n in unique}) > 1 or len({n for n in unique if n.isdigit()}) > 1:
        # Do not produce an apparently complete identity from unrelated cards.
        values['_review_reasons'] = ['Aadhaar numbers differ between sides. Upload both sides of the same card.']
        return values
    if unique:
        value = next((n for n in unique if n.isdigit()), next(iter(unique)))
        values['doc_number'] = {'type': 'Aadhaar', 'number': value}
    for field, options in candidates.items():
        if field in ('name', 'address', 'father_name'):
            options = _prefer_latin(options)
        if field == 'dob' and len({v[:4] for v in options}) == 1:
            options = [v for v in options if len(v) > 4] or options
        distinct = {re.sub(r'\s+', ' ', v).strip().casefold(): v for v in options}
        if len(distinct) == 1:
            values[field] = next(iter(distinct.values()))
        elif len(distinct) > 1:
            reasons.append(f'Conflicting {field.replace("_", " ")} readings; confirm against the document.')
    values['_review_reasons'] = reasons
    return values

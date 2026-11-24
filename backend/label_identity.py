"""Explicit bank/passport labels; never infer DOB from unrelated dates."""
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


def extract_label_identity(text, doc_type):
    from document_fields import labelled, person, strict_date
    result = {}
    if 'passport' in doc_type.lower():
        given = person(read_label(text, r"given\s*names?(?:\s*\(s\))?"))
        surname = person(read_label(text, r"surname"))
        result['name'] = ' '.join(v for v in (given, surname) if v) or None
        raw = read_label(text, r"passport\s*(?:number|no\.?)")
        raw = re.sub(r"\s+", "", raw or '').upper()
        result['doc_number'] = {'type':'Passport','number':raw} if re.fullmatch(r'[A-PR-WYZ]\d{7}', raw) else None
    elif re.search(r'bank|passbook', doc_type, re.I):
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


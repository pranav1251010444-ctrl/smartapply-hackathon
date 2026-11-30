import pytest

from document_fields import enrich_fields
from field_columns import column_text


def reading(*rows):
    lines = []
    for page, y, cells in rows:
        for text, start, end, confidence in cells:
            word = {"text": text, "bbox": [start, y, end, y + .030], "confidence": confidence}
            lines.append({**word, "words": [word], "page": page})
    return {"lines": lines, "text": "\n".join(line["text"] for line in lines), "mean_confidence": 98}


HEADERS = (1, .2, [("Mother's Name", .07, .29, 98), ("Candidate Name", .58, .82, 98)])


@pytest.mark.parametrize("candidate,score,expected", [("Reva Das", 97, "Reva Das"), ("Reva Das", 40, None)])
def test_parent_and_student_own_their_columns(candidate, score, expected):
    data = reading(HEADERS, (1, .26, [("Mira Das", .09, .22, 98), (candidate, .61, .78, score)]))
    result = enrich_fields({"name": "Mira Das"}, data, "10th Marksheet")
    assert result["name"] == expected
    assert result["mother_name"] == "Mira Das"
    if expected is None:
        assert result["needsReview"]["name"]


def test_missing_student_column_does_not_inherit_parent():
    data = reading(HEADERS, (1, .26, [("Mira Das", .09, .22, 98)]))
    result = enrich_fields({"name": "Mira Das"}, data, "10th Marksheet")
    assert result["name"] is None
    assert result["mother_name"] == "Mira Das"


def test_unrelated_page_or_distant_row_cannot_supply_column_values():
    cells = [("Mira Das", .09, .22, 98), ("Reva Das", .61, .78, 98)]
    assert column_text(reading(HEADERS, (2, .26, cells))) is None
    assert column_text(reading(HEADERS, (1, .75, cells))) is None


def test_bilingual_name_and_ocr_dob_heading_preserve_printed_characters():
    text = "आधार\nनाम / Name: नीना काळे / Nina Kale\nD0B: 14/07/1998"
    result = enrich_fields({}, {"text": text}, "Aadhaar Card")
    assert result["name"] == "Nina Kale"
    assert result["dob"] == "1998-07-14"
    invalid = enrich_fields({}, {"text": text.replace("1998", "I998")}, "Aadhaar Card")
    assert invalid["dob"] is None


def test_address_or_addressee_heading_is_not_an_unlabelled_aadhaar_holder():
    result = enrich_fields({}, {"text": "Aadhaar\nTo\nDate of Birth: 14/07/1998"}, "Aadhaar Card")
    assert result["name"] is None


@pytest.mark.parametrize("kind,printed,expected", [
    ("10th Marksheet", "The twenty-fourth day of July two thousand and eight", "2008-07-24"),
    ("12th Marksheet", "31-FEB-2008", None),
    ("Passport", "14-SEP-1998", "1998-09-14"),
    ("Bank Passbook", "14-SEP-2998", None),
    ("Aadhaar Card", "14-SEP-1998", "1998-09-14"),
])
def test_printed_birth_dates(kind, printed, expected):
    result = enrich_fields({}, {"text": f"Date of Birth: {printed}"}, kind)
    assert result["dob"] == expected


def test_non_table_passport_fields_keep_original_line_boundaries():
    data = reading(
        (1, .1, [("Surname: Joshi", .1, .30, 97), ("Given Names: Ira", .55, .79, 97)]),
        (1, .3, [("Date of Birth", .1, .29, 98), ("Passport No.", .55, .75, 98)]),
        (1, .36, [("27/05/1994", .1, .26, 98), ("T7654321", .55, .72, 98)]))
    result = enrich_fields({}, data, "Passport")
    assert result["name"] == "Ira Joshi"
    assert result["dob"] == "1994-05-27"

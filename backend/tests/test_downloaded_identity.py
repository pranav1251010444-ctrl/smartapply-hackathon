"""Download-shaped synthetic documents, exercised through the normal extraction entry point."""
import pymupdf
import pytest

from ocr_extract import extract_fields


PAN = [
    "DigiLocker", "PAN Verification Record", "Name as per PAN: Tara Kale",
    "Father's Name: Arun Kale", "Date of Birth (DD/MM/YYYY): 04/03/2001",
    "PAN No.: ABCZK1234F", "Aadhaar linking status: linked", "Downloaded on: 15/10/2026",
]
PASSPORT = [
    "Passport Details", "Name as printed on Passport: Reva Joshi", "Passport Number: T7654321",
    "Date of Birth (DD/MM/YYYY): 27/05/1994", "Place of Birth: Pune",
    "Date of Issue: 11/08/2020", "Date of Expiry: 10/08/2030",
    "Father's Name: Sanjay Joshi", "Address: House No. 123456, Example Road, Test Nagar",
    "Nashik, Maharashtra - 422", "007", "India", "File Number: Z1234567",
    "Downloaded from DigiLocker", "Downloaded on: 15/10/2026",
]
AADHAAR = [
    "e-Aadhaar", "Name of Aadhaar Holder: Nina Kale", "Year of Birth: 1998",
    "Aadhaar No.: XXXX XXXX 0123", "Virtual ID", "3491 6827 4193 2806",
    "Address: Flat 3, Sample Road, Pune 411001",
]


def make_pdf(path, rows, password=None, image_body=False):
    with pymupdf.open() as source, pymupdf.open() as pdf:
        page_height = max(380, 80 + 25 * len(rows))
        body = source.new_page(width=480, height=page_height)
        for i, row in enumerate(rows):
            body.insert_text((18, 34 + 25*i), row, fontsize=13)
        if image_body:
            page = pdf.new_page(width=480, height=page_height + 35)
            page.insert_image(body.rect, stream=body.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png"))
            page.insert_text((16, page_height + 15), "Downloaded from DigiLocker. Verify this document using the QR code.")
        else:
            pdf.insert_pdf(source)
        if password:
            pdf.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw="synthetic-owner")
        else:
            pdf.save(path)


@pytest.mark.parametrize("kind,rows,expected", [
    ("PAN Card", PAN, {"document_type": "PAN Card", "name": "Tara Kale", "father_name": "Arun Kale",
                       "dob": "2001-03-04", "doc_number": "ABCZK1234F"}),
    ("Passport", PASSPORT, {"name": "Reva Joshi", "dob": "1994-05-27", "doc_number": "T7654321",
                            "father_name": "Sanjay Joshi", "pincode": "422007", "place_of_birth": "Pune",
                            "issue_date": "2020-08-11", "expiry_date": "2030-08-10"}),
    ("Aadhaar Card", AADHAAR, {"name": "Nina Kale", "dob": "1998", "doc_number": "XXXXXXXX0123",
                               "pincode": "411001"}),
])
def test_downloaded_text_pdf(tmp_path, monkeypatch, kind, rows, expected):
    import ocr_boxes
    monkeypatch.setattr(ocr_boxes, "run_image_ocr", lambda *_: pytest.fail("Readable PDF was rasterized"))
    path = tmp_path / "download.pdf"
    make_pdf(path, rows, password="test" if kind == "Aadhaar Card" else None)
    if kind == "Aadhaar Card":
        assert extract_fields(str(path), path.name, kind)["password_required"]
    result = extract_fields(str(path), path.name, kind, password="test" if kind == "Aadhaar Card" else None)
    actual = {key: result.get(key) for key in expected}
    actual["doc_number"] = (actual["doc_number"] or {}).get("number")
    assert actual == expected
    if kind == "Passport":
        address = result["address"]
        assert address.endswith("422007") and address.count("123456") == 1
        assert all(part in address for part in ("Example Road", "Test Nagar", "Nashik", "Maharashtra"))


@pytest.mark.parametrize("kind,rows,expected", [
    ("PAN Card", PAN, ("Tara Kale", "2001-03-04", "ABCZK1234F")),
    ("Passport", PASSPORT, ("Reva Joshi", "1994-05-27", "T7654321")),
    ("Aadhaar Card", AADHAAR, ("Nina Kale", "1998", "XXXXXXXX0123")),
])
def test_scan_with_selectable_download_footer(tmp_path, kind, rows, expected):
    path = tmp_path / "printout.pdf"
    make_pdf(path, rows, image_body=True)
    result = extract_fields(str(path), path.name, kind)
    assert (result["name"], result["dob"], (result["doc_number"] or {}).get("number")) == expected
    if kind == "Passport":
        assert result["address"].endswith("422007")
        assert result["address"].count("123456") == 1
        assert result["pincode"] == "422007"
        assert result["expiry_date"] == "2030-08-10"


def test_pan_download_metadata_cannot_supply_holder_or_dob(tmp_path):
    path = tmp_path / "metadata.pdf"
    make_pdf(path, ["PAN Verification Record", "Father's Name: Arun Kale",
                    "PAN: ABCZK1234F", "Downloaded on: 15/10/2026", "Digitally signed by DigiLocker"])
    result = extract_fields(str(path), path.name, "PAN Card")
    assert result["name"] is None and result["dob"] is None
    assert result["needsReview"]["name"] and result["needsReview"]["dob"]


def test_conflicting_pan_numbers_cannot_form_one_profile(tmp_path):
    path = tmp_path / "two-records.pdf"
    make_pdf(path, PAN + ["PAN: ABCZY7654P"])
    result = extract_fields(str(path), path.name, "PAN Card")
    assert result["doc_number"] is None and result["name"] is None
    assert "doc_number" in result["doc_meta"]["core_field_conflicts"]


MRZ = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<"
DATA = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def test_passport_wrapped_machine_readable_lines_and_disagreement(tmp_path):
    path = tmp_path / "passport.pdf"
    make_pdf(path, ["Passport", "Date of Birth: 13/08/1974", MRZ, DATA[:20], DATA[20:]])
    result = extract_fields(str(path), path.name, "Passport")
    assert result["doc_number"]["number"] == "L898902C3"
    assert result["name"] == "ANNA MARIA ERIKSSON" and result["needsReview"]["name"]
    assert result["dob"] is None and result["needsReview"]["dob"]
    assert "dob" in result["doc_meta"]["core_field_conflicts"]


def test_invalid_mrz_cannot_supply_missing_passport_id(tmp_path):
    path = tmp_path / "passport.pdf"
    make_pdf(path, ["Passport", "Given Names: Ira", "Surname: Joshi", MRZ, DATA[:-1] + "1"])
    result = extract_fields(str(path), path.name, "Passport")
    assert result["name"] == "Ira Joshi"
    assert result["doc_number"] is None and result["dob"] is None


def test_bilingual_passport_labels_and_pan_metadata_date():
    from document_fields import enrich_fields
    result = enrich_fields({}, {"text": "पासपोर्ट सं. / Passport No.: T7654321\nउपनाम / Surname: Joshi\n"
                            "दिया गया नाम / Given Name(s): Ira\nजन्मतिथि / Date of Birth: 14-JUL-1990"}, "Passport")
    assert result["name"] == "Ira Joshi" and result["dob"] == "1990-07-14"
    assert result["doc_number"]["number"] == "T7654321"
    result = enrich_fields({"dob": "2026-10-15"}, {"text": "PAN Verification Record\nDate of Verification\n15/10/2026"}, "PAN Card")
    assert result["dob"] is None


def test_aadhaar_masks_and_separate_vid():
    from document_fields import enrich_fields
    result = enrich_fields({}, {"text": "Aadhaar Card\nResident Name: Tara Kale\n"
                            "Aadhaar: •••• •••• 0123   VID: 3491 6827 4193 2806"}, "Aadhaar Card")
    assert result["name"] == "Tara Kale" and result["doc_number"]["number"] == "XXXXXXXX0123"


@pytest.mark.parametrize("entity, dob", [("P", "1994-05-27"), ("C", None)])
def test_pan_combined_date_only_maps_to_dob_for_an_individual(entity, dob):
    from document_fields import enrich_fields
    data = {"text": f"PAN Verification Record\nPAN No.: XXX{entity}X0000X\nDate of Birth / Incorporation: 27/05/1994"}
    assert enrich_fields({}, data, "PAN Card")["dob"] == dob


def test_unlabelled_personal_pan_with_wallet_footer(tmp_path):
    path = tmp_path / "pan.pdf"
    make_pdf(path, ["INCOME TAX DEPARTMENT", "GOVT OF INDIA", "TARA KALE", "ARUN KALE",
                    "04/03/2001", "Permanent Account Number", "XXXPK0000X",
                    "Downloaded from DigiLocker", "Downloaded on: 15/10/2026"])
    result = extract_fields(str(path), path.name, "PAN Card")
    assert (result["name"], result["father_name"], result["dob"]) == ("TARA KALE", "ARUN KALE", "2001-03-04")
    assert all(result["needsReview"][key] for key in ("name", "father_name", "dob"))

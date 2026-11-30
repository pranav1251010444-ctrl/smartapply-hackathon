"""Exercise the upload extractor on unseen synthetic column layouts as PDFs and PNGs.

Run from backend with python -m ml.eval.eval_column_forms. No uploads or sidecars.
"""
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

from ocr_extract import extract_fields
from test_ocr_accuracy import field_result, normalize


CASES = [
    ("10th Marksheet", "CBSE Class X", [
        ("Candidate Name", "Tara Kale"), ("Mother's Name", "Mira Kale"),
        ("Date of Birth", "04/03/2007"), ("Roll Number", "65273189")],
     {"name": "Tara Kale", "mother_name": "Mira Kale", "dob": "2007-03-04", "doc_number": "65273189"}),
    ("12th Marksheet", "Maharashtra State Board HSC", [
        ("Seat Number", "B568713"), ("Date of Birth", "21/09/2006"),
        ("Father's Name", "Vilas More"), ("Candidate Name", "Neha More")],
     {"name": "Neha More", "father_name": "Vilas More", "dob": "2006-09-21", "doc_number": "B568713"}),
    ("10th Marksheet", "CISCE ICSE Class X", [
        ("Date of Birth", "17/11/2008"), ("Unique ID", "7123456"),
        ("Student Name", "Reva Roy"), ("Father's Name", "Amal Roy")],
     {"name": "Reva Roy", "father_name": "Amal Roy", "dob": "2008-11-17", "doc_number": "7123456"}),
    ("Passport", "Passport", [
        ("Surname", "JOSHI"), ("Given Names", "IRA"),
        ("Passport No.", "T7654321"), ("Date of Birth", "27/05/1994")],
     {"name": "IRA JOSHI", "dob": "1994-05-27", "doc_number": "T7654321"}),
    ("Bank Passbook", "Bank Passbook", [
        ("Branch Name", "CENTRAL BRANCH"), ("Customer Name", "SHRI AMAN DAS"),
        ("A/C No.", "00120670954"), ("Date of Birth", "11/06/1990")],
     {"name": "AMAN DAS", "doc_number": "00120670954", "dob": "1990-06-11"}),
    ("Aadhaar Card", "Aadhaar", [
        ("Name", "Nina Kale"), ("Date of Birth", "14/07/1998"),
        ("Gender", "Female"), ("Year of Birth", "1998")],
     {"name": "Nina Kale", "dob": "1998-07-14", "gender": "Female"}),
]


def run():
    scores = {}
    with TemporaryDirectory() as directory:
        for index, (kind, title, cells, expected) in enumerate(CASES):
            pdf = Path(directory) / f"form-{index}.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page(width=560, height=325)
                page.insert_text((34, 36), "SYNTHETIC SAMPLE", fontsize=11)
                page.insert_text((34, 73), title, fontsize=16)
                for index_in_row in (0, 2):
                    top = 120 + index_in_row * 44
                    for label_row in (True, False):
                        for column in range(2):
                            value = cells[index_in_row + column][0 if label_row else 1]
                            page.insert_text((36 + column * (239 + index * 4), top if label_row else top + 23),
                                             value, fontsize=14 if label_row else 15)
                doc.save(pdf)
                page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(pdf.with_suffix(".png"))
            for path in (pdf, pdf.with_suffix(".png")):
                result = extract_fields(str(path), path.name, kind)
                if result.get("error_code"):
                    raise RuntimeError(result["error_code"])
                correct, total = scores.get(path.suffix, (0, 0))
                missed = [key for key, truth in expected.items()
                          if normalize(field_result(result, key)[0]) != normalize(truth)]
                scores[path.suffix] = correct + len(expected) - len(missed), total + len(expected)
                print(f"{title} {path.suffix}: missed {missed}", flush=True)
    return scores


if __name__ == "__main__":
    print(run())

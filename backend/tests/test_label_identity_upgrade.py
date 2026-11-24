import pytest
from document_fields import enrich_fields

@pytest.mark.parametrize('option,text,name,dob,number', [
 ('Aadhaar Card','UIDAI\nName\nRAVI KUMAR SHARMA\nDOB: 12/03/2005','RAVI KUMAR SHARMA','2005-03-12',None),
 ('Aadhaar Card','UIDAI\nRAVI KUMAR SHARMA DOB: 12/03/2005','RAVI KUMAR SHARMA','2005-03-12',None),
 ('10th Marksheet','SSC\nName of the Pupil: RAVI KUMAR SHARMA\nDate of Birth: 12/03/2005','RAVI KUMAR SHARMA','2005-03-12',None),
 ('12th Marksheet','HSC\nCandidate Surname and Name: SHARMA RAVI KUMAR','SHARMA RAVI KUMAR',None,None),
 ('Bank Passbook','Customer Name: MR. RAVI KUMAR SHARMA\nA/C No.: 001234567890\nDate of Issue: 12/03/2024','RAVI KUMAR SHARMA',None,'001234567890'),
 ('Passport','Surname\nSHARMA\nGiven Name(s)\nRAVI KUMAR\nPassport No.: A1234567\nDate of Birth: 12/03/2005','RAVI KUMAR SHARMA','2005-03-12','A1234567'),
])
def test_labels(option,text,name,dob,number):
 result=enrich_fields({}, {'text':text,'mean_confidence':95}, option)
 assert result['name']==name
 assert result['dob']==dob
 if number: assert result['doc_number']['number']==number

def test_bank_does_not_use_branch_name_or_cif():
 result=enrich_fields({'name':'WRONG BRANCH','dob':'2024-03-12'}, {'text':'Bank Passbook\nBranch Name: CENTRAL BRANCH\nCIF No: 123456789\nDate of Issue: 12/03/2024'}, 'Bank Passbook')
 assert result['name'] is None and result['dob'] is None and result['doc_number'] is None


def test_passport_column_labels():
 result=enrich_fields({}, {'text':'Passport\nSurname: SHARMA | Given Names: RAVI KUMAR\nPassport No.: A1234567 | DOB: 12/03/2005'}, 'Passport')
 assert result['name'] == 'RAVI KUMAR SHARMA'
 assert result['dob'] == '2005-03-12'
 assert result['doc_number']['number'] == 'A1234567'


def test_bank_conflicting_accounts_are_not_guessed():
 result=enrich_fields({}, {'text':'Bank Passbook\nAccount Holder Name: RAVI SHARMA\nAccount No.: 001234567890\nAccount No.: 009876543210'}, 'Bank Passbook')
 assert result['doc_number'] is None


def test_bank_columns_and_leading_zero():
 result=enrich_fields({}, {'text':'Bank Passbook\nAccount Holders Name: SMT. MAYA SHARMA | A/C No.: 001234567890\nDOB: 02/05/1990'}, 'Bank Passbook')
 assert result['name'] == 'MAYA SHARMA'
 assert result['doc_number']['number'] == '001234567890'
 assert result['dob'] == '1990-05-02'

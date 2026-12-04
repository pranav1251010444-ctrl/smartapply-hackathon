import { categories } from "../data/servicesData.js";

const aliases = {
  "Voter ID": ["voter", "voter card", "epic", "मतदाता पहचान पत्र", "मतदार ओळखपत्र", "वोटर आईडी"],
  "Aadhaar Card": ["aadhaar", "aadhar", "adhar", "आधार"],
  "PAN Card": ["pan", "पैन", "पॅन"],
  "Birth Certificate": ["birth cert", "जन्म प्रमाणपत्र", "जन्म दाखला"],
  "Death Certificate": ["death cert", "मृत्यु प्रमाणपत्र", "मृत्यू दाखला"],
  "Ration Card": ["ration", "रेशन कार्ड", "राशन कार्ड"],
  "Driving Licence": ["dl", "driving license", "learner licence", "learner license", "ड्राइविंग लाइसेंस", "वाहन परवाना"],
  Passport: ["पासपोर्ट", "पारपत्र"],
  "Vehicle Registration (RC)": ["rc", "vehicle registration", "आरसी"],
  "Vehicle Transfer / NOC": ["noc", "vehicle transfer", "एनओसी"],
  UPSC: ["civil services", "यूपीएससी", "युपीएससी"],
  "MHT-CET": ["mhtcet", "cet", "एमएचटी सीईटी"],
  JEE: ["jee main", "jee advanced", "जेईई"],
  NEET: ["neet ug", "नीट"],
  "PM-KISAN": ["pmkisan", "पीएम किसान"],
  "Ayushman Bharat": ["ayushman card", "pmjay", "आयुष्मान कार्ड"],
  "PM Awas Yojana": ["pmay", "आवास योजना"],
  "PM Ujjwala Yojana": ["pmuy", "ujjwala", "उज्ज्वला योजना"],
  "Scholarship Schemes": ["scholarship", "scholarships", "mahadbt", "nsp", "छात्रवृत्ति", "शिष्यवृत्ती", "महाडीबीटी"],
};

// Use government-run portals or official government guidance pages. Some
// schemes (such as ration cards) are state-run, so the national portal helps
// users find their own state's official service.
const officialPortals = {
  "Aadhaar Card": [{ title: "UIDAI · myAadhaar", url: "https://myaadhaar.uidai.gov.in/" }],
  "PAN Card": [{ title: "Income Tax Department · Apply for PAN", url: "https://www.incometaxindia.gov.in/en/tax-services/apply-for-pan" }],
  "Voter ID": [{ title: "Election Commission of India · Voters’ Service Portal", url: "https://voters.eci.gov.in/" }],
  "Birth Certificate": [{ title: "Civil Registration System · Government of India", url: "https://dc.crsorgi.gov.in/crs/" }],
  "Death Certificate": [{ title: "Civil Registration System · Government of India", url: "https://dc.crsorgi.gov.in/crs/" }],
  "Ration Card": [{ title: "National Food Security Portal · Find state services", url: "https://nfsa.gov.in/" }],
  "Driving Licence": [{ title: "Parivahan · Sarathi driving licence services", url: "https://sarathi.parivahan.gov.in/" }],
  Passport: [{ title: "Ministry of External Affairs · Passport Seva", url: "https://www.passportindia.gov.in/" }],
  "Vehicle Registration (RC)": [{ title: "Parivahan · Vahan vehicle services", url: "https://vahan.parivahan.gov.in/" }],
  "Vehicle Transfer / NOC": [{ title: "Parivahan · Vahan vehicle services", url: "https://vahan.parivahan.gov.in/" }],
  UPSC: [{ title: "UPSC · Online Applications", url: "https://upsconline.nic.in/" }],
  "MHT-CET": [{ title: "Maharashtra State CET Cell", url: "https://cetcell.mahacet.org/" }],
  JEE: [{ title: "National Testing Agency · JEE Main", url: "https://jeemain.nta.nic.in/" }],
  NEET: [{ title: "National Testing Agency · NEET", url: "https://neet.nta.nic.in/" }],
  "PM-KISAN": [{ title: "PM-KISAN · Government of India", url: "https://pmkisan.gov.in/" }],
  "Ayushman Bharat": [{ title: "National Health Authority · Beneficiary Portal", url: "https://beneficiary.nha.gov.in/" }],
  "PM Awas Yojana": [
    { title: "PMAY-Gramin · Government of India", url: "https://pmayg.nic.in/" },
    { title: "PMAY-Urban · Government of India", url: "https://pmay-urban.gov.in/" },
  ],
  "PM Ujjwala Yojana": [{ title: "Pradhan Mantri Ujjwala Yojana", url: "https://www.pmuy.gov.in/" }],
  "Scholarship Schemes": [
    { title: "National Scholarship Portal", url: "https://scholarships.gov.in/" },
    { title: "MahaDBT · Maharashtra", url: "https://mahadbt.maharashtra.gov.in/" },
  ],
};

function normalize(text) {
  return text.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, " ").trim();
}

function findMentionedService(input, translate) {
  const normalizedInput = ` ${normalize(input)} `;
  const candidates = [];

  for (const category of categories) {
    for (const { name } of category.services) {
      const names = [name, ...["hi", "mr"].map(language => translate(name, language)), ...(aliases[name] ?? [])];
      for (const candidate of names) {
        const normalizedCandidate = normalize(candidate);
        if (normalizedCandidate && normalizedInput.includes(` ${normalizedCandidate} `)) {
          candidates.push({ name, length: normalizedCandidate.length });
        }
      }
    }
  }

  return candidates.sort((a, b) => b.length - a.length)[0]?.name ?? null;
}

export function resolveChatServiceIntent(input, translate) {
  const normalized = normalize(input);
  const openCommand = normalized.match(/^(?:open (?:the )?(.+)|(.+) (?:खोलो|खोलें|खोलिए|उघडा|उघड))$/u);
  const mentioned = findMentionedService(openCommand ? (openCommand[1] ?? openCommand[2]) : input, translate);
  if (!mentioned) return null;
  return { service: mentioned, openDirectly: Boolean(openCommand) };
}

export function getOfficialPortals(service) {
  return officialPortals[service] ?? [{ title: "National Portal of India · Government Services", url: "https://services.india.gov.in/" }];
}

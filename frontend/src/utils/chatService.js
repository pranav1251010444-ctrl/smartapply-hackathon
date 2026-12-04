import { categories } from "../data/servicesData.js";

const aliases = {
  "Voter ID": ["voter", "voter card", "epic", "मतदाता पहचान पत्र", "मतदार ओळखपत्र"],
  "Aadhaar Card": ["aadhaar", "aadhar", "adhar", "आधार"],
  "PAN Card": ["pan", "पैन", "पॅन"],
  "Birth Certificate": ["birth cert", "जन्म प्रमाणपत्र", "जन्म दाखला"],
  "Death Certificate": ["death cert", "मृत्यु प्रमाणपत्र", "मृत्यू दाखला"],
  "Ration Card": ["ration", "राशन कार्ड", "रेशन कार्ड"],
  "Driving Licence": ["dl", "driving license", "learner licence", "learner license", "ड्राइविंग लाइसेंस", "वाहन परवाना"],
  "Passport": ["पासपोर्ट", "पारपत्र"],
  "Vehicle Registration (RC)": ["rc", "vehicle registration", "आरसी"],
  "Vehicle Transfer / NOC": ["noc", "vehicle transfer", "एनओसी"],
  "UPSC": ["civil services", "यूपीएससी", "युपीएससी"],
  "MHT-CET": ["mhtcet", "cet", "एमएचटी सीईटी"],
  "JEE": ["jee main", "jee advanced", "जेईई"],
  "NEET": ["neet ug", "नीट"],
  "PM-KISAN": ["pmkisan", "पीएम किसान"],
  "Ayushman Bharat": ["ayushman card", "pmjay", "आयुष्मान कार्ड"],
  "PM Awas Yojana": ["pmay", "आवास योजना"],
  "PM Ujjwala Yojana": ["pmuy", "ujjwala", "उज्ज्वला योजना"],
  "Scholarship Schemes": ["scholarship", "scholarships", "mahadbt", "nsp", "छात्रवृत्ति", "शिष्यवृत्ती", "महाडीबीटी"],
};

function normalize(text) {
  return text.normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, " ").trim();
}

export function matchChatService(input, translate) {
  const command = normalize(input).match(/^(?:open (?:the )?(.+)|(.+) (?:खोलो|खोलें|खोलिए|उघडा|उघड))$/u);
  if (!command) return null;
  const query = (command[1] ?? command[2]).replace(/ (?:page|checklist)$/, "");
  for (const category of categories) {
    for (const { name } of category.services) {
      const names = [name, ...["hi", "mr"].map(language => translate(name, language)), ...(aliases[name] ?? [])];
      if (names.some(candidate => normalize(candidate) === query)) return name;
    }
  }
  return null;
}

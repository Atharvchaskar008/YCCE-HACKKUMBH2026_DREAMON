/**
 * Marathi, Hindi and English for DREAMON Field.
 *
 * In the Central India tiger landscape the working languages are Marathi and
 * Hindi. English is the language of the forms, not of the people filling them
 * in, so this is the single biggest accessibility barrier in the project - a
 * bigger one than any amount of layout work.
 *
 * Two rules this file holds to:
 *
 *   No sentence is assembled by joining fragments. A phrase order that reads
 *   naturally in English frequently does not in Marathi, so every sentence is
 *   a whole string, even where that repeats a word.
 *
 *   Icons sit BESIDE words, never instead of them. An icon alone is ambiguous
 *   and the ambiguity falls hardest on the reader with the least context.
 *
 * TRANSLATION STATUS - read before shipping:
 *   The Marathi and Hindi below were written for this project and have NOT
 *   been checked by a native speaker. The incident categories matter most:
 *   those are the words the job is done in, and a wrong one makes a report
 *   useless to whoever reads it. Anything marked REVIEW in the notes below
 *   should be confirmed with a Marathi-speaking forest officer before this
 *   is put in front of a real beat guard.
 */

export const STRINGS = {
  en: {
    code: "EN",
    nativeName: "English",
    appTitle: "DREAMON Field",
    tabs: { report: "Report", here: "Here", watch: "Watch", queue: "Queue" },
    reportTitle: "What did you find?",
    reportLede: "Tap one. It is saved on this phone straight away, with or without a signal.",
    kinds: {
      pugmark: "Pugmark", carcass: "Dead animal", snare: "Snare or trap",
      conflict: "Conflict with people", felling: "Tree felling", fire: "Fire",
      sighting: "Live sighting", other: "Something else",
    },
    addNote: "Add a note (optional)",
    notePlaceholder: "Anything else worth recording",
    save: "Save this report",
    locating: "Finding your location...",
    noLocation: "Location not available - the report is saved without it",
    hereTitle: "Where you are",
    hereLede: "What the habitat model says about this place.",
    suitability: "Habitat suitability here",
    recordsNearby: "Tiger records in this cell",
    cellUnknown: "Never surveyed",
    cellUnknownWhy:
      "No suitability was measured here. That is not the same as poor habitat - it means nobody has looked.",
    outside: "You are outside the mapped area",
    outsideWhy:
      "The map covers the Central India tiger landscape. Your reports are still saved.",
    bandGood: "Good habitat", bandMarginal: "Marginal habitat", bandPoor: "Poor habitat",
    watchTitle: "Watch on your beat",
    watchLede:
      "Places the models flag. A weak link is a patch that, if lost, cuts the forest network in two.",
    noRecordYet: "no record yet",
    queueTitle: "Your reports",
    queueLede: "Everything you recorded, and whether it has been sent.",
    pending: "Waiting to send",
    sent: "Sent",
    nothingYet: "No reports yet. Anything you record appears here.",
    offline: "No signal - reports are being kept on this phone",
    mapLegend: "Darker green is better habitat. Hatched cells were never surveyed - that is not the same as poor habitat. The red dot is you.",
  },

  mr: {
    code: "मर",
    nativeName: "मराठी",
    appTitle: "ड्रीमॉन फील्ड",
    tabs: { report: "नोंद", here: "इथे", watch: "लक्ष", queue: "यादी" },
    reportTitle: "तुम्हाला काय आढळले?",
    reportLede: "एक निवडा. नेटवर्क असो वा नसो, ते लगेच या फोनमध्ये जतन होते.",
    kinds: {
      // REVIEW: these are the words the job is done in. Confirm each with a
      // Marathi-speaking forest officer before field use.
      pugmark: "ठसा", carcass: "मृत प्राणी", snare: "सापळा",
      conflict: "मानव-वन्यजीव संघर्ष", felling: "वृक्षतोड", fire: "वणवा",
      sighting: "प्रत्यक्ष दर्शन", other: "इतर काही",
    },
    addNote: "टीप जोडा (ऐच्छिक)",
    notePlaceholder: "नोंद करण्यासारखे आणखी काही",
    save: "ही नोंद जतन करा",
    locating: "तुमचे ठिकाण शोधत आहे...",
    noLocation: "ठिकाण मिळाले नाही - नोंद ठिकाणाशिवाय जतन झाली आहे",
    hereTitle: "तुम्ही इथे आहात",
    hereLede: "या ठिकाणाबद्दल अधिवास प्रारूप काय सांगते.",
    suitability: "इथली अधिवास योग्यता",
    recordsNearby: "या भागातील वाघांच्या नोंदी",
    cellUnknown: "सर्वेक्षण झालेले नाही",
    cellUnknownWhy:
      "इथे योग्यता मोजलेली नाही. याचा अर्थ अधिवास वाईट आहे असा नाही - कोणी पाहणी केलेली नाही एवढाच.",
    outside: "तुम्ही नकाशाच्या बाहेर आहात",
    outsideWhy:
      "नकाशा मध्य भारतातील वाघांच्या प्रदेशापुरता आहे. तुमच्या नोंदी तरीही जतन होतात.",
    bandGood: "चांगला अधिवास", bandMarginal: "सीमांत अधिवास", bandPoor: "कमकुवत अधिवास",
    watchTitle: "तुमच्या बीटवर लक्ष ठेवा",
    watchLede:
      "प्रारूपाने सुचवलेली ठिकाणे. कमकुवत दुवा म्हणजे असा भाग, जो गेल्यास जंगलाचे जाळे दोन भागात तुटते.",
    noRecordYet: "अजून नोंद नाही",
    queueTitle: "तुमच्या नोंदी",
    queueLede: "तुम्ही नोंदवलेले सर्व, आणि ते पाठवले गेले का.",
    pending: "पाठवण्याच्या प्रतीक्षेत",
    sent: "पाठवले",
    nothingYet: "अजून नोंदी नाहीत. तुम्ही नोंदवलेले इथे दिसेल.",
    offline: "नेटवर्क नाही - नोंदी या फोनमध्ये ठेवल्या जात आहेत",
    mapLegend: "गडद हिरवा म्हणजे चांगला अधिवास. तिरक्या रेषांचे भाग कधीही तपासले गेले नाहीत - म्हणजे अधिवास वाईट आहे असे नाही. लाल ठिपका तुम्ही आहात.",
  },

  hi: {
    code: "हि",
    nativeName: "हिन्दी",
    appTitle: "ड्रीमॉन फ़ील्ड",
    tabs: { report: "दर्ज", here: "यहाँ", watch: "निगरानी", queue: "सूची" },
    reportTitle: "आपको क्या मिला?",
    reportLede: "एक चुनें। नेटवर्क हो या न हो, यह तुरंत इसी फ़ोन में सहेजा जाता है।",
    kinds: {
      // REVIEW: confirm with a Hindi-speaking forest officer before field use.
      pugmark: "पगमार्क", carcass: "मृत पशु", snare: "फंदा",
      conflict: "मानव-वन्यजीव संघर्ष", felling: "पेड़ कटाई", fire: "आग",
      sighting: "प्रत्यक्ष दर्शन", other: "कुछ और",
    },
    addNote: "टिप्पणी जोड़ें (वैकल्पिक)",
    notePlaceholder: "दर्ज करने योग्य और कुछ",
    save: "यह रिपोर्ट सहेजें",
    locating: "आपका स्थान खोजा जा रहा है...",
    noLocation: "स्थान उपलब्ध नहीं - रिपोर्ट बिना स्थान के सहेजी गई",
    hereTitle: "आप यहाँ हैं",
    hereLede: "इस जगह के बारे में आवास मॉडल क्या कहता है।",
    suitability: "यहाँ की आवास उपयुक्तता",
    recordsNearby: "इस क्षेत्र में बाघ के रिकॉर्ड",
    cellUnknown: "सर्वेक्षण नहीं हुआ",
    cellUnknownWhy:
      "यहाँ उपयुक्तता मापी नहीं गई। इसका मतलब खराब आवास नहीं - बस किसी ने देखा नहीं।",
    outside: "आप मानचित्र क्षेत्र के बाहर हैं",
    outsideWhy:
      "मानचित्र मध्य भारत के बाघ क्षेत्र तक सीमित है। आपकी रिपोर्ट फिर भी सहेजी जाती है।",
    bandGood: "अच्छा आवास", bandMarginal: "सीमांत आवास", bandPoor: "कमज़ोर आवास",
    watchTitle: "अपनी बीट पर निगरानी",
    watchLede:
      "मॉडल द्वारा चिह्नित जगहें। कमज़ोर कड़ी वह हिस्सा है, जिसके खोने पर जंगल का जाल दो हिस्सों में बँट जाता है।",
    noRecordYet: "अभी कोई रिकॉर्ड नहीं",
    queueTitle: "आपकी रिपोर्टें",
    queueLede: "आपने जो दर्ज किया, और वह भेजा गया या नहीं।",
    pending: "भेजने की प्रतीक्षा में",
    sent: "भेजा गया",
    nothingYet: "अभी कोई रिपोर्ट नहीं। आप जो दर्ज करेंगे वह यहाँ दिखेगा।",
    offline: "नेटवर्क नहीं - रिपोर्टें इसी फ़ोन में रखी जा रही हैं",
    mapLegend: "गहरा हरा यानी बेहतर आवास. तिरछी रेखाओं वाले हिस्से कभी सर्वेक्षित नहीं हुए - इसका मतलब खराब आवास नहीं। लाल बिंदु आप हैं।",
  },
};

export const LANGS = Object.keys(STRINGS);

/** Device locale first, then English. A guard should not have to find a
 *  setting before the app is usable. */
export function initialLanguage() {
  const saved = localStorage.getItem("dreamon.field.lang");
  if (saved && STRINGS[saved]) return saved;
  for (const tag of navigator.languages || [navigator.language || "en"]) {
    const base = String(tag).toLowerCase().split("-")[0];
    if (STRINGS[base]) return base;
  }
  return "en";
}

"""Compliance Guard settings. Change values here, nowhere else."""
MODEL = "claude-opus-5-5"
EFFORT = "low"

# Fund houses, brokers, insurers and banks a FinSight answer must never name (ADR-0005). Lower case.
BLOCKLIST = [
    "sbi mutual", "hdfc", "icici", "axis", "kotak", "nippon", "aditya birla", "uti", "mirae", "parag parikh",
    "ppfas", "dsp", "tata mutual", "quant mutual", "motilal", "franklin", "invesco", "edelweiss", "canara robeco",
    "bandhan", "sundaram", "hsbc mutual", "baroda bnp", "lic", "zerodha", "groww", "upstox", "kuvera", "paytm money",
    "angel one", "smallcase", "bajaj", "star health", "max life", "policybazaar", "nifty bees", "niftybees",
]

ESCALATION = {
    "en": "This asks which product to choose, and FinSight only explains your own numbers. For advice on a specific "
          "fund, stock, policy or loan, speak to a SEBI-registered investment adviser (search the list at sebi.gov.in).",
    "hi": "यह सवाल किसी खास प्रोडक्ट को चुनने के बारे में है, और FinSight सिर्फ आपके अपने आँकड़े समझाता है। किसी फंड, शेयर, "
          "पॉलिसी या लोन पर सलाह के लिए SEBI-पंजीकृत निवेश सलाहकार से बात करें (सूची sebi.gov.in पर है)।",
}

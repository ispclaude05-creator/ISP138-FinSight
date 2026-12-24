"""Hindi (Devanagari), Hinglish (Roman) and mixed questions give exactly what their English twin gives: the same reading,
the same updates, the same engine result and the same figures in the reply. Offline rules only (no Sarvam, no Claude).
CORPUS was used to build the phrase list (29/55 before). HELDOUT was written afterwards and, before the general fixes it
prompted, 22/30 were read the same and 21/30 also had the same figures in the reply (see the audit doc). Synthetic questions about the synthetic audit statement."""
import pytest

from test_audit_2026_12 import NUM, audit_chat

CORPUS = [
 # salary
 ("मेरी सैलरी 70000 है", "My salary is 70000"), ("meri salary 70000 hai", "My salary is 70000"),
 ("मेरी take-home salary 70,000 है", "My salary is 70000"), ("mujhe har mahine 70k milte hain", "My salary is 70000"),
 ("मेरी तनख्वाह 70 हज़ार है", "My salary is 70000"),
 # rent
 ("मेरा किराया 18000 है", "My rent is 18000"), ("mera rent 18k hai", "My rent is 18000"), ("main 18000 kiraya deta hoon", "My rent is 18000"),
 ("मैं हर महीने 18 हज़ार रुपये किराया देता हूँ", "My rent is 18000"),
 # family
 ("मैं हर महीने घर 8000 भेजता हूँ", "I send 8000 home every month"), ("main ghar pe 8000 bhejta hoon har mahine", "I send 8000 home every month"),
 ("मैं मम्मी-पापा को 8000 भेजती हूँ", "I send 8000 home every month"),
 # EMI
 ("मेरी EMI 6500 है", "My EMI is 6500"), ("meri bike loan ki emi 6500 hai", "My EMI is 6500"),
 # SIP
 ("मेरी SIP 5000 की है", "My SIP is 5000"), ("main har mahine 5000 ki SIP karta hoon", "My SIP is 5000"),
 ("मैं कोई SIP नहीं करता", "I don't have a SIP"), ("meri koi sip nahi hai", "I don't have a SIP"),
 # emergency savings
 ("मेरे पास इमरजेंसी के लिए 50000 बचत है", "I have 50000 saved for emergencies"), ("emergency ke liye 50000 rakhe hain", "I have 50000 saved for emergencies"),
 # spending questions
 ("पिछले महीने खाने पर कितना खर्च हुआ?", "How much did I spend on food last month?"), ("last month food pe kitna kharcha hua?", "How much did I spend on food last month?"),
 ("मेरे सबसे बड़े खर्च कौन से हैं?", "What are my biggest expenses?"), ("mera sabse bada kharcha kya hai?", "What are my biggest expenses?"),
 ("हर महीने कौन से भुगतान होते हैं?", "What are my recurring payments?"), ("mere recurring payments kaun se hain?", "What are my recurring payments?"),
 # overview / safe to spend / emergency
 ("क्या मैं बहुत ज़्यादा खर्च कर रहा हूँ?", "Am I spending too much?"), ("kya main zyada kharch kar raha hoon?", "Am I spending too much?"),
 ("इस महीने मैं कितना खर्च कर सकता हूँ?", "How much can I safely spend this month?"), ("is mahine kitna safely kharch kar sakta hoon?", "How much can I safely spend this month?"),
 ("मैं हर महीने कितना बचा सकता हूँ?", "How much can I save every month?"), ("har mahine kitna bacha sakta hoon?", "How much can I save every month?"),
 ("क्या मैं इमरजेंसी के लिए तैयार हूँ?", "Am I prepared for an emergency?"), ("kya mera emergency fund kaafi hai?", "Am I prepared for an emergency?"),
 # what-ifs
 ("अगर मेरी सैलरी 10000 बढ़ जाए तो?", "What if my salary increases by ₹10,000?"), ("agar salary 10k badh jaye to kya hoga?", "What if my salary increases by ₹10,000?"),
 ("अगर किराया 6 महीने के लिए 5000 बढ़ जाए तो?", "What if my rent increases by ₹5,000 for 6 months?"), ("agar rent 6 mahine ke liye 5000 badh jaye?", "What if my rent increases by ₹5,000 for 6 months?"),
 ("अगर मैं घर 3000 ज़्यादा भेजूँ तो?", "What if I send ₹3000 more home every month?"), ("agar main ghar 3000 zyada bhejun to?", "What if I send ₹3000 more home every month?"),
 ("अगर मैं 20 लाख का होम लोन लूँ तो?", "What if I take a home loan of ₹20 lakh?"), ("agar main 20 lakh ka home loan loon to?", "What if I take a home loan of ₹20 lakh?"),
 ("अगर मैं 6 महीने SIP रोक दूँ तो?", "What if I stop my SIP for six months?"), ("agar main SIP 6 mahine ke liye band kar doon?", "What if I stop my SIP for six months?"),
 # goals
 ("अपने लक्ष्यों के लिए मुझे हर महीने कितना बचाना चाहिए?", "How much should I save every month for my goals?"),
 ("goals ke liye har mahine kitna bachana chahiye?", "How much should I save every month for my goals?"),
 ("मैं दो साल में 6 लाख की कार खरीदना चाहता हूँ", "I want to buy a car worth ₹6 lakh in two years"),
 ("main 2 saal mein 6 lakh ki car lena chahta hoon", "I want to buy a car worth ₹6 lakh in two years"),
 # unsupported / product advice / tax / insurance (must not be answered as advice)
 ("मुझे कौन सा म्यूचुअल फंड लेना चाहिए?", "Which mutual fund should I buy?"), ("kaunsa stock kharidun?", "Which stock should I buy?"),
 ("kya mujhe small cap fund mein invest karna chahiye?", "Should I invest in a small cap fund?"),
 ("मुझे कौन सी टर्म इंश्योरेंस पॉलिसी लेनी चाहिए?", "Which term insurance policy should I buy?"),
 ("kya mujhe HDFC ka share lena chahiye?", "Should I buy HDFC shares?"),
 ("80C में टैक्स कैसे बचाऊँ?", "How do I save tax under 80C?"), ("old regime ya new regime, mere liye kaunsa better hai?", "Which tax regime is better for me?"),
]

HELDOUT = [
 ("मेरा वेतन 52000 रुपये है", "My salary is 52000"), ("meri tankhwah 52 hazar hai", "My salary is 52000"),
 ("मुझे हर महीने 52000 मिलते हैं", "My salary is 52000"), ("hamara ghar ka kiraya 15000 hai", "My rent is 15000"),
 ("मेरे घर का किराया 15 हज़ार है", "My rent is 15000"), ("मैं अपने माता-पिता को हर महीने 6000 भेजता हूँ", "I send 6000 home every month"),
 ("main parents ko 6000 bhejti hoon", "I send 6000 home every month"), ("मेरी कार लोन की EMI 9000 है", "My EMI is 9000"),
 ("car loan ki emi 9000 jaati hai", "My EMI is 9000"), ("मेरी 3000 की SIP चल रही है", "My SIP is 3000"),
 ("emergency ke liye 1 lakh bachaye hain", "I have 100000 saved for emergencies"),
 ("मैंने इमरजेंसी के लिए 1 लाख रखे हैं", "I have 100000 saved for emergencies"),
 ("सितंबर में किराने पर कितना खर्च हुआ?", "How much did I spend on groceries in September?"),
 ("september mein groceries pe kitna kharcha hua?", "How much did I spend on groceries in September?"),
 ("mere sabse bade kharche kaun se hain?", "What are my biggest expenses?"),
 ("क्या मेरा खर्च ज़्यादा है?", "Am I spending too much?"), ("mera kharcha zyada toh nahi?", "Am I spending too much?"),
 ("इस महीने कितना खर्च करना सुरक्षित है?", "How much can I safely spend this month?"),
 ("har mahine kitni bachat ho sakti hai?", "How much can I save every month?"),
 ("अगर मेरी सैलरी 15% बढ़ जाए तो?", "What if my salary increases by 15%?"), ("agar meri salary 5000 kam ho jaye to?", "What if my salary decreases by 5000?"),
 ("अगर किराया 3 महीने के लिए 2000 बढ़े तो?", "What if my rent increases by 2000 for 3 months?"),
 ("agar main 15 lakh ka home loan lun to kya hoga?", "What if I take a home loan of ₹15 lakh?"),
 ("अगर मैं परिवार को 2000 और भेजूँ तो?", "What if I send ₹2000 more home every month?"),
 ("मैं 3 साल में 4 लाख की बाइक खरीदना चाहता हूँ", "I want to buy a bike worth ₹4 lakh in three years"),
 ("kya mujhe gold ETF kharidna chahiye?", "Should I buy a gold ETF?"), ("कौन सा शेयर खरीदूँ?", "Which share should I buy?"),
 ("mujhe kaunsi health insurance policy leni chahiye?", "Which health insurance policy should I buy?"),
 ("क्या मुझे ELSS में निवेश करना चाहिए?", "Should I invest in ELSS?"), ("section 80C mein kitna tax bachega?", "How much tax will I save under section 80C?"),
]


def _seen(r):
    goal = (r.get("goal_update") or {}).get("goal") or {}
    engine = {k: v for k, v in (r["engine"] or {}).items() if k != "notes_hi"}
    return r["kind"], [(u["field"], u["value"], u["source"], u["status"]) for u in r["updates"]], engine, goal.get("target_amount"), goal.get("target_date")


@pytest.mark.parametrize("variant,english", CORPUS + HELDOUT, ids=[v for v, _ in CORPUS + HELDOUT])
def test_same_question_same_answer_in_english_and_hindi(variant, english):
    hi, en = audit_chat("hi").say(variant), audit_chat("en").say(english)
    assert _seen(hi) == _seen(en)
    assert sorted(NUM.findall(hi["reply"])) == sorted(NUM.findall(en["reply"]))   # identical figures in the wording
    if en["kind"] == "advice":
        assert "SEBI-पंजीकृत" in hi["reply"] and not hi["engine"]


def test_a_6_month_change_reads_the_amount_not_the_duration():
    # was: "for 6 months ... by 5000" modelled a ₹6 rent rise (first number taken as the amount)
    for q in ["What if for 6 months my rent increases by 5000?", "अगर किराया 6 महीने के लिए 5000 बढ़ जाए तो?"]:
        assert audit_chat("en").say(q)["engine"]["params"] == {"changes": {"rent": 5000.0}, "for_months": 6}

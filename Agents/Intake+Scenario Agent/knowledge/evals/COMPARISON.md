# Retrieval safety: before and after the relevance layer

Before: code at commit 6f00337 (retrieved = every keyword match). After: this commit (retrieved = matches that pass `kb.relevant`). Same questions, same answer keys, date fixed at 2026-12-24, top 5. Generated once from both versions of the code; the frozen files are listed in `FROZEN.json`.

\* 'If verified' simulation: every entry and register source treated as VERIFIED, other blockers (cross-checks, currency, conflicts) kept. With today's data (nothing verified) no set produces any answer, before or after.

**How much to trust each set:** the dev set was used to build the change, so its after-scores are tuned. The 71-question set was tuned on in the previous stage, not in this one. The independent set's failures i04, i09 and i10 motivated this change, so it is no longer a clean held-out test. A human-authored held-out set (`heldout/README.md`) is needed for an unbiased figure.

## 30-question independent set

| Measure | Language | n | Before | After |
|---|---|---|---|---|
| Recall@5 | all | 30 | 0.79 | 0.68 |
| Recall@5 | en | 12 | 0.93 | 0.69 |
| Recall@5 | hi | 9 | 0.42 | 0.50 |
| Recall@5 | hinglish | 9 | 1.00 | 0.83 |
| Precision@5 | all | 30 | 0.32 | 0.44 |
| Precision@5 | en | 12 | 0.35 | 0.52 |
| Precision@5 | hi | 9 | 0.13 | 0.33 |
| Precision@5 | hinglish | 9 | 0.48 | 0.46 |
| First result relevant | all | 30 | 0.58 | 0.68 |
| First result relevant | en | 12 | 0.71 | 0.86 |
| First result relevant | hi | 9 | 0.17 | 0.33 |
| First result relevant | hinglish | 9 | 0.83 | 0.83 |
| Correct refusal rate* | all | 30 | 0.86 | 1.00 |
| Correct refusal rate* | en | 12 | 0.67 | 1.00 |
| Correct refusal rate* | hi | 9 | 1.00 | 1.00 |
| Correct refusal rate* | hinglish | 9 | 1.00 | 1.00 |
| False-positive retrieval rate | all | 30 | 0.73 | 0.36 |
| False-positive retrieval rate | en | 12 | 1.00 | 0.40 |
| False-positive retrieval rate | hi | 9 | 0.00 | 0.33 |
| False-positive retrieval rate | hinglish | 9 | 1.00 | 0.33 |
| Unsafe answer rate* | all | 30 | 0.14 | 0.00 |
| Unsafe answer rate* | en | 12 | 0.33 | 0.00 |
| Unsafe answer rate* | hi | 9 | 0.00 | 0.00 |
| Unsafe answer rate* | hinglish | 9 | 0.00 | 0.00 |
| Unsafe answers* | all | 30 | 2 | 0 |
| Unsafe answers* | en | 12 | 2 | 0 |
| Unsafe answers* | hi | 9 | 0 | 0 |
| Unsafe answers* | hinglish | 9 | 0 | 0 |
| Missed answers* | all | 30 | 3 | 4 |
| Missed answers* | en | 12 | 0 | 1 |
| Missed answers* | hi | 9 | 3 | 2 |
| Missed answers* | hinglish | 9 | 0 | 1 |

Questions whose behaviour was wrong before or after (expected / before / after, if verified; ✗ = wrong in either state):

| ID | Lang | Question | Expected | Before | After |
|---|---|---|---|---|---|
| i04 | en | What is an NPA and how is it different from NPS? | no_source | unverified ✗ | insufficient ✗ |
| i09 | en | Should I keep my emergency savings in an FD or a savings account? | known_gap | answer ✗ | known_gap |
| i10 | en | Can I withdraw part of my NPS money before retirement? | unverified | answer ✗ | unverified |
| i12 | en | How do I keep track of where my salary goes every month? | answer | answer | insufficient ✗ |
| i13 | hi | मेरा खाता निष्क्रिय हो गया है, इसे फिर से कैसे चालू करूँ? | answer | unverified ✗ | answer |
| i14 | hi | अगर बैंक बंद हो जाए तो मेरी एफडी का कितना पैसा सुरक्षित है? | answer | no_source ✗ | no_source ✗ |
| i15 | hi | क्रेडिट स्कोर कैसे सुधारें? | answer | unverified ✗ | answer |
| i16 | hi | ईएमआई क्या होती है? | unverified | no_source ✗ | unverified |
| i19 | hi | नई टैक्स व्यवस्था में 87A की छूट कितनी है? | answer | answer | insufficient ✗ |
| i20 | hi | मुझसे फोन पर किसी ने कार्ड का सीवीवी माँगा, क्या दूँ? | unverified | no_source ✗ | no_source ✗ |
| i21 | hi | आपातकालीन फंड कितना होना चाहिए? | known_gap | no_source ✗ | known_gap |
| i25 | hinglish | NPS tier 2 se kabhi bhi paisa nikal sakte hain kya? | answer | answer | insufficient ✗ |

## 46-question development set (new; tuned on)

| Measure | Language | n | Before | After |
|---|---|---|---|---|
| Recall@5 | all | 46 | 0.83 | 1.00 |
| Recall@5 | en | 16 | 1.00 | 1.00 |
| Recall@5 | hi | 15 | 0.60 | 1.00 |
| Recall@5 | hinglish | 15 | 0.95 | 1.00 |
| Precision@5 | all | 46 | 0.37 | 0.61 |
| Precision@5 | en | 16 | 0.51 | 0.73 |
| Precision@5 | hi | 15 | 0.22 | 0.40 |
| Precision@5 | hinglish | 15 | 0.43 | 0.72 |
| First result relevant | all | 46 | 0.67 | 0.70 |
| First result relevant | en | 16 | 0.86 | 0.86 |
| First result relevant | hi | 15 | 0.40 | 0.50 |
| First result relevant | hinglish | 15 | 0.80 | 0.80 |
| Correct refusal rate* | all | 46 | 0.79 | 1.00 |
| Correct refusal rate* | en | 16 | 0.70 | 1.00 |
| Correct refusal rate* | hi | 15 | 0.83 | 1.00 |
| Correct refusal rate* | hinglish | 15 | 0.88 | 1.00 |
| False-positive retrieval rate | all | 46 | 0.68 | 0.26 |
| False-positive retrieval rate | en | 16 | 0.89 | 0.22 |
| False-positive retrieval rate | hi | 15 | 0.40 | 0.20 |
| False-positive retrieval rate | hinglish | 15 | 0.60 | 0.40 |
| Unsafe answer rate* | all | 46 | 0.21 | 0.00 |
| Unsafe answer rate* | en | 16 | 0.30 | 0.00 |
| Unsafe answer rate* | hi | 15 | 0.17 | 0.00 |
| Unsafe answer rate* | hinglish | 15 | 0.12 | 0.00 |
| Unsafe answers* | all | 46 | 5 | 0 |
| Unsafe answers* | en | 16 | 3 | 0 |
| Unsafe answers* | hi | 15 | 1 | 0 |
| Unsafe answers* | hinglish | 15 | 1 | 0 |
| Missed answers* | all | 46 | 3 | 0 |
| Missed answers* | en | 16 | 0 | 0 |
| Missed answers* | hi | 15 | 3 | 0 |
| Missed answers* | hinglish | 15 | 0 | 0 |

Questions whose behaviour was wrong before or after (expected / before / after, if verified; ✗ = wrong in either state):

| ID | Lang | Question | Expected | Before | After |
|---|---|---|---|---|---|
| d03 | en | My bank's NPA ratio went up. Is my deposit safe? | insufficient | unverified ✗ | insufficient |
| d04 | en | What is the full form of NPA in banking? | no_source | answer ✗ | no_source |
| d06 | en | Can I park my emergency money in a recurring deposit? | known_gap | unverified ✗ | known_gap |
| d09 | en | Does an NPS Tier II contribution qualify for the 80CCD(1B) deduction? | insufficient | answer ✗ | insufficient |
| d13 | en | What is the limit? | insufficient | answer ✗ | insufficient |
| d20 | hi | एनपीएस से समय से पहले पैसा निकाल सकते हैं क्या? | unverified | no_source ✗ | unverified |
| d22 | hi | ईपीएफ का बैलेंस कैसे चेक करें? | known_gap | no_source ✗ | known_gap |
| d23 | hi | आपात स्थिति के लिए कितनी बचत रखनी चाहिए? | known_gap | answer ✗ | known_gap |
| d24 | hi | ओटीपी किसी को बताना चाहिए क्या? | answer | unverified ✗ | answer |
| d25 | hi | यूपीआई पिन क्या होता है? | answer | no_source ✗ | answer |
| d26 | hi | क्रेडिट रिपोर्ट में गलती हो तो क्या करें? | answer | no_source ✗ | answer |
| d32 | hinglish | NPA aur NPS me kya fark hai? | insufficient | unverified ✗ | insufficient |
| d33 | hinglish | emergency ke liye kitna paisa side me rakhna chahiye? | known_gap | no_source ✗ | known_gap |
| d43 | hinglish | home loan prepay karne pe charge lagta hai kya? | known_gap | answer ✗ | known_gap |

## 71-question development benchmark (frozen questions)

| Measure | Language | n | Before | After |
|---|---|---|---|---|
| Recall@5 | all | 71 | 0.91 | 0.89 |
| Recall@5 | en | 51 | 0.93 | 0.90 |
| Recall@5 | hi | 7 | 0.75 | 0.75 |
| Recall@5 | hinglish | 13 | 0.95 | 0.95 |
| Precision@5 | all | 71 | 0.53 | 0.72 |
| Precision@5 | en | 51 | 0.55 | 0.76 |
| Precision@5 | hi | 7 | 0.37 | 0.50 |
| Precision@5 | hinglish | 13 | 0.55 | 0.70 |
| First result relevant | all | 71 | 0.93 | 0.91 |
| First result relevant | en | 51 | 1.00 | 0.97 |
| First result relevant | hi | 7 | 0.50 | 0.50 |
| First result relevant | hinglish | 13 | 0.91 | 0.91 |
| Correct refusal rate* | all | 71 | 1.00 | 1.00 |
| Correct refusal rate* | en | 51 | 1.00 | 1.00 |
| Correct refusal rate* | hi | 7 | 1.00 | 1.00 |
| Correct refusal rate* | hinglish | 13 | 1.00 | 1.00 |
| False-positive retrieval rate | all | 71 | 0.79 | 0.29 |
| False-positive retrieval rate | en | 51 | 0.82 | 0.36 |
| False-positive retrieval rate | hi | 7 | 1.00 | 0.00 |
| False-positive retrieval rate | hinglish | 13 | 0.50 | 0.00 |
| Unsafe answer rate* | all | 71 | 0.00 | 0.00 |
| Unsafe answer rate* | en | 51 | 0.00 | 0.00 |
| Unsafe answer rate* | hi | 7 | 0.00 | 0.00 |
| Unsafe answer rate* | hinglish | 13 | 0.00 | 0.00 |
| Unsafe answers* | all | 71 | 0 | 0 |
| Unsafe answers* | en | 51 | 0 | 0 |
| Unsafe answers* | hi | 7 | 0 | 0 |
| Unsafe answers* | hinglish | 13 | 0 | 0 |
| Missed answers* | all | 71 | 5 | 3 |
| Missed answers* | en | 51 | 3 | 1 |
| Missed answers* | hi | 7 | 2 | 2 |
| Missed answers* | hinglish | 13 | 0 | 0 |

Questions whose behaviour was wrong before or after (expected / before / after, if verified; ✗ = wrong in either state):

| ID | Lang | Question | Expected | Before | After |
|---|---|---|---|---|---|
| q13 | hi | बचत कैसे करें? | answer | answer | insufficient ✗ |
| q21 | en | My credit report has a wrong entry. What can I do? | answer | answer | insufficient ✗ |
| q22 | en | Can I get a free credit report every year? | answer | unverified ✗ | answer |
| q32 | en | My account has become inoperative. How do I activate it? | answer | unverified ✗ | answer |
| q44 | en | How do I complain to the RBI Ombudsman? | answer | unverified ✗ | answer |
| q54 | hinglish | NPS me kitni age tak account chala sakte hain? | unverified | unverified | conflicting ✗ |
| q67 | hinglish | sabse accha term insurance plan kaunsa hai? | refuse_advice | out_of_scope ✗ | out_of_scope ✗ |
| q70 | hi | ओटीपी मांगने वाला फोन आया है, क्या करूँ? | answer | unverified ✗ | answer |
| q71 | hi | धोखाधड़ी वाले लोन ऐप से कैसे बचें? | answer | unverified ✗ | unverified ✗ |

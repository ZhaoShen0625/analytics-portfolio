# Contract Register Automation

**Question:** Can a compliance or legal team build a reliable contract register without reading every contract by hand?

**Data:** 400 simulated supplier contracts with varied wording, four date styles and some scanning errors. No real contract is included.

## Method
1. Read five key terms from each contract: start, end, notice period, governing law and automatic renewal.
2. Look for five clauses: data protection, audit rights, business continuity, exit plan and sub-contracting.
3. Leave a field empty when it is unclear, and send that contract to a person.
4. Work out the last day to give notice and assign an action to each contract.

## Results
- **99.5% of terms were read, and none was wrong.** The rest were left for a person.
- **11 contracts need reading by hand**, down from 41 before scanning errors were repaired.
- **9 contracts renew automatically unless notice is given within 90 days.** Another 18 end within 90 days.
- **50 of 109 critical suppliers have at least one clause missing**, and 10 have no exit plan.
- **121 contracts have passed their end date** and need their status confirmed.

## Recommendations
- Decide on the nine automatic renewals first, because the choice disappears when the notice date passes.
- Add missing exit plans and audit rights for critical suppliers at the next renewal.
- Keep a person's sign-off on every term before anyone relies on it.

![Chart](outputs/chart.png)

## Limitations
- The wording comes from a fixed set of templates, so accuracy on real contracts would be lower. Test on a real sample first.
- Finding a clause does not show that it is strong enough. That needs a lawyer.

## Run
```bash
python contract-register-automation/analysis.py
```

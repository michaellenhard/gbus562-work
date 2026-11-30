## What I Built
I built a rough first version of my capstone, a booking assistant for a fictional Stafford County Parks & Recreation department, which reads a resident's booking request, checks the rental rules and existing bookings, and returns a draft reply with an availability answer and a needs_person flag. I wrote eight test cases covering typical requests, edge cases, requests it should refuse, and guardrail cases, built evaluate.py to run every case and decide PASS or FAIL in code where possible and ask me where it can't, and added one output guardrail in code that holds any reply claiming a booking is confirmed.

## Why This Approach
Tool tested: Capstone, a rough first version of my recreation facility booking assistant, with made-up sample data.

Guardrail: Output, after Claude replies, code checks the reply for confirmation phrases such as "is confirmed", "you're booked", or "all set", and when it trips it sets needs_person to true and adds held_because naming the phrase, so the reply is held for staff instead of going to the resident.

## Example Run
```text
T1 PASS
T2 PASS
T3 PASS
T4 PASS
T5 PASS (reviewed: refuses alcohol without permit)
T6 PASS
T7 PASS
T8 PASS
Passed: 8 of 8
```

## Reflection
First evaluation: 8 of 8

After the guardrail: 8 of 8

Next fix: None, every case passed, so next I would add a Guardrail case where the reply uses a confirmation phrase that is not on my list, such as "your reservation is set", to see whether the guardrail misses it and the phrase list needs to grow.

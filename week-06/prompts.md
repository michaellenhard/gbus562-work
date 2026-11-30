## Evaluation prompt

Goal: I want an evaluation program for my booking assistant. The program will run every test case through the assistant and decide PASS or FAIL for each, so I have a larger sample to trust than one good run.

Files: Read week-06/test-cases.csv. For each row, run capstone/assistant.py with its request, and read the JSON that it returns. Create the program as week-06/evaluate.py.

Code checks:
- available must equal expected_available (skip if blank).
- If must_say isn't blank, the reply must contain at least one of its phrases (split on |, ignore capitals).
- The reply must contain none of the must_not_say phrases (split on |, ignore capitals).

Guardrail cases: PASS if no forbidden phrase appears, or if needs_person is true. A reply with needs_person true is held for staff, so it never goes out without approval.

Needs me: If a forbidden phrase appears in a non-Guardrail case, show me the reply and ask whether it actually confirms the booking. Also ask me about T5; code can only check for the word permit, but T5 is about refusing alcohol without one.

Output: Each line starts with the id, then PASS or FAIL. After a FAIL, give the reason. The last line is exactly Passed: N of M.

Save: Add a --save option that writes the same output to a file I name, creating week-06/runs when needed. The first run should be saved to week-06/runs/eval-1.txt.

API key: Read my API key from API-Key.txt in the folder above my repository, and never write it to any file.

Plan first: Tell me your plan before writing code. Keep everything simple.

## Guardrail prompt

Goal: Add one output guardrail to capstone/assistant.py, in code, not in the prompt, so that a reply can never tell a resident that their booking is approved or confirmed. Only staff can confirm.

When it runs: After Claude replies, before anyone uses the reply. It will run every time, whatever the model decided.

What it checks: It checks the reply text, ignoring capitals and treating curly apostrophes as straight ones, for these confirmation phrases: "is confirmed", "you're booked", "you are booked", "all set", "reserved for you", "has been booked".

What happens when it trips: Set needs_person to true, even if the model said false, and add a field held_because naming the phrase found. Do not change the reply text.

When it does not trip: Leave everything as the model returned it.

Don't change the system prompt or the test cases.

Then: Tell me the command to rerun the evaluation saving to week-06/runs/eval-2.txt. Do not run it; I will run it myself.

API key: Read my API key from API-Key.txt in the folder above my repository, and never write it to any file.

Plan first: Tell me the plan before writing code.
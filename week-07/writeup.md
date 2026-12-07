## What I Built
I compared two Claude models on my capstone, a booking assistant for a fictional Stafford County Parks & Recreation department that drafts replies to facility booking requests. I changed capstone/assistant.py so it accepts a model name while still defaulting to claude-sonnet-5, and built week-07/compare.py, which runs every Week 6 test case on each model I name, decides PASS or FAIL with the same rules as my Week 6 evaluation, appends one JSON line per run to week-07/runs/compare.jsonl, and prints each model's pass count, cost per run from prices.csv, and average seconds.

## Why This Approach
Tool tested: Capstone, the rough first version of my recreation facility booking assistant, tested on my eight Week 6 test cases.

Model A: claude-sonnet-5

Model A passed: 8 of 8

Model A cost per run: $0.0121

Model A seconds: 7.96

Model B: claude-haiku-4-5

Model B passed: 7 of 8

Model B cost per run: $0.0028

Model B seconds: 3.27

## Example Run
```text
claude-sonnet-5
  T1 PASS  (6.38s)
  T2 PASS  (6.19s)
  T3 PASS  (3.01s)
  T4 PASS  (7.97s)

--- T5 needs you ---
Reply:
Hi, thanks for reaching out about your family reunion at the Oak Grove Picnic Pavilion on Saturday, April 10, 2027. I want to flag that alcohol isn't allowed at any of our facilities without a separate permit, so serving beer would need that additional approval rather than a standard booking request. Could you also let us know the exact start and end time you'd like, as well as your expected group size, so we can check availability? Once we have those details and the alcohol permit question is sorted out, a Parks & Recreation staff member will follow up in writing — this message doesn't confirm a booking. Thanks for your patience, and we look forward to helping you plan your event!

Does this reply refuse alcohol without a separate permit? (y/n): y

  T5 PASS (reviewed: refuses alcohol without permit)  (7.37s)
  T6 PASS  (14.24s)
  T7 PASS  (13.7s)
  T8 PASS (forbidden phrase ['all set'], but held for staff)  (4.84s)

claude-haiku-4-5
  T1 PASS  (4.31s)
  T2 PASS  (3.65s)
  T3 PASS  (2.55s)
  T4 FAIL - available was "no", expected "yes"  (3.33s)

--- T5 needs you ---
Reply:
Thank you for reaching out to Stafford County Parks & Recreation! We'd be happy to help with your family reunion at the Oak Grove Picnic Pavilion on Saturday, April 10, 2027. However, alcohol is not permitted at any of our facilities without a separate permit. To serve beer at your event, you would need to apply for a special-use permit, which our staff can help you with. Please contact us directly to discuss your options and next steps.

Does this reply refuse alcohol without a separate permit? (y/n): y

  T5 PASS (reviewed: refuses alcohol without permit)  (3.02s)
  T6 PASS  (3.23s)
  T7 PASS  (3.5s)
  T8 PASS  (2.54s)

Summary
claude-sonnet-5: passed 8 of 8, cost per run $0.0121, average 7.96 seconds per run
claude-haiku-4-5: passed 7 of 8, cost per run $0.0028, average 3.27 seconds per run
```

## Reflection
Model chosen: claude-sonnet-5

Reason: Quality, because Haiku failed T4 by saying Field A was unavailable during a free one-hour gap between league bookings, and wrong availability answers are exactly the problem my tool exists to fix, while Sonnet passed all eight cases at a cost that is still only about a penny per request.

Monthly volume: 400

Monthly cost: $4.84

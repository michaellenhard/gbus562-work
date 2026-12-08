## What I Built
I built a booking assistant for a fictional Stafford County Parks & Recreation department. A coordinator pastes a resident's facility request, and the tool drafts a reply covering availability, fees, rules, and one real alternative when the slot is taken, for staff to review before sending. My first version was a single prompt with all the data pasted in, and it did its own time math, which is fragile. I rebuilt it as an agent with three tools that run in code (check_availability, check_rules, and quote_fee), kept my Week 6 guardrail that holds any reply claiming a booking is confirmed, and logged every request. My proposal mentioned RAG and an MCP server, but the rules file is short enough to include whole and the tools only serve this one tool, so I left both out.

## Why This Approach
Techniques: Agent, because each request needs different checks depending on what the resident asks, so Claude decides which tools to call while code does the availability, hours, lead-time, capacity, and fee math the same way every time. Prompt engineering, because a carefully designed system prompt makes Claude use only the tool results, follow a consistent reply format, and flag exceptions for staff.

Human oversight: Approval required, because a wrong answer can double-book a field or quote the wrong fee, so a staff member reviews and sends every draft and only staff can confirm a booking.

## Business Case
Who uses it: A parks and recreation front-desk or facilities coordinator would use it every day to answer resident booking requests, with the heaviest use during the spring and fall league seasons.

Problem: Staff spend hours each week checking calendars, fees, and rental rules by hand for every request, which slows replies to residents and leads to double-booked fields and wrong quotes.

Model: claude-sonnet-5

Prices used: $2.00 per million input tokens and $10.00 per million output tokens

Cost per run: $0.0243

Monthly volume: 400

Monthly cost: $9.72

## Example Run
```text
{"timestamp": "2026-12-08T11:35:57", "model": "claude-sonnet-5", "input": "Hi, I'm Dana Brooks. Can I book the Community Room on Saturday, March 20, 2027 from 10 am to 1 pm for a baby shower of about 30 people?", "output": "{\"facility\": \"Courthouse Community Room\", \"available\": \"no\", \"reply\": \"Hi Dana, thanks for reaching out about the Courthouse Community Room for Saturday, March 20, 2027 from 10:00 AM to 1:00 PM for your baby shower. Unfortunately, that slot isn't open — there's already a booking from 9:00 AM to 12:00 PM that overlaps with your requested time. The same room is available from 12:00 PM to 3:00 PM that day, though note this is a shifted time rather than right after your original request, so it would only cover part of your original window. If that adjusted time works, or if you'd like to look at another date, let us know and a staff member can help you further. Thanks for your patience! Stafford County Parks & Recreation\", \"needs_person\": true}", "input_tokens": 9194, "output_tokens": 779, "seconds": 9.47}
```

## Reflection
Failed run: 2026-12-08T11:06:10

What went wrong: The reply said the existing booking ran from 10 AM to 1 PM, which was actually the resident's requested time, and called an overlapping 12 to 3 PM slot "right after," because the tool returned raw times and Claude mixed up the requested time with the conflicting booking's time.

How I fixed it: I changed the availability tool so code writes out each conflicting booking's own times, states the requested time separately, and labels how the alternative relates to the request, and I updated the prompt to use only those fields.

Fixed run: 2026-12-08T11:35:57

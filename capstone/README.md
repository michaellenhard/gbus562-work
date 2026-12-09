# Capstone: Recreation Facility Booking Assistant

> **Note:** All data, fees, bookings, and rules here are made up for a class project and are **not** official Stafford County policy.

## What It Does
A facility booking assistant for a fictional Stafford County Parks & Recreation department. Today, front-desk staff answer every booking request by checking calendars, fees, and rental rules by hand, which is slow and leads to double-booked fields and wrong quotes. With this tool, a facilities coordinator pastes in a resident's request, and Claude decides which tools to call to check availability, open hours, lead time, capacity, and fees. Code does all the date and fee math, so answers are consistent. The tool then drafts a friendly reply, including one real alternative when the slot is taken, and a staff member reviews and sends it. A guardrail in code holds any reply that claims a booking is confirmed, because only staff can confirm.

## Demo
Watch the demo: https://youtu.be/ZzvVgpFIfwQ

![Three booking requests run in PowerShell: an open soccer field slot, a taken Community Room slot with a 12-3 PM alternative, and a request to confirm a booking that the assistant hands to staff](screenshot.png)

*Three sample runs: an open slot with the resident fee quoted, a taken slot with the conflicting booking time and a real alternative, and a "just confirm my booking" request that the assistant refers to staff instead of confirming.*

## How to Run
On Windows, in PowerShell, from the top of the repository:

```powershell
# 1. Create the virtual environment and install the requirements
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r capstone\requirements.txt

# 2. Put your Anthropic API key in API-Key.txt in the folder ABOVE the repository (never inside the repo)
Set-Content -Path ..\API-Key.txt -Value "your-api-key-here" -NoNewline

# 3. Run a request (--today is optional; it fixes "today's" date so test runs give the same results)
.venv\Scripts\python.exe capstone\assistant.py --today 2026-12-08 --request "Hi, I'm Dana Brooks. Can I book the Community Room on Saturday, March 20, 2027 from 10 am to 1 pm for a baby shower of about 30 people?"
```

The tool prints JSON with `facility`, `available` (yes, no, or unclear), `reply` (the draft to the resident), and `needs_person` (true or false). Each run is also added to `capstone/runs/log.jsonl`.

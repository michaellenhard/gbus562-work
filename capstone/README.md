# Capstone: Recreation Facility Booking Assistant

> **Note:** Stafford County Parks & Recreation is used here only as the setting for a class project. All data, fees, bookings, and rules in this folder are made up and are **not** official Stafford County policy.

A rough first version of a booking assistant for parks and recreation staff. It reads a resident's booking request, checks it against the facilities, existing bookings, and rental rules, and returns a draft reply for staff to review. It never confirms a booking; staff approve every reply.

## Files
- `proposal.md`: the capstone proposal.
- `assistant.py`: sends one request to Claude and prints JSON.
- `assistant-prompt.txt`: the system prompt.
- `data/facilities.csv`, `data/bookings.csv`, `data/rental-rules.md`: made-up sample data.

## Usage
Run from the repository root with the repo's virtual environment (it has the `anthropic` package):
```
.venv\Scripts\python.exe capstone/assistant.py --request "Can I book the picnic pavilion on April 17 from 11 to 3 for a birthday party of 40 people?"
```

Output fields: `facility`, `available` (yes, no, or unclear), `reply` (draft to the resident), and `needs_person` (true or false).

The API key is read from `API-Key.txt` in the folder above the repository and is never written to any file.

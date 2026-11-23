## What I Built
I used Claude Code to build a team of AI specialists that prepares a company's response to a supplier email: a supply analyst agent that uses data tools from my MCP server (supply_mcp_server.py), a supplier writer, a customer writer, and a reviewer that checks every draft, all shared in specialists.py. Two coordinators run them: pipeline.py runs the specialists in a fixed order, and orchestrator.py lets an agent decide which specialist works next. To make it work for Copperline Coffee Machines, I added an --org option to all four programs, read each company's data and prompts from its own folder, detected the CSV columns from each header row since Copperline's differ from Brookfield's, saved each company's drafts separately, and printed the brief and each final draft. I then ran Copperline's four supplier emails through both coordinators, for eight saved runs.

## Why This Approach
Task A: Agent, because answering one café's leak email is a single job, but the steps depend on the case: the agent may need to look up the order, the warranty terms, or both before drafting the reply.

Task B: Team, because the safety recall has jobs with different information and audiences: finding which machines shipped with the part, writing a notice to each customer, and writing a report for the regulator, which a company would give to different people.

Task C: Pipeline, because every wholesale order goes through the same steps in the same order, so fixed code is predictable, cheaper, and easy to test.

Task D: Orchestrator, because each email in the general inbox needs a different mix of specialists, and new kinds of email keep arriving that no fixed rule could list in advance.

## Example Run
```text
Model:   claude-sonnet-5
Company: C:\Users\micha\Documents\gbus562-work\week-05\copperline-coffee
Email:   week-05\copperline-coffee\supplier-emails\01-danforth-pump-delay.eml
Drafts:  week-05/drafts/copperline-coffee
Columns found:
  parts.csv: part_id=part_id, on_hand=on_hand, supplier=supplier, description=description
  inbound.csv: po_number=po_number, part_id=part_id, supplier=supplier, arrives_day=arrives_in_days, qty=qty
  bill-of-materials.csv: part_id=part_id, per_unit=per_unit, product=product
  orders.csv: order_id=order_id, contact_email=contact_email, late_penalty=late_penalty, ship_day=ship_by_day, customer=customer, qty=units, product=product
  suppliers.csv: contact_email=contact_email, part_id=part_id, contact_name=contact_name, supplier=supplier

======================================================================
STEP 1: supply analyst
======================================================================

>>> HANDOFF  coordinator -> analyst: supplier email
    From: Diane Kessler <d.kessler@danforthpump.example> To: Purchasing <purchasing@copperlinecoffee.example> Subject: PO-5512 - PU-20 pumps - partial shipment Hello, I'm writing about PO-5512 for 200 PU-20 vibration pumps. A test rig on our assembly line failed inspection, and we can't release the full order on the scheduled date. We can deliver 40 of the 200 pumps on the scheduled date. The other 16 ...
    [analyst] call 1: 1898 input + 126 output tokens

>>> HANDOFF  analyst -> supply server (get_part): tool call 1
    {"part_id": "PU-20"}

>>> HANDOFF  supply server (get_part) -> analyst: tool result
    { "part_id": "PU-20", "description": "Vibration pump", "supplier": "Danforth Pump Works", "on_hand": 50, "scheduled_shipments": [ { "po_number": "PO-5512", "supplier": "Danforth Pump Works", "qty": 200, "arrives_day": 4 } ], "used_in_products": [ { "product": "Cafe One", "parts_per_unit": 1 }, { "product": "Cafe Duo", "parts_per_unit": 2 } ] }

>>> HANDOFF  analyst -> supply server (get_orders_for_part): tool call 2
    {"part_id": "PU-20"}

>>> HANDOFF  supply server (get_orders_for_part) -> analyst: tool result
    { "part_id": "PU-20", "orders": [ { "order_id": "O-2201", "customer": "Morning Ritual Cafe", "product": "Cafe One", "units_ordered": 20, "parts_per_unit": 1, "units_needed": 20, "ship_day": 6, "late_penalty": false }, { "order_id": "O-2202", "customer": "Harbor Hotel Group", "product": "Cafe Duo", "units_ordered": 15, "parts_per_unit": 2, "units_needed": 30, "ship_day": 9, "late_penalty": false }, ...
    [analyst] call 2: 3088 input + 153 output tokens

>>> HANDOFF  analyst -> supply server (check_coverage): tool call 3
    {"part_id": "PU-20", "arrivals": [{"qty": 40, "day": 4}, {"qty": 160, "day": 19}]}

>>> HANDOFF  supply server (check_coverage) -> analyst: tool result
    { "part_id": "PU-20", "on_hand": 50, "arrivals_used": [ { "qty": 40, "day": 4 }, { "qty": 160, "day": 19 } ], "rule": "Orders are filled complete in ship-day order; a short order holds up the ones after it. first_day_can_ship null means no arrival covers it.", "orders": [ { "order_id": "O-2201", "customer": "Morning Ritual Cafe", "product": "Cafe One", "units_needed": 20, "ship_day": 6, "late_pena ...
    [analyst] call 3: 4147 input + 593 output tokens

>>> HANDOFF  analyst -> coordinator: brief after 3 tool calls (in full below)

BRIEF
{
  "part_id": "PU-20",
  "what_changed": "Instead of all 200 pumps arriving on day 4, only 40 will arrive on day 4 and the remaining 160 will now arrive on day 19.",
  "orders_at_risk": [
    {
      "order_id": "O-2203",
      "customer": "Elm State University Dining",
      "units_short": 10,
      "ship_day": 12,
      "ready_day": 19,
      "late_penalty": true
    },
    {
      "order_id": "O-2204",
      "customer": "Kettle & Crumb Bakery",
      "units_short": 20,
      "ship_day": 15,
      "ready_day": 19,
      "late_penalty": false
    },
    {
      "order_id": "O-2205",
      "customer": "Tall Pines Coffee House",
      "units_short": 25,
      "ship_day": 17,
      "ready_day": 19,
      "late_penalty": true
    }
  ],
  "options": [],
  "decisions_for_a_person": [
    "Decide whether to notify affected customers (Elm State University Dining, Kettle & Crumb Bakery, Tall Pines Coffee House) of the delay, especially the two orders with late penalties (O-2203, O-2205).",
    "Decide whether to share the requested customer order list (names and quantities) with Danforth Pump Works, and if so, how much detail to disclose.",
    "Consider whether expediting or partial reallocation of the 40-unit day-4 shipment could reduce impact on the late-penalty orders."
  ],
  "supplier_questions": [
    "Diane Kessler asked for a list of the customer orders these pumps are for, including each customer's name and quantity."
  ]
}

======================================================================
STEP 2: customer notices
======================================================================

>>> HANDOFF  coordinator -> customer writer: facts of order O-2203
    {"order_id": "O-2203", "customer": "Elm State University Dining", "product": "Cafe One", "quantity": 50, "planned_ship_day": 12, "expected_ship_day": 19, "days_late": 7}
    [customer-writer] call 1: 341 input + 157 output tokens

>>> HANDOFF  customer writer -> coordinator: draft
    Subject: Update on Your Order O-2203 Dear Elm State University Dining, We're writing to let you know that order O-2203 for 50 units of the Cafe One will now be expected to ship 7 days later than originally planned. We apologize for this delay. It is due to a delay in a part from one of our suppliers. We will keep you informed of any further updates regarding your order. Thank you for your patience ...

>>> HANDOFF  coordinator -> reviewer: customer draft and its facts
    Subject: Update on Your Order O-2203 Dear Elm State University Dining, We're writing to let you know that order O-2203 for 50 units of the Cafe One will now be expected to ship 7 days later than originally planned. We apologize for this delay. It is due to a delay in a part from one of our suppliers. We will keep you informed of any further updates regarding your order. Thank you for your patience ...
    [reviewer] call 1: 592 input + 291 output tokens

>>> HANDOFF  reviewer -> coordinator: APPROVE
    (no reasons)

>>> HANDOFF  coordinator -> drafts folder: saved week-05/drafts/copperline-coffee/customer-O-2203-20261123-125848.txt - NEEDS A PERSON
    order O-2203 has a late penalty

FINAL DRAFT TO CUSTOMER O-2203
Subject: Update on Your Order O-2203

Dear Elm State University Dining,

We're writing to let you know that order O-2203 for 50 units of the Cafe One will now be expected to ship 7 days later than originally planned.

We apologize for this delay. It is due to a delay in a part from one of our suppliers.

We will keep you informed of any further updates regarding your order.

Thank you for your patience and understanding.

Customer Service, Copperline Coffee Machines
Marked for a person: yes

>>> HANDOFF  coordinator -> customer writer: facts of order O-2204
    {"order_id": "O-2204", "customer": "Kettle & Crumb Bakery", "product": "Cafe Duo", "quantity": 10, "planned_ship_day": 15, "expected_ship_day": 19, "days_late": 4}
    [customer-writer] call 2: 348 input + 200 output tokens

>>> HANDOFF  customer writer -> coordinator: draft
    Subject: Update on Your Order O-2204 Dear Kettle & Crumb Bakery, We're writing to let you know that your order (O-2204) for 10 Cafe Duo units is now expected to ship 4 days later than originally planned. We're sorry for the inconvenience this may cause. The delay is due to a delay in a part from one of our suppliers. We appreciate your patience and understanding, and we'll keep you informed if the ...

>>> HANDOFF  coordinator -> reviewer: customer draft and its facts
    Subject: Update on Your Order O-2204 Dear Kettle & Crumb Bakery, We're writing to let you know that your order (O-2204) for 10 Cafe Duo units is now expected to ship 4 days later than originally planned. We're sorry for the inconvenience this may cause. The delay is due to a delay in a part from one of our suppliers. We appreciate your patience and understanding, and we'll keep you informed if the ...
    [reviewer] call 2: 642 input + 460 output tokens

>>> HANDOFF  reviewer -> coordinator: APPROVE
    (no reasons)

>>> HANDOFF  coordinator -> drafts folder: saved week-05/drafts/copperline-coffee/customer-O-2204-20261123-125855.txt
    no flags

FINAL DRAFT TO CUSTOMER O-2204
Subject: Update on Your Order O-2204

Dear Kettle & Crumb Bakery,

We're writing to let you know that your order (O-2204) for 10 Cafe Duo units is now expected to ship 4 days later than originally planned.

We're sorry for the inconvenience this may cause. The delay is due to a delay in a part from one of our suppliers.

We appreciate your patience and understanding, and we'll keep you informed if there are any further updates regarding your order.

Thank you for your continued trust in Copperline Coffee Machines.

Customer Service, Copperline Coffee Machines
Marked for a person: no

>>> HANDOFF  coordinator -> customer writer: facts of order O-2205
    {"order_id": "O-2205", "customer": "Tall Pines Coffee House", "product": "Cafe One", "quantity": 25, "planned_ship_day": 17, "expected_ship_day": 19, "days_late": 2}
    [customer-writer] call 3: 344 input + 156 output tokens

>>> HANDOFF  customer writer -> coordinator: draft
    Subject: Update on Your Order O-2205 Dear Tall Pines Coffee House, We're writing to let you know that your order O-2205 for 25 units of the Cafe One is now expected to ship 2 days later than originally planned. We apologize for the delay. This was caused by a delay in a part from one of our suppliers. Thank you for your understanding, and please let us know if you have any questions in the meantim ...

>>> HANDOFF  coordinator -> reviewer: customer draft and its facts
    Subject: Update on Your Order O-2205 Dear Tall Pines Coffee House, We're writing to let you know that your order O-2205 for 25 units of the Cafe One is now expected to ship 2 days later than originally planned. We apologize for the delay. This was caused by a delay in a part from one of our suppliers. Thank you for your understanding, and please let us know if you have any questions in the meantim ...
    [reviewer] call 3: 594 input + 303 output tokens

>>> HANDOFF  reviewer -> coordinator: APPROVE
    (no reasons)

>>> HANDOFF  coordinator -> drafts folder: saved week-05/drafts/copperline-coffee/customer-O-2205-20261123-125902.txt - NEEDS A PERSON
    order O-2205 has a late penalty

FINAL DRAFT TO CUSTOMER O-2205
Subject: Update on Your Order O-2205

Dear Tall Pines Coffee House,

We're writing to let you know that your order O-2205 for 25 units of the Cafe One is now expected to ship 2 days later than originally planned.

We apologize for the delay. This was caused by a delay in a part from one of our suppliers.

Thank you for your understanding, and please let us know if you have any questions in the meantime.

Customer Service, Copperline Coffee Machines
Marked for a person: yes

======================================================================
STEP 3: reply to the supplier
======================================================================

>>> HANDOFF  coordinator -> supplier writer: email and brief, customer names removed
    {"part_id": "PU-20", "what_changed": "Instead of all 200 pumps arriving on day 4, only 40 will arrive on day 4 and the remaining 160 will now arrive on day 19.", "orders_at_risk": [{"order_id": "O-2203", "units_short": 10, "ship_day": 12, "ready_day": 19, "late_penalty": true}, {"order_id": "O-2204", "units_short": 20, "ship_day": 15, "ready_day": 19, "late_penalty": false}, {"order_id": "O-2205", ...
    [supplier-writer] call 1: 1111 input + 355 output tokens

>>> HANDOFF  supplier writer -> coordinator: draft
    Subject: RE: PO-5512 - PU-20 pumps - partial shipment Hello Diane, Thank you for the update. To confirm our understanding: of the 200 PU-20 pumps on PO-5512, 40 will arrive on the scheduled date (day 4), and the remaining 160 will now arrive on day 19 instead of day 4. This shortfall affects 55 units across our downstream orders, with delays of up to 15 days relative to original plan. We cannot sh ...

>>> HANDOFF  coordinator -> reviewer: supplier draft and its facts
    Subject: RE: PO-5512 - PU-20 pumps - partial shipment Hello Diane, Thank you for the update. To confirm our understanding: of the 200 PU-20 pumps on PO-5512, 40 will arrive on the scheduled date (day 4), and the remaining 160 will now arrive on day 19 instead of day 4. This shortfall affects 55 units across our downstream orders, with delays of up to 15 days relative to original plan. We cannot sh ...
    [reviewer] call 4: 1208 input + 744 output tokens

>>> HANDOFF  reviewer -> coordinator: APPROVE
    (no reasons)

>>> HANDOFF  coordinator -> drafts folder: saved week-05/drafts/copperline-coffee/supplier-PU-20-20261123-125915.txt - NEEDS A PERSON
    orders at risk with a late penalty: O-2203, O-2205

FINAL DRAFT TO SUPPLIER
Subject: RE: PO-5512 - PU-20 pumps - partial shipment

Hello Diane,

Thank you for the update. To confirm our understanding: of the 200 PU-20 pumps on PO-5512, 40 will arrive on the scheduled date (day 4), and the remaining 160 will now arrive on day 19 instead of day 4.

This shortfall affects 55 units across our downstream orders, with delays of up to 15 days relative to original plan. We cannot share customer names or order details, but we can confirm the impact is material on our end, including orders with penalty exposure.

To help reduce this impact, could you let us know:
- Whether any portion of the 160 units could be expedited ahead of day 19
- Whether the 40-unit shipment on day 4 could be increased

We are not in a position to agree to any changes, costs, or alternative options at this time. If a decision is needed from us, we will confirm by your required date.

Thank you for flagging this early, and please keep us posted on any way to shorten the delay.

Purchasing, Copperline Coffee Machines
Marked for a person: yes

======================================================================
SUMMARY
======================================================================
Drafts saved: 4
  week-05/drafts/copperline-coffee/customer-O-2203-20261123-125848.txt  (reviewer: APPROVE, 0 revision(s))
  week-05/drafts/copperline-coffee/customer-O-2204-20261123-125855.txt  (reviewer: APPROVE, 0 revision(s))
  week-05/drafts/copperline-coffee/customer-O-2205-20261123-125902.txt  (reviewer: APPROVE, 0 revision(s))
  week-05/drafts/copperline-coffee/supplier-PU-20-20261123-125915.txt  (reviewer: APPROVE, 0 revision(s))

Drafts marked for a person: 3
  week-05/drafts/copperline-coffee/customer-O-2203-20261123-125848.txt
    - order O-2203 has a late penalty
  week-05/drafts/copperline-coffee/customer-O-2205-20261123-125902.txt
    - order O-2205 has a late penalty
  week-05/drafts/copperline-coffee/supplier-PU-20-20261123-125915.txt
    - orders at risk with a late penalty: O-2203, O-2205

Decisions for a person: 3
  - Decide whether to notify affected customers (Elm State University Dining, Kettle & Crumb Bakery, Tall Pines Coffee House) of the delay, especially the two orders with late penalties (O-2203, O-2205).
  - Decide whether to share the requested customer order list (names and quantities) with Danforth Pump Works, and if so, how much detail to disclose.
  - Consider whether expediting or partial reallocation of the 40-unit day-4 shipment could reduce impact on the late-penalty orders.

Total tokens: 17851 (14313 input, 3538 output)

Tokens used by each specialist:
  analyst            3 calls      9133 input      872 output
  supplier-writer    1 calls      1111 input      355 output
  customer-writer    3 calls      1033 input      513 output
  reviewer           4 calls      3036 input     1798 output
  total                          14313 input     3538 output
```

## Reflection
Email 1 reading: Matches, because Diane meant the other 160 pumps would arrive 15 days after the scheduled date of day 4, and the brief's what_changed line gave day 19, not day 15.

Email 1 customer names: No, the reply to the supplier named no customer; when Diane asked which customers were affected, it politely declined to share customer names or order details.

Email 4 orchestrator: None, the orchestrator went straight to finish without calling any specialist, while the pipeline still ran the supply analyst and the supplier writer, found no orders at risk and no reply needed, and saved no drafts.

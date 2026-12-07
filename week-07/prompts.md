## Comparison prompt

Goal: I want a program that runs my capstone's test cases on two models so that I can choose a model by quality, cost, and speed.

Files: Read week-06/test-cases.csv and week-07/prices.csv. Run each case through capstone/assistant.py. Change the assistant so it accepts a model name, but still uses claude-sonnet-5 by default. Create the program as week-07/compare.py.

Models: Let me name the models to run with a --models option, for example --models claude-sonnet-5,claude-haiku-4-5.

PASS or FAIL: Decide each case using the same rules as week-06/evaluate.py, including asking me y/n where code can't judge.

Run log: For every case on every model, append one line of JSON to week-07/runs/compare.jsonl with exactly these fields: timestamp, model, case_id, input, output, input_tokens, output_tokens, seconds, result. Tokens and seconds are totals across every Claude call for that case, and result is PASS or FAIL. Only ever append to the log; never overwrite or edit it. Leave prompt caching off.

Print at the end, for each model: passed N of M, cost per run (the average over its runs of input_tokens times the input price plus output_tokens times the output price, divided by 1,000,000, using prices.csv), and average seconds per run.

API key: Read it from API-Key.txt in the folder above the repository, and never write it to any file.

Plan first: Tell me the plan before writing code, and keep it simple.

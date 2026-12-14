import json
from collections import Counter
from pathlib import Path

counter = Counter()

# For each folder (run) in runs/, check runs/<run>/summary.json, and count the number of tests_pass.
for run in Path('runs').iterdir():
    if not run.is_dir():
        continue
    
    summary_path = run / 'summary.json'
    if not summary_path.exists():
        continue # Ongoing run/faulty run
    
    summary = json.load(open(run / 'summary.json'))
    tests_pass = summary['tests_pass']

    # Get number of true and false in tests_pass list
    true_count = tests_pass.count(True)
    false_count = tests_pass.count(False)

    counter[(true_count, false_count)] += 1

for count in sorted(counter.keys()):
    print(f'{count}: {counter[count]}')

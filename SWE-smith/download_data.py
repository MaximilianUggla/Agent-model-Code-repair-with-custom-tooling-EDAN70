from datasets import load_dataset

ds = load_dataset("SWE-bench/SWE-smith-java", split="train")
print(len(ds), ds.column_names)

IMAGE = "swebench/swesmith.x86_64.google_1776_gson.dd2fe59c" # Which image we use (should be 319 rows). Benefit of just one: all rows use the same command to run test in the container

# We also filter to ensure there is no problem statment, so we do not worry about passing information regarding the bug or its location to the agent.
ds_f = ds.filter(lambda row: row['image_name'] == IMAGE)

ds_f =ds_f.filter(lambda row: all( line[6:].startswith('gson/') for line in row['patch'].splitlines() if line.startswith('--- a/'))) # We further scope down to only looking at rows with bugs in gson/ to avoid nasty behavior during evaluation/running tests on the wider module set. Expect 289 rows.

print(len(ds_f), 'after')

ds_f.save_to_disk("SWE-smith-java-program-repair")
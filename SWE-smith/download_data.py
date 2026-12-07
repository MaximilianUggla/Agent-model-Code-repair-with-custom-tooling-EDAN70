from datasets import load_dataset

ds = load_dataset("SWE-bench/SWE-smith-java", split="train")
print(len(ds), ds.column_names)

IMAGE = "swebench/swesmith.x86_64.apache_1776_pulsar.c51346fa" # Which image we use (should be 168 rows). Benefit of just one: all rows use the same command to run test in the container

# We also filter to ensure there is no problem statment, so we do not worry about passing information regarding the bug or its location to the agent.
ds_f = ds.filter(lambda row: len(row['problem_statement']) == 0 and row['image_name'] == IMAGE)

print(len(ds_f), 'after')

ds_f.save_to_disk("SWE-smith-java-program-repair")
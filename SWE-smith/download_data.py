from datasets import load_dataset

ds = load_dataset("SWE-bench/SWE-smith-java", split="train")
print(len(ds), ds.column_names)

ds_f = ds.filter(lambda row: len(row['problem_statement']) == 0)

print(len(ds_f), 'after')

ds_f.save_to_disk("SWE-smith-java-program-repair")
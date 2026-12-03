import argparse
import datasets as ds
from pathlib import Path
import yaml
from minisweagent.utils.serialize import recursive_merge

ROOT = Path(__file__).resolve().parent              # root directory
DATASET = ROOT / 'SWE-smith-java-program-repair'    # dataset directory
RUNS = ROOT / 'runs'                                # runs directory
CONFIG = ROOT / 'mini.yaml'                         # config file
LOCAL = ROOT / 'local.yaml'                         # config file

def load_config(step_limit: int, step_limit_aware: bool):
    """Load the config files."""
    mini = yaml.safe_load(CONFIG.read_text())
    local = yaml.safe_load(LOCAL.read_text())

    # Update mini with local
    config = recursive_merge(mini, local)

    # Update mini with step limit and awareness
    config['agent']['step_limit'] = step_limit
    config['agent']['step_limit_aware'] = step_limit_aware

    return config

def main():
    # Parse arguments
    parser = argparse.ArgumentParser()
    parser.add_argument('--step-limit', type=int, default=0)        # Number of steps the agent is allowed to take
    parser.add_argument('--step-limit-aware', action='store_true')  # Whether the agent is made aware of the step limit
    parser.add_argument('--redo', action='store_true')              # Whether to force running of all tests, even if they already exist
    args = parser.parse_args()

    # Load dataset
    dataset = ds.load_from_disk(DATASET)

    # Load config
    config = load_config(args.step_limit, args.step_limit_aware)

    # Run tests
    for i in range(len(dataset)):
        row = dataset[i] # ['instance_id', 'patch', 'FAIL_TO_PASS', 'PASS_TO_PASS', 'image_name', 'repo', 'problem_statement']
        run_directory = RUNS / row['instance_id']

        # Only run if run directory does not exist, unless redo flag is set
        if run_directory.exists() and not args.redo:
            continue
        
        

if __name__ == '__main__':
    main()
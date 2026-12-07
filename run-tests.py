import argparse
import datasets as ds
from pathlib import Path
import yaml
from minisweagent.utils.serialize import recursive_merge
from minisweagent.environments import get_environment
from minisweagent.models import get_model
from minisweagent.agents import get_agent
import time
import shlex
import traceback
import json

ROOT = Path(__file__).resolve().parent              # root directory
DATASET = ROOT / 'SWE-smith-java-program-repair'    # dataset directory
RUNS = ROOT / 'runs'                                # runs directory
CONFIG = ROOT / 'mini.yaml'                         # config file
LOCAL = ROOT / 'local.yaml'                         # config file

# Task string
TASK = """\
Something something bug in current repo.
Something something find the cause and fix it.
Something something do not modify tests.
Something something when the fix is done, ensure all tests pass.
"""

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

def checkout_commit(env, instance_id: str) -> dict:
    """Checkout the specific commit inside the environment which contains the failing tests."""
    # Sets pipefail to avoid nasty business in a command that isn't run in a terminal.
    # Fetches buggy commit
    # Removes .git as to remove all git history (which includes the introduction of the bug)
    # Initialize a new git repo containing all files in the working directory, such that we can use git diff later.
    command = f"""
set -euo pipefail
git fetch origin {shlex.quote(instance_id)}
git checkout -f FETCH_HEAD
rm -rf .git
git init
git add -A
git -c user.email=eval@local -c user.name=eval commit -m base
"""
    return env.execute({'command': command})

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
        traj_path = run_directory / f'{row['instance_id']}.traj.json' # trajectory file
        config['agent']['output_path'] = traj_path

        # Only run if run directory does not exist, unless redo flag is set
        if run_directory.exists() and not args.redo:
            continue

        run_directory.mkdir(parents=True, exist_ok=True)
        image = 'docker.io/' + row['image_name']
        print(f'[{i}] {row['instance_id']} {image}')

        t_start = time.time()

        # Set variables before branching try:
        exit_status = ''
        submission = ''
        error = ''
        env = None
        agent = None

        try: 
            config['environment']['image'] = image
            env = get_environment(config['environment'])
            checkout = checkout_commit(env, row['instance_id'])
            (run_directory / 'checkout.txt').write_text(checkout['output'])

            # If checkout failed, set exit status to CheckoutFailed and continue
            if checkout['returncode'] != 0:
                exit_status = 'CheckoutFailed'
                continue
            
            # Set up running
            model = get_model(config=config['model'])
            agent = get_agent(
                model,
                env,
                config['agent'],
                default_type='default' # Necessary? 
            )

            # Run agent
            output = agent.run(TASK, step_limit_aware=config['agent']['step_limit_aware'])
    
            exit_status = output.get('exit_status', '')
            submission = output.get('submission', '') # Final output command from agent

        except Exception as e:
            exit_status = exit_status or f'{type(e).__name__}: {str(e)}' # If we failed after exit_status is set, use it. Otherwise, use the exception name + message.
            error = traceback.format_exc() 
            #print(error)

        finally:
            # If possible, get a diff of changes made by the agent. 
            # Needs to be filtered to ensure no changes are made to tests when applying the patch.
            diff = ''
            if env is not None and exit_status != 'CheckoutFailed':
                diff = env.execute({'command': 'git diff HEAD'})['output']
                env.cleanup() # Cleans up container and image
            if agent is not None:
                agent.save(traj_path) # Saves the trajectory to the file

        # Write to output files:
        (run_directory / 'model.patch').write_text(diff)
        (run_directory / 'meta.json').write_text(json.dumps({
            'row': i,                                       # Row index in dataset
            'exit_status': exit_status,                     # Exit status of the agent
            'submission': submission,                       # Final output command from agent
            'error': error,                                 # Error message from agent
            'duration': round(time.time() - t_start, 1),    # Duration of the run in seconds
            'FAIL_TO_PASS': row['FAIL_TO_PASS'],            # FAIL_TO_PASS tests
            'PASS_TO_PASS': row['PASS_TO_PASS'],            # PASS_TO_PASS tests
        }))

        # Print progress
        print(f'{exit_status}. steps={agent.n_calls if agent else 0}')
        break

if __name__ == '__main__':
    main()
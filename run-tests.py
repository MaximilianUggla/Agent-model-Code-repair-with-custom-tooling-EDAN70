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

# Supress unecessary output for the sake of smaller logs
import litellm
litellm.suppress_debug_info = True

ROOT = Path(__file__).resolve().parent              # root directory
DATASET = ROOT / 'SWE-smith-java-program-repair'    # dataset directory
RUNS = ROOT / 'runs'                                # runs directory
CONFIG = ROOT / 'mini.yaml'                         # config file
LOCAL = ROOT / 'local.yaml'                         # config file

RUNS_PER_BUG = 5 # Number of runs to perform for each bug (for statistics)

# Contains the "run all tests" command for the repo in the image specified in SWE-smith/download_data.py
RUN_TESTS = """
mvn test -B -T 1C -pl gson -am -Dsurefire.useFile=false -Dsurefire.printSummary=true -Dsurefire.reportFormat=plain 
"""
# REMEMBER TO ATTRIBUTE

# Task string
TASK = f"""
This is a Java Maven repository. It contains a bug in the Java source code. 
Find it by running the tests, then fix it by modifying the Java source code. Do not create backup, original, or scratch copies of source files.
When the fix is done, ensure all tests pass. Do not modify tests.

In order to run all tests, you can use the following command: {RUN_TESTS}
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
    # Fetches buggy commit and checks out the previous commit, which still contains the failing tests.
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
    return env.execute({'command': command}, timeout=120)

def apply_patch(env, patch: str) -> dict:
    """Apply a patch in the environment."""
    command = f"""
set -euo pipefail
echo {shlex.quote(patch)} > patch.patch
git apply patch.patch
"""
    return env.execute({'command': command}, timeout=120)

def strip_diff(diff: str) -> str:
    """Drop diff of changes made to tests.""" 
    out, keep = [], True 
    for line in diff.splitlines(keepends=True): # Keepends=True to ensure we keep the newline characters
        if line.startswith('diff --git'):       # If the line is a diff header
            path = line.split(' b/', 1)[-1].strip() # Get the path of the file
            keep = 'src/test/' not in f'/{path}' # Keep the line if it is not a test file
            keep = keep and path.endswith('.java') # Keep only changes to Java files
        if keep:
            out.append(line)
    return ''.join(out)

def evaluate_patch(config, instance_id: str, patch: str) -> dict:
    """Apply patch and evaluate result inside new environment."""
    if not patch.strip():
        return {'tests_pass': False, 'eval_status': 'EmptyPatch', 'output': ''} # Patch empty
    
    env = None
    try:
        env = get_environment(config['environment'])
        checkout = checkout_commit(env, instance_id)

        if checkout['returncode'] != 0:
            return {'tests_pass': False, 'eval_status': 'CheckoutFailed', 'output': checkout['output']} # Failed to checkout commit

        applied = apply_patch(env, patch)

        if applied['returncode'] != 0:
            return {'tests_pass': False, 'eval_status': 'ApplyFailed', 'output': applied['output']} # Failed to apply patch

        result = env.execute({'command': RUN_TESTS}, timeout=300)
        passed = result['returncode'] == 0 # I thought I could leave this in without commenting on it, but I truly hate how this looks.
        return {'tests_pass': passed, 'eval_status': 'Success' if passed else 'TestsFailed', 'output': result['output']} # Success if tests passed, TestsFailed if tests failed
    except Exception as e:
        return {'tests_pass': False, 'eval_status': f'{type(e).__name__}: {str(e)}', 'output': traceback.format_exc()} # Failed evaluation
    finally:
        if env is not None:
            env.cleanup()

def write_summary(instance_directory: Path):
    passes = [] # List of bools indicating if the tests passed for each attempt
    for attempt in range(RUNS_PER_BUG): 
        meta_path = instance_directory / str(attempt) / 'meta.json'
        if not meta_path.exists(): # Counts only if the attempt exists (i.e. if the run directory exists, which it will if the run is completed)
            continue
        passes.append(json.loads(meta_path.read_text())['tests_pass']) # Append the tests_pass bool to the list
    summary = {'tests_pass': passes, 'n_pass': sum(passes), 'n_total': len(passes)}
    (instance_directory / 'summary.json').write_text(json.dumps(summary))
    return summary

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
        instance_directory = RUNS / row['instance_id']
        image = 'docker.io/' + row['image_name']
        print(f'[{i}] {row['instance_id']} {image}')
        config['environment']['image'] = image


        for run in range(RUNS_PER_BUG):
            run_directory = instance_directory / str(run)
            traj_path = run_directory / f'{row['instance_id']}.traj.json' # trajectory file


            # Only run if run directory does not exist, unless redo flag is set
            if run_directory.exists() and not args.redo:
                continue

            run_directory.mkdir(parents=True, exist_ok=True)
            print(f'  run: {run}')

            t_start = time.time()

            # Set variables before branching try:
            exit_status = ''
            submission = ''
            error = ''
            env = None
            agent = None
            diff = ''
            base = ''

            try: 
                env = get_environment(config['environment'])
                checkout = checkout_commit(env, row['instance_id'])
                (run_directory / 'checkout.txt').write_text(checkout['output'])

                # If checkout failed, set exit status to CheckoutFailed and continue
                if checkout['returncode'] != 0:
                    exit_status = 'CheckoutFailed'
                else:
                    # Get the base commit hash
                    base = env.execute({'command': 'git rev-parse HEAD'}, timeout=120)['output'].strip()
                    # Set up running
                    model = get_model(config=config['model'])
                    agent = get_agent(
                        model,
                        env,
                        config['agent'],
                        default_type='default' # Necessary? 
                    )

                    # Run agent
                    output = agent.run(TASK, step_limit_aware=config['agent']['step_limit_aware']) # Ensure step_limit_aware is a variable in the config
            
                    exit_status = output.get('exit_status', '')
                    submission = output.get('submission', '') # Final output command from agent

            except Exception as e:
                exit_status = exit_status or f'{type(e).__name__}: {str(e)}' # If we failed after exit_status is set, use it. Otherwise, use the exception name + message.
                error = traceback.format_exc() 
                #print(error)

            finally:
                # If possible, get a diff of changes made by the agent. 
                # Needs to be filtered later to ensure no changes are made to tests when applying the patch.
                if env is not None and exit_status != 'CheckoutFailed':
                    diff = env.execute({'command': f'git add -u && git diff --cached {shlex.quote(base)}'}, timeout=120)['output']
                if env is not None:
                    env.cleanup() # Cleans up container and image
                if agent is not None:
                    agent.save(traj_path) # Saves the trajectory to the file

            # Get the patch of changes made by the agent, filtered to ensure no changes are made to tests.
            patch = strip_diff(diff)
            
            # Write to output files:
            (run_directory / 'model.patch').write_text(diff)
            (run_directory / 'fix.patch').write_text(patch)

            if exit_status == 'CheckoutFailed':
                evaluation = {'tests_pass': False, 'eval_status': 'Skipped', 'output': ''} # Skipped evaluation
            else:
                try:
                    evaluation = evaluate_patch(config, row['instance_id'], patch) # Evaluate the patch
                except Exception as e:
                    evaluation = {'tests_pass': False, 'eval_status': f'{type(e).__name__}: {str(e)}', 'output': traceback.format_exc()} # Failed evaluation

            (run_directory / 'evaluation.json').write_text(evaluation['output']) # Write the evaluation to a file
            (run_directory / 'meta.json').write_text(json.dumps({
                'row': i,                                       # Row index in dataset
                'attempt': run,
                'exit_status': exit_status,                     # Exit status of the agent
                'eval_status': evaluation['eval_status'],       # Evaluation status
                'tests_pass': evaluation['tests_pass'],         # Whether the tests pass
                'submission': submission,                       # Final output command from agent
                'error': error,                                 # Error message from agent
                'duration': round(time.time() - t_start, 1),    # Duration of the run in seconds
                'FAIL_TO_PASS': row['FAIL_TO_PASS'],            # FAIL_TO_PASS tests
                'PASS_TO_PASS': row['PASS_TO_PASS'],            # PASS_TO_PASS tests
            }))


        # Write summary of all runs for this instance (pass/fail counts)
        summary = write_summary(instance_directory)
        # Print progress
        print(f'[{i}] tests_pass={summary['n_pass']}/{summary['n_total']}.')
        #break # TEMP: Just run one instance for now

if __name__ == '__main__':
    main()
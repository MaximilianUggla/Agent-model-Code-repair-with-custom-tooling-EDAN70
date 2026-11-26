from datasets import load_from_disk
import subprocess

ds = load_from_disk('SWE-smith-java-program-repair')

for i in range(min(5, len(ds))):
    image = 'docker.io/' + ds[i]['image_name']    

    tag = f'localhost/swe-java-{i}:latest'

    print('pulling', image, '->', tag)

    subprocess.check_call(['podman', 'pull', image])
    subprocess.check_call(['podman', 'tag', image, tag])
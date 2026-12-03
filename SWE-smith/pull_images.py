from datasets import load_from_disk
import subprocess
import json

ds = load_from_disk('SWE-smith-java-program-repair')

images: dict[str, list[int]] = {}

for i in range(len(ds)):
    image = 'docker.io/' + ds[i]['image_name']    

    if image in images.keys():
        images[image].append(i)
    else:
        images[image] = [i]
        
        print('pulling', image)
    
        subprocess.check_call(['podman', 'pull', image])

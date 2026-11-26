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
        tag = f'localhost/swe-java-{len(images.keys())}:latest'
        
        print('pulling', image, '->', tag)
    
        subprocess.check_call(['podman', 'pull', image])
        subprocess.check_call(['podman', 'tag', image, tag])

with open('image-data.json', 'w') as file:
    file.write(json.dumps(images, indent=2))
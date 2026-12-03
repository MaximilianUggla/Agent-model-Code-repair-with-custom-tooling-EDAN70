# Agent-model-Code-repair-with-custom-tooling-EDAN70

# Setup

## Configuration files
- The main configuration file is `mini.yaml`, which contains most of the configuration for the agent, model, and environment.
- `local.yaml` is a secondary configuration file that is used to import configuration for accessing a local model. `local.yaml.example` is a template for `local.yaml`. For example, authors used the following `local.yaml` to access a local model:
```yaml
model:
  model_name: "openai/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M"
  model_kwargs:
    api_base: "http://localhost:8765/v1"
    api_key: "llama-cpp" # Dummy key. Local inference does not enforce authentication.
```

# License
This repository is covered by the BSD 2-clause, see file [LICENSE](https://github.com/MaximilianUggla/Agent-model-Code-repair-with-custom-tooling-EDAN70/blob/main/LICENSE).

# Credits
The following files in the repository come from:

- [mini.yaml](https://github.com/MaximilianUggla/Agent-model-Code-repair-with-custom-tooling-EDAN70/blob/main/mini.yaml) - modified from the original [mini.yaml](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/config/mini.yaml) config file of the [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) project. Licensed under the [MIT license](https://github.com/MaximilianUggla/Agent-model-Code-repair-with-custom-tooling-EDAN70/blob/main/MIT-LICENSE): Copyright (c) 2025 Kilian A. Lieret and Carlos E. Jimenez.

---

ssh ...

./llama.cpp/build-vulkan/bin/llama-server -ngl 99 -fa 1 -m /opt/huggingface/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf --jinja --port 8765

new terminal:

ssh ...

cd edan70

source JAVA_ENV

source .venv/bin/activate

./run.sh


Init promt:

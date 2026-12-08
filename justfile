set shell := ["sh", "-cu"]
set windows-shell := ["powershell.exe", "-NoLogo", "-Command"]

default:
    @vx just@1.59.0 --list

source-check python_version="3.12.16":
    vx uv run --no-project --python "{{python_version}}" --with build==1.2.2 --with hatchling==1.27.0 --with ruff==0.16.10 --with tomli==2.2.1 python tools/source_checks.py --expected-python "{{python_version}}"

native-check blender *ARGS:
    vx uv run --no-project --python 3.11.15 python tools/run_blender.py --blender "{{blender}}" {{ARGS}}

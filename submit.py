"""Submit one JSON configuration directly to a private workflow using local gh."""
import argparse
import json
import os
import re
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repository", help="OWNER/REPO")
parser.add_argument("workflow", help="Workflow filename")
parser.add_argument("ref", help="Branch or tag")
parser.add_argument("field", help="Workflow input name")
parser.add_argument("--check", action="store_true", help="Validate locally without submitting")
args = parser.parse_args()
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", args.repository):
    sys.exit("Use OWNER/REPO on github.com.")
if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*[.]ya?ml", args.workflow):
    sys.exit("Invalid workflow filename.")
if os.environ.get("GITHUB_ACTIONS"):
    sys.exit("Run locally, outside Actions.")
if sys.stdin.isatty():
    sys.exit("Pipe a JSON object on stdin or redirect a local JSON file.")
try:
    data = json.load(sys.stdin)
    if not isinstance(data, dict) or not data:
        raise ValueError()
    value = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
except ValueError:
    sys.exit("Expected a non-empty JSON object.")
payload = json.dumps({args.field: value}, ensure_ascii=False).encode()
if args.check:
    print("JSON OK. Nothing submitted.")
    sys.exit(0)
env = dict(os.environ)
env.pop("GH_DEBUG", None)
env["GH_HOST"] = "github.com"
try:
    status = subprocess.run(
        ["gh", "repo", "view", args.repository, "--json", "visibility", "--jq", ".visibility"],
        env=env, capture_output=True, check=True,
    )
    if status.stdout.strip() != b"PRIVATE":
        sys.exit("Refusing to submit to a non-private repository.")
    subprocess.run(
        ["gh", "workflow", "run", args.workflow, "--repo", args.repository,
         "--ref", args.ref, "--json"],
        env=env, input=payload, capture_output=True, check=True,
    )
except (OSError, subprocess.CalledProcessError):
    sys.exit("Submission not confirmed. Check gh login and private Actions before retrying.")
print("Request submitted. Check the private repository's Actions page for results.")

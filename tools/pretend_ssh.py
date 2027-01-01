"""Stands in for ssh and scp while test_spread.py runs. The other computer is a folder on this one."""

import json
import os
import shutil
import subprocess
import sys

HOST, WINDOWS = "user@left.example", os.name == "nt"
what, *words = sys.argv[1:]
with open(os.environ["PRETEND_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps([what, *words]) + "\n")
if os.path.exists(os.environ["PRETEND_LOG"] + ".away"):
    sys.exit("ssh: connect to host left.example port 22: Connection timed out")
if what == "ssh":
    host, command = words
    assert host == HOST
    sys.exit(subprocess.run(["powershell", "-NoProfile", "-Command", command] if WINDOWS else ["sh", "-c", command]).returncode)
one, other = (word.removeprefix(f"{HOST}:") for word in words)
assert [one, other] != words, "one of the two is on the other computer"
shutil.copy(one, other)

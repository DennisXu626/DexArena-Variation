#!/bin/bash
# The submission directory must be the checkout's demo/pairpc_overview.
set -eu
umask 077
ulimit -c 0
test -s .runtime/probe_ok.json
exec /usr/bin/timeout -k 7 1950 /usr/bin/python3 -B "$PWD/remote_run.py" meeting

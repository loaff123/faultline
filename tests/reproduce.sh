#!/bin/bash
set -eu
sha256sum -c deps/semantics.sha256
python3 verify.py --full
python3 protocol_test.py
python3 native.py --full
python3 suite.py --full
python3 incidents.py --discover
sha256sum -c deps/incidents.sha256
python3 audit_test.py
python3 build.py
if [ "${1:-}" = --browser ]; then bash tests/webcheck.sh; fi

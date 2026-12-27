#!/usr/bin/env bash
# Run every language port against the shared conformance vectors (Python is the reference).
set -u
cd "$(dirname "$0")"
fail=0
echo "regenerating vectors from the reference implementation..."
python3 gen_vectors.py

run() { local name=$1 dir=$2; shift 2
  if command -v "$1" >/dev/null 2>&1; then ( cd "$dir" && "$@" ) || fail=1
  else echo "$name: SKIPPED (toolchain not installed)"; fi; }

run node node node conformance.js
run go   go   go   run conformance.go
run php  php  php  conformance.php
run ruby ruby ruby conformance.rb
if command -v javac >/dev/null 2>&1; then
  ( cd java && javac Conformance.java && java Conformance ) || fail=1
  rm -f java/Conformance.class
else echo "java: SKIPPED (toolchain not installed)"; fi

echo
[ $fail -eq 0 ] && echo "ALL PORTS CONFORMANT" || { echo "PORT FAILURE"; exit 1; }

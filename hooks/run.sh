#!/bin/sh
# Run a hook script with the first Python that works: Windows often has no `python3`, or only the
# Microsoft Store stub, which exists but fails.
for py in python3 python py; do
  if "$py" -I -c "" </dev/null >/dev/null 2>&1; then
    exec "$py" -I "${0%/*}/$1"
  fi
done
echo "kit hooks: no working Python 3 found (tried python3, python, py)" >&2
exit 1

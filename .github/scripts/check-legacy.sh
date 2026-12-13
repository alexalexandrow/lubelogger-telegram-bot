#!/usr/bin/env bash
# Run from the repository root with a synced virtual environment and local tags.
set -euo pipefail
root=$PWD
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for tag in v1.0.0 v1.1.14; do
  dir="$work/$tag"
  mkdir "$dir"
  git archive "$tag" bot | tar -xf - -C "$dir"
  args=()
  if [[ $tag == v1.0.0 ]]; then args+=(--v1-0); fi
  echo "Testing $tag"
  for stage in seed upgrade rollback restore; do
    source_dir=$root
    if [[ $stage == seed || $stage == rollback ]]; then source_dir=$dir; fi
    (
      cd "$source_dir"
      PYTHONPATH=$source_dir "$root/.venv/bin/python" - "$stage" "${args[@]}" --temporary-dir "$dir" \
        < "$root/.github/scripts/rollback_probe.py"
    )
  done
done

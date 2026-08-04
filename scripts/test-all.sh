#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for skill_dir in "$repo_root"/skills/*; do
  [[ -d "$skill_dir" ]] || continue
  "$repo_root/scripts/validate-skill.sh" "$skill_dir"
  for test_file in "$skill_dir"/tests/test_*.sh; do
    [[ -f "$test_file" ]] || continue
    bash "$test_file"
  done
done

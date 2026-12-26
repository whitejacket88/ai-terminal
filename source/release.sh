#!/usr/bin/env bash
# Makes a GitHub release of the version in the VERSION file. Installed copies of the app update to it.
# Run it in your GitHub copy (github/source), after you committed and pushed. It asks before it publishes anything.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
no() { echo "Not released: $1" >&2; exit 1; }
v=$(tr -d '[:space:]' < VERSION); [[ $v =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || no "the VERSION file has to be a version like 1.2.3."
repo=$(sed -n 's/^REPO = "\(.*\)"$/\1/p' app/updates.py)
[ "$(git rev-parse --show-prefix 2>/dev/null)" = source/ ] || no "run this in the source folder of your GitHub copy."
[[ $(git config --get remote.origin.url) =~ github\.com[:/]"$repo"(\.git)?$ ]] || no "this copy doesn't belong to $repo."
[ -z "$(git status --porcelain)" ] || no "commit your changes first."
branch=$(git branch --show-current); [ "$branch" = main ] || no "you're on '$branch', not on main."
auth=(-c credential.https://github.com.helper= -c 'credential.https://github.com.helper=!gh auth git-credential')
git "${auth[@]}" fetch -q origin main
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || no "this copy and GitHub are not the same. Push or pull first."
if gh release view "v$v" --repo "$repo" >/dev/null 2>&1; then no "v$v is already released. Put a higher number in the VERSION file."; fi
echo "Running the tests..."; tests/all.sh || no "the tests don't pass."
read -rp "Release v$v of $repo? Installed copies will offer it as an update. [y/N] " a; [[ $a = [yY] ]] || no "you said no."
gh release create "v$v" --repo "$repo" --target "$(git rev-parse HEAD)" --title "v$v" --generate-notes

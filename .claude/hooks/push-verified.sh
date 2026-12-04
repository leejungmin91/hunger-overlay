#!/bin/sh
# Stop hook for this project: push commits the agent made by hand after
# verification. It never stages or commits anything itself, so a half-done
# turn is not published. Uncommitted changes are reported, not swept up.
# Always exits 0 so the turn is never blocked.

cat >/dev/null 2>&1
cd "${CLAUDE_PROJECT_DIR:-$PWD}" 2>/dev/null || exit 0
[ "$(git rev-parse --is-inside-work-tree 2>/dev/null)" = true ] || exit 0

say() {
  msg=$(printf '%s' "$1" | tr '[:cntrl:]' ' ' | sed 's/\\/\\\\/g; s/"/\\"/g')
  printf '{"systemMessage":"push-verified: %s"}\n' "$msg"
}

note=""
status=$(git status --porcelain --untracked-files=normal)
dirty=$(printf '%s' "$status" | grep -c . || true)
if [ "$dirty" -gt 0 ]; then
  paths=$(printf '%s\n' "$status" | cut -c4- | head -5 | paste -sd ',' - | sed 's/,/, /g')
  [ "$dirty" -gt 5 ] && paths="$paths (+$((dirty - 5)) more)"
  note=" $dirty uncommitted path(s) left: $paths. Commit them only after the task's checks pass."
fi

branch_ref=$(git symbolic-ref --quiet HEAD) || { [ -n "$note" ] && say "detached HEAD, nothing pushed.$note"; exit 0; }
upstream=$(git for-each-ref --format='%(upstream)' "$branch_ref")
if [ -z "$upstream" ]; then
  [ -n "$note" ] && say "no upstream, nothing pushed.$note"
  exit 0
fi

ahead=$(git rev-list --count "$upstream..HEAD" 2>/dev/null || echo 0)
if [ "$ahead" -eq 0 ]; then
  [ -n "$note" ] && say "nothing to push.$note"
  exit 0
fi

# Push exactly this branch to its upstream, ignoring push.default, pushRemote
# and remote.*.push so no other branch or destination is published.
remote=$(git config "branch.${branch_ref#refs/heads/}.remote")
merge=$(git config "branch.${branch_ref#refs/heads/}.merge")
if [ -z "$remote" ] || [ "$remote" = . ] || [ -z "$merge" ]; then
  say "upstream is not a remote branch, nothing pushed.$note"
  exit 0
fi
err=$(mktemp) || exit 0
if git push --porcelain "$remote" "$branch_ref:$merge" >"$err" 2>&1; then
  say "pushed $ahead commit(s) to ${upstream#refs/remotes/}.$note"
else
  say "push failed: $(cut -c1-300 "$err")$note"
fi
rm -f "$err"
exit 0

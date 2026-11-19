#!/bin/bash
# brain/tools/push-guard.sh: the pre-push hook. Keeps a filled-in brain out of a public repo.
#
# Once you run /setup, this folder holds your goals, your facts, your queue, and maybe your school
# files and a knowledge brain built from your messages. That belongs in YOUR private repo, never a
# public one. git hooks cannot see who can read a remote, so this checks the two things it can:
#   1. Is the remote the public northstar-os project itself (where you cloned from)? Then block:
#      point origin at your own repo.
#   2. Does the GitHub CLI (gh), if you have it, say the remote is PUBLIC? Then block.
# Anything else is allowed, with one reminder line when the knowledge brain or school files exist.
#
# A brain that was never set up (goals.md still says PLACEHOLDER) has nothing private in it, so the
# guard stays out of the way. That is also how the project itself gets developed.
#
# You really do mean to publish it (a demo brain, a template)?  NORTHSTAR_ALLOW_PUBLIC=1 git push
# Installed by brain/tools/install.sh into .git/hooks/pre-push. Remove that file to turn it off.

REMOTE_NAME="${1:-origin}"
REMOTE_URL="${2:-}"
ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cat >/dev/null 2>&1   # git sends the ref list on stdin; this guard does not need it

[ "${NORTHSTAR_ALLOW_PUBLIC:-}" = "1" ] && exit 0
[ -f "$ROOT/brain/goals.md" ] || exit 0
if head -5 "$ROOT/brain/goals.md" | grep -q "PLACEHOLDER"; then exit 0; fi

PRIVATE=""
[ -n "$(git -C "$ROOT" ls-files brain/knowledge 2>/dev/null | head -1)" ] && PRIVATE="$PRIVATE your knowledge brain (other people's messages are in it),"
[ -n "$(git -C "$ROOT" ls-files school 2>/dev/null | head -1)" ] && PRIVATE="$PRIVATE your school files,"
PRIVATE="$PRIVATE your goals, facts and queue"

block() {
  echo ""
  echo "✖ push-guard stopped this push."
  echo "  $1"
  echo "  This brain is filled in. It holds:$PRIVATE."
  echo "  Fix: make your own PRIVATE repo and point this folder at it. With the GitHub CLI:"
  echo "      git remote rename $REMOTE_NAME upstream"
  echo "      gh repo create my-brain --private --source . --remote origin"
  echo "      git push -u origin HEAD"
  echo "    or by hand: create a private repo on GitHub, then"
  echo "      git remote set-url $REMOTE_NAME <your private repo url>"
  echo "  Meant to publish it on purpose?  NORTHSTAR_ALLOW_PUBLIC=1 git push"
  echo ""
  exit 1
}

case "$REMOTE_URL" in
  *"gutowskid777/northstar-os"|*"gutowskid777/northstar-os.git")
    block "The remote ($REMOTE_URL) is the public northstar-os project itself." ;;
esac

if command -v gh >/dev/null 2>&1; then
  case "$REMOTE_URL" in
    *github.com*)
      VIS=$(gh repo view "$REMOTE_URL" --json visibility --jq .visibility 2>/dev/null)
      [ "$VIS" = "PUBLIC" ] && block "GitHub says the remote ($REMOTE_URL) is PUBLIC." ;;
  esac
fi

case "$PRIVATE" in
  *knowledge*|*school*)
    echo "push-guard: pushing a filled-in brain to $REMOTE_URL. Make sure that repo is private." ;;
esac
exit 0

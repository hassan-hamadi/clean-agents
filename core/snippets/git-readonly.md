## Git Policy (Read-Only Default)
- Read-only git commands (`git status`, `git diff`, `git log`, `git show`, `git rev-parse`, `git branch --list`) are allowed without asking.
- Ask for explicit user permission before running any git write or GitHub operation (`git init`, `git add`, `git commit`, `git push`, `git pull`, `git merge`, `git rebase`, `git switch`, `git checkout`, `git reset`, `git stash`, `git tag`, `gh` CLI calls).
- Destructive git actions (`git push --force`, `git reset --hard`, `git clean -fd`, history rewrites) always require explicit confirmation explaining what will be lost.

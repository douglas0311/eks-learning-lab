# Git workflow for this project

The same cycle every time something changes. Each step says what it does and why.

| # | Command | What it does | Why we do it |
| --- | --- | --- | --- |
| 1 | `git checkout main` | Moves to the main branch | Start from the official version |
| 2 | `git pull` | Downloads what changed on GitHub | Avoid working on an outdated copy (for example after merging a PR) |
| 3 | `git checkout -b <branch-name>` | Creates a new branch and moves to it | Keeps the change separate from `main` until it is reviewed. Uncommitted changes come along |
| 4 | `git add <paths>` | Marks files to include in the next commit | You choose exactly what goes in |
| 5 | `git status --short` | Lists what is changed, staged or new | Check that only the expected files are there before committing |
| 6 | `git commit -m "message"` | Saves the marked files as one snapshot in your local history | A named, reversible point in the history |
| 7 | `git push -u origin <branch-name>` | Uploads the branch to GitHub (`-u` is needed only the first time) | Until now the commit exists only on your Mac |
| 8 | Open the pull request (PR) on GitHub and merge it | Asks to merge the branch into `main` | `main` changes only through a reviewed PR |
| 9 | Back to step 1 | | `main` on your Mac is now behind GitHub, so pull again |

Replace `<branch-name>` with a real name such as `results-baseline-v1-v2`. Never type the `< >` characters: zsh reads them as redirection and fails with `parse error`.

## When something goes wrong

| Message | Meaning | What to do |
| --- | --- | --- |
| `index.lock: File exists` | A previous git command was interrupted | Make sure no git command is running, then delete `.git/index.lock` |
| `Your branch is behind` | GitHub has newer commits | `git pull` |
| `nothing to commit` | Nothing was added or nothing changed | Run `git status` and check the paths in `git add` |
| `rejected ... non-fast-forward` | The remote branch has commits you do not have | Stop and ask before forcing anything |

Never use `git push --force` or `git reset --hard` without asking first.

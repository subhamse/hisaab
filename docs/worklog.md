# Work log
## 2026-12-14 · P0-1, P0-2
- Did: WSL Ubuntu 24.04 + Docker Desktop working; created SSH key; pushed repo to GitHub.
- Broke / stuck on: git push said "Repository not found" (404). Cause: the repo didn't exist at the URL my remote pointed to. Fixed by copying the SSH URL from GitHub and using git remote set-url.
- Learned: public vs private SSH keys; "Repository not found" can also mean wrong account or a typo, so check git remote -v and ssh -T first.


# Work log
## 2026-12-14 · P0-1, P0-2
- Did: WSL Ubuntu 24.04 + Docker Desktop working; created SSH key; pushed repo to GitHub.
- Broke / stuck on: git push said "Repository not found" (404). Cause: the repo didn't exist at the URL my remote pointed to. Fixed by copying the SSH URL from GitHub and using git remote set-url.
- Learned: git remote set-url is used to change the URL of a remote repository. It's useful when you need to switch between different remote repositories or change the URL of a remote repository.
- Learned: public vs private ssh keys; "Repository not found" is a common error when you try to push to a remote repository that doesn't exist. Can also be caused by incorrect SSH URL or incorrect remote name.Check git remote -v to see the current remote URLs and ssh -T to test the SSH connection.
## 2026-12-16 . P0-3
- Did: Audited my existing AWS account: Found no running resources. Checked AWS account for existing billable resources. Found no billable resources. Checked MFA, root access key, nothing running(EC2 Global view), and no credits. Created a $10 budget with email alerts. Created an 'admins' group with 'administartor access' policy and an IAM user 'Subham-admin' with MFA in it. Installed and configured AWS CLI. 
- Learned: 
    - Daily works happen with an IAM user.
    - Permissions goes with IAM groups not with IAM users.
    - Access keys live in ~/.aws/credentials outside the repo. If anything leaks, delete the file and regenerate.
    - A budget goes in before the project starts not after first billable resource is created. 



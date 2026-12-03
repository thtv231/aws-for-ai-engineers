# Lesson 12.3: push → test → build → deploy → smoke test → roll back

GitHub Actions deploys Brief on every push that touches the app, **without any AWS key stored in GitHub**.
The job trades a GitHub OIDC token for a role that trusts only your repository and your branch (lesson 12.2).

You need: your own copy of this repository on GitHub (fork it, or push it to a new repository),
the AWS CLI signed in with `aws login` (lesson 3.4), and the GitHub CLI `gh` signed in (`gh auth login`).

## One-time setup (about 5 minutes)

**1. Read your repository's subject prefix.** Repositories created after 2026-07-15 put immutable IDs into the
token's `sub` claim (`repo:your-name@123/your-repo@456`); older ones use `repo:your-name/your-repo`:

```powershell
$prefix = gh api repos/<your-name>/<your-repo>/actions/oidc/customization/sub -q .sub_claim_prefix
$prefix
```

**2. Create the OIDC provider and two roles** (`infra/github-oidc.yaml`):

```powershell
aws cloudformation deploy --stack-name brief-github --template-file infra/github-oidc.yaml `
  --capabilities CAPABILITY_NAMED_IAM --tags project=brief `
  --parameter-overrides GitHubRepo=<your-name>/<your-repo> SubjectPrefix=$prefix Branch=master
```

If the first run fails at "Configure AWS credentials" with `Not authorized to perform sts:AssumeRoleWithWebIdentity`,
the `sub` in the trust policy does not match the token: check the prefix, update the stack, then
`gh run rerun <run-id> --failed`.

- `GitHubProvider`: registers `token.actions.githubusercontent.com` with IAM, once per account.
  Already have one? Add `CreateProvider=false`.
- `brief-github-deploy`: the role the workflow wears. Its trust policy checks two claims:
  `aud = sts.amazonaws.com` and `sub = <prefix>:ref:refs/heads/master`.
  A fork, another branch or another repository is refused.
  It may push the worker image, run change sets on stack `brief`, and pass one role to CloudFormation. That is all.
- `brief-cloudformation`: CloudFormation builds Brief's resources with this role, so the workflow never touches IAM itself.

`Branch` must be the branch you push to: this course's repository uses `master`; new GitHub repositories use `main`
(then also change `branches: [master]` in `.github/workflows/deploy.yml`).

**3. Give the role ARNs to the workflow** as repository **secrets**, and switch deploys on with one **variable**.
An ARN is not a password, but it contains your account number, and the run logs of a public repository are public:
GitHub prints secrets as `***`.

```powershell
$o = aws cloudformation describe-stacks --stack-name brief-github --query "Stacks[0].Outputs" --output json | ConvertFrom-Json
gh secret set AWS_DEPLOY_ROLE_ARN --body ($o | ? OutputKey -eq DeployRoleArn).OutputValue
gh secret set AWS_CFN_ROLE_ARN    --body ($o | ? OutputKey -eq StackRoleArn).OutputValue
gh variable set AWS_DEPLOY --body on
gh secret list; gh variable list
```

In the browser instead: repository → Settings → Secrets and variables → Actions → New repository secret
(and the **Variables** tab for `AWS_DEPLOY`).

Without `AWS_DEPLOY=on` the workflow only runs the tests, so forks stay safe and free.

## Run it

The first run creates the whole stack (about 4 minutes) and waits for one document to come back (about 6 minutes,
the worker starts from zero tasks). Smoke test: `scripts/demo.py <ApiUrl> --timeout 600`.

```powershell
git apply labs/ch12-cicd/1-good-version-log.patch     # a real change: the worker logs its image version
git commit -am "worker: log the image version"; git push
Start-Sleep 10; gh run watch (gh run list -w deploy -L 1 --json databaseId -q ".[0].databaseId") --exit-status   # green
git apply labs/ch12-cicd/2-bad-dockerfile.patch        # a bad change the unit tests cannot see
git commit -am "worker: slimmer image"; git push
Start-Sleep 10; gh run watch (gh run list -w deploy -L 1 --json databaseId -q ".[0].databaseId") --exit-status   # red, rolled back
```

Why the bad version passes the tests: they import `summarize.py` from the source folder,
but the image no longer contains it, so the container stops at its first line.
The worker scales from zero, so ECS's own circuit breaker never sees a deployment to stop;
the smoke test, one real document, is what catches it.

## Clean up (in this order)

```powershell
gh variable delete AWS_DEPLOY; gh secret delete AWS_DEPLOY_ROLE_ARN; gh secret delete AWS_CFN_ROLE_ARN
git revert --no-edit HEAD; git push                     # tests only now
./scripts/teardown.ps1                                  # stack brief first: it still uses brief-cloudformation
aws cloudformation delete-stack --stack-name brief-github
aws cloudformation wait stack-delete-complete --stack-name brief-github
./labs/ch15-capstone/leftovers.ps1
```

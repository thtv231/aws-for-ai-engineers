# Lesson 5.3: five real AccessDenied errors

Run from your laptop; nothing runs on EC2. Costs: one tiny bucket and an on-demand table, cents at most. Delete with `teardown.ps1`.

| # | Do | You see | Fix |
|---|----|---------|-----|
| 1 | `./as-role.ps1 s3 ls s3://brief-iam-lab-<account>` | `not authorized to perform: sts:AssumeRole` (the trust policy names only EC2) | `./grant.ps1 1-trust` |
| 2 | same command | `s3:ListBucket ... because no identity-based policy allows` | `./grant.ps1 2-list` |
| 3 | `./grant.ps1 3-read-wrong`, then `./as-role.ps1 s3api get-object --bucket <b> --key uploads/doc.txt out.txt` | `s3:GetObject ... no identity-based policy allows` (the policy names the bucket, objects are `bucket/*`) | `./grant.ps1 3-read-wrong -Remove; ./grant.ps1 3-read` |
| 4 | `./grant.ps1 4-delete; ./grant.ps1 4-bucket-deny`, then delete `uploads/doc.txt` | `with an explicit deny in a resource-based policy` (an explicit Deny beats every Allow) | change the bucket policy, not the role; `summaries/` still deletes |
| 5 | `./grant.ps1 5-query-wrong`, then query index `by-user` | `dynamodb:Query on resource ...table/<t>/index/by-user` | `./grant.ps1 5-query` (adds `table/<t>/index/*`) |

`s3 cp` shows only `403 Forbidden` for case 3, because it sends a HEAD request first and HEAD answers carry no message; `s3api get-object` shows the full reason.

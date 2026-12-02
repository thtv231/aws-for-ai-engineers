# Lesson 14.3: turn the "project" tag into a cost allocation tag (an account-wide Billing setting; run once).
# The tag must already exist on a resource; Cost Explorer shows costs by tag about 24 hours later.
param([string]$Tag = "project")
aws ce update-cost-allocation-tags-status --cost-allocation-tags-status TagKey=$Tag,Status=Active
aws ce list-cost-allocation-tags --tag-keys $Tag --query "CostAllocationTags[].[TagKey,Status,Type]" --output table

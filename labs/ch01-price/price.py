"""Lesson 1.4: price one Brief document by hand, from the AWS Price List API (the machine-readable price pages).

    python labs/ch01-price/price.py [--docs 1000]

Usage per document (lesson 1.2): 1 API call, 2 Lambda runs (128 MB, 0.1 s each), 4 DynamoDB writes + 1 read,
2 S3 PUTs + 3 GETs, 3 SQS requests, 8 s of worker time (0.25 vCPU, 0.5 GB, one public IPv4), and one model call
(3,200 tokens in, 300 out). The 8 s and the token counts are assumptions: change them to match your documents.
No AWS resources are created; the Price List API is free.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _aws import session  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--docs", type=int, default=1000)
a = p.parse_args()
pricing = session().client("pricing", region_name="us-east-1")  # the Price List API endpoint
LOC = "US East (N. Virginia)"
M, K = 1_000_000, 1_000


def price(service, desc, **flt):
    """On-demand USD price per unit whose description matches desc; for tiered prices, the first tier."""
    filters = [{"Type": "TERM_MATCH", "Field": k, "Value": v} for k, v in flt.items()]
    found = []
    for page in pricing.get_paginator("get_products").paginate(ServiceCode=service, Filters=filters):
        for item in page["PriceList"]:
            for term in json.loads(item)["terms"].get("OnDemand", {}).values():
                for d in term["priceDimensions"].values():
                    usd = float(d["pricePerUnit"].get("USD", 0))
                    if usd > 0 and re.search(desc, d["description"]):
                        found.append((d.get("beginRange", "0") != "0", usd))
    if not found:
        sys.exit(f"no price found: {service} {flt}")
    return min(found)[1]


fargate_h = 0.25 * price("AmazonECS", "vCPU", usagetype="USE1-Fargate-vCPU-Hours:perCPU") \
          + 0.5 * price("AmazonECS", "Memory", usagetype="USE1-Fargate-GB-Hours")
# (line, USD per unit, shown per <scale> units, unit name, units per document)
rows = [
    ("API Gateway", price("AmazonApiGateway", "HTTP API", location=LOC, usagetype="USE1-ApiGatewayHttpRequest"), M, "requests", 1),
    ("Lambda", price("AWSLambda", "Total Requests -", location=LOC, usagetype="Request"), M, "requests", 2),
    ("Lambda", price("AWSLambda", "Total Compute", location=LOC, usagetype="Lambda-GB-Second"), 1, "GB-second", 2 * 0.125 * 0.1),
    ("DynamoDB", price("AmazonDynamoDB", "write request units", location=LOC, usagetype="WriteRequestUnits"), M, "writes", 4),
    ("DynamoDB", price("AmazonDynamoDB", "read request units", location=LOC, usagetype="ReadRequestUnits"), M, "reads", 1),
    ("S3", price("AmazonS3", "PUT", location=LOC, usagetype="Requests-Tier1"), K, "PUTs", 2),
    ("S3", price("AmazonS3", "GET", location=LOC, usagetype="Requests-Tier2"), K, "GETs", 3),
    ("SQS", price("AWSQueueService", "standard requests", location=LOC, usagetype="Requests-RBP"), M, "requests", 3),
    ("Fargate", fargate_h, 1, "task-hour", 8 / 3600),
    ("Public IPv4", price("AmazonVPC", "In-use", location=LOC, usagetype="USE1-PublicIPv4:InUseAddress"), 1, "address-hour", 8 / 3600),
    # The Price List gives Bedrock per 1K tokens; shown per 1M, like the price page.
    ("Bedrock", price("AmazonBedrock", "input-tokens", usagetype="USE1-NovaMicro-input-tokens") / K, M, "input tokens", 3200),
    ("Bedrock", price("AmazonBedrock", "output-tokens", usagetype="USE1-NovaMicro-output-tokens") / K, M, "output tokens", 300),
]
print(f"{'line':<12} {'price':>28}  {'units / doc':>11}  {'USD / doc':>10}")
total, by = 0.0, {}
for line, usd, scale, unit, n in rows:
    cost = n * usd
    total += cost
    by[line] = by.get(line, 0) + cost
    per = {M: "1M ", K: "1K ", 1: ""}[scale] + unit
    print(f"{line:<12} {'$' + format(usd * scale, '.10f').rstrip('0').rstrip('.') + ' / ' + per:>28}  {n:>11.4g}  {cost:>10.7f}")
print(f"\none document: ${total:.6f}")
print(f"{a.docs:,} documents: ${total * a.docs:.2f}")
print("\nwhere the money goes:")
for line, cost in sorted(by.items(), key=lambda kv: -kv[1])[:4]:
    print(f"  {line:<12} {100 * cost / total:5.1f} %")

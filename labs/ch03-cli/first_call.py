"""Lesson 3.4: your first boto3 calls, with the credentials `aws login` left behind (no access keys anywhere).

    python labs/ch03-cli/first_call.py

1. STS: who am I?            (works on every account)
2. Bedrock: which Nova text models can this Region run?   (control plane: a list, no model runs)
3. Bedrock Converse: one short prompt to Nova Micro, and the token counts that come back.
   A new account can wait days for Bedrock access; the script then prints why and stops, without a traceback.
Cost: one Nova Micro call is about 40 tokens, well under $0.0001.
"""
import sys
from pathlib import Path

from botocore.exceptions import ClientError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _aws import session  # noqa: E402

s = session()
arn = s.client("sts").get_caller_identity()["Arn"]
print("1) who am I:", arn.split(":", 5)[-1])  # user/<name>; the account number stays off the screen

models = s.client("bedrock").list_foundation_models(byProvider="Amazon", byOutputModality="TEXT")["modelSummaries"]
nova = sorted(m["modelId"] for m in models if "nova" in m["modelId"] and "ON_DEMAND" in m["inferenceTypesSupported"]
              and "SPEECH" not in m["inputModalities"])  # Sonic models are speech-to-speech
print(f"2) Nova text models on demand in {s.region_name}:", ", ".join(nova))

model = "us.amazon.nova-micro-v1:0"  # a cross-Region inference profile for Nova Micro
try:
    r = s.client("bedrock-runtime").converse(
        modelId=model,
        messages=[{"role": "user", "content": [{"text": "In one sentence: what is a Region in AWS?"}]}],
        inferenceConfig={"maxTokens": 60, "temperature": 0})
except ClientError as e:
    print(f"3) {model}: {e.response['Error']['Code']}: {e.response['Error']['Message']}")
    print("   Bedrock is not open on this account yet (new accounts are often held for verification).")
    print("   Labs run with the extractive summarizer until it opens; lesson 13.4 shows the quota.")
    sys.exit(0)
u = r["usage"]
print(f"3) {model} says:", r["output"]["message"]["content"][0]["text"])
print(f"   tokens in {u['inputTokens']}, out {u['outputTokens']}, latency {r['metrics']['latencyMs']} ms")

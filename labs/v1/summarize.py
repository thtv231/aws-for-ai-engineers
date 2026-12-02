"""Two summarizers behind one function.

- "extractive": free and offline. Picks the highest-scoring sentences by word frequency.
- "bedrock": calls Amazon Nova Micro through the Bedrock Converse API and reports token usage.
"""
import os
import re
from collections import Counter

MODEL_ID = os.environ.get("MODEL_ID", "amazon.nova-micro-v1:0")
MAX_SENTENCES = 3

_WORD = re.compile(r"[a-zA-Z']+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_STOP = set(
    "a an and are as at be but by for from has have in is it its of on or that the this to was were will with".split()
)


def split_sentences(text):
    return [s.strip() for s in _SENTENCE_END.split(text.strip()) if s.strip()]


def extractive(text, max_sentences=MAX_SENTENCES):
    sentences = split_sentences(text)
    if len(sentences) <= max_sentences:
        return {"summary": " ".join(sentences), "input_tokens": 0, "output_tokens": 0, "model": "extractive"}
    freq = Counter(w.lower() for w in _WORD.findall(text) if w.lower() not in _STOP)

    def score(sentence):
        words = [w.lower() for w in _WORD.findall(sentence) if w.lower() not in _STOP]
        return sum(freq[w] for w in words) / (len(words) or 1)

    ranked = sorted(range(len(sentences)), key=lambda i: score(sentences[i]), reverse=True)[:max_sentences]
    summary = " ".join(sentences[i] for i in sorted(ranked))
    return {"summary": summary, "input_tokens": 0, "output_tokens": 0, "model": "extractive"}


def bedrock(text, client=None, model_id=MODEL_ID):
    if client is None:
        import boto3
        from botocore.config import Config

        client = boto3.client("bedrock-runtime", config=Config(retries={"mode": "standard", "max_attempts": 6}))
    response = client.converse(
        modelId=model_id,
        messages=[{"role": "user", "content": [{"text": f"Summarize this document in at most 3 sentences.\n\n{text}"}]}],
        inferenceConfig={"maxTokens": 300, "temperature": 0.2},
    )
    usage = response.get("usage", {})
    return {
        "summary": response["output"]["message"]["content"][0]["text"].strip(),
        "input_tokens": usage.get("inputTokens", 0),
        "output_tokens": usage.get("outputTokens", 0),
        "model": model_id,
    }


def summarize(text, mode=None, client=None):
    mode = mode or os.environ.get("SUMMARIZER", "bedrock")
    if mode == "extractive":
        return extractive(text)
    return bedrock(text, client=client)

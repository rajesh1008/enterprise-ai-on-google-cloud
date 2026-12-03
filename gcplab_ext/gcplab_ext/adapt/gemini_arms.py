"""The three Gemini arms of the Chapter 5B comparison.

STATUS: statically reviewed against the google-genai SDK and the Agent Platform tuning
pages (read 1 December 2026). NOT executed by the book's build: each arm needs a
Google Cloud project with the Agent Platform API enabled. Run with
  GOOGLE_CLOUD_PROJECT=... GOOGLE_CLOUD_LOCATION=europe-west2 GCPLAB_MODEL=gemini-3.5-flash \
  python -m gcplab_ext.adapt.gemini_arms --arm G1
and append the result to the run record yourself; do not merge it with offline arms
without recording the model string, location, date and token counts.

Tuning notes verified on 1 December 2026: supervised fine-tuning supports Gemini 3.8
Flash, 3.5 Flash/Flash-Lite, 3.1 Flash-Lite and 2.5 Pro/Flash/Flash-Lite; preference
tuning only Gemini 2.5 Flash and Flash-Lite; adapter sizes 1, 2, 4, 8, 16 (2.5 Pro up
to 8); tuning jobs for Gemini 3.8 Flash run on the us and eu multi-region endpoints.
"""
from __future__ import annotations
import json
import os
from pathlib import Path

DEFINITIONS = """Classify a UK credit-file notice of correction into exactly one type:
lock     - the person asks lenders not to grant credit (self-exclusion, freeze, fraud block);
password - the person asks lenders to verify identity with an agreed word or phrase first;
dispute  - the person challenges or explains a specific entry on the file;
unclear  - none of the above can be established from the text.
Return JSON {"noc_type": ..., "evidence_quote": ...} quoting the words that decided it."""

SCHEMA = {"type": "object", "properties": {"noc_type": {"type": "string", "enum": ["lock", "password", "dispute", "unclear"]},
                                           "evidence_quote": {"type": "string"}}, "required": ["noc_type", "evidence_quote"]}


def to_sft_jsonl(rows: list[dict], path: Path) -> int:
    """Write the training set in the Gemini supervised-tuning JSONL shape."""
    with path.open("w") as f:
        for r in rows:
            f.write(json.dumps({"systemInstruction": {"role": "system", "parts": [{"text": DEFINITIONS}]},
                                "contents": [{"role": "user", "parts": [{"text": r["text"]}]},
                                             {"role": "model", "parts": [{"text": json.dumps({"noc_type": r["label"], "evidence_quote": ""})}]}]}) + "\n")
    return len(rows)


def _client():
    from google import genai  # google-genai
    return genai.Client(vertexai=True, project=os.environ["GOOGLE_CLOUD_PROJECT"],
                        location=os.environ.get("GOOGLE_CLOUD_LOCATION", "europe-west2"))


def classify(text: str, exemplars: list[dict] | None = None, model: str | None = None) -> dict:
    from google.genai import types
    shots = "".join(f"\nExample: {e['text']}\nType: {e['label']}" for e in (exemplars or []))
    resp = _client().models.generate_content(
        model=model or os.environ.get("GCPLAB_MODEL", "gemini-3.5-flash"),
        contents=f"{DEFINITIONS}{shots}\n\nNotice: {text}",
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json",
                                           response_schema=SCHEMA))
    out = json.loads(resp.text)
    out["usage"] = {"input_tokens": resp.usage_metadata.prompt_token_count,
                    "output_tokens": resp.usage_metadata.candidates_token_count}
    return out


def start_tuning(train_uri: str, validation_uri: str, base_model: str = "gemini-3.5-flash"):
    from google.genai import types
    return _client().tunings.tune(
        base_model=base_model,
        training_dataset=types.TuningDataset(gcs_uri=train_uri),
        config=types.CreateTuningJobConfig(tuned_model_display_name="halcyon-noc-typer-sft",
                                           validation_dataset=types.TuningValidationDataset(gcs_uri=validation_uri),
                                           adapter_size="ADAPTER_SIZE_FOUR"))

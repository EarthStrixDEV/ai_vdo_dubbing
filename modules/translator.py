"""Stage 3 — Typhoon-7B translation to Thai (spec §4.3)."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from .errors import DubbingPipelineError, ErrorCode

log = logging.getLogger(__name__)

# Prompt mirrors spec §4.3 verbatim.
PROMPT_TEMPLATE = (
    "System: You are a professional Thai translator. Translate naturally for "
    "spoken audio dubbing. Preserve sentence rhythm. Output Thai text only. "
    "No explanations.\n"
    'User:   Translate to Thai: "{source}"\n'
    "Assistant: "
)

_EXPLANATION_TAIL = re.compile(r"(?:Translation|Note|Explanation)[:：].*", re.IGNORECASE)


def translate(segments_path: Path, tmp_dir: Path, config: dict[str, Any]) -> Path:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    segments = json.loads(segments_path.read_text(encoding="utf-8"))
    model_id = config.get("model_id", "typhoon-ai/typhoon-7b")
    batch_size = int(config.get("batch_size", 4))
    max_new_tokens = int(config.get("max_new_tokens", 512))

    try:
        bnb = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
        )
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        model = AutoModelForCausalLM.from_pretrained(
            model_id, quantization_config=bnb, device_map="auto"
        )
    except Exception as e:
        raise DubbingPipelineError(
            "translate", ErrorCode.E005, f"Typhoon-7B load failure: {e}"
        ) from e

    log.info("translate: %d segments, batch=%d", len(segments), batch_size)

    translated: list[dict] = []
    for start_idx in range(0, len(segments), batch_size):
        batch = segments[start_idx:start_idx + batch_size]
        prompts = [PROMPT_TEMPLATE.format(source=s["text"]) for s in batch]
        inputs = tokenizer(
            prompts, return_tensors="pt", padding=True, truncation=True
        ).to(model.device)
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
            )
        decoded = tokenizer.batch_decode(outputs, skip_special_tokens=True)
        for seg, prompt, raw in zip(batch, prompts, decoded):
            text_th = _postprocess(raw, prompt)
            if not text_th:
                log.warning("segment %d empty translation -> keep original", seg["id"])
                text_th = seg["text"]
            translated.append({**seg, "text_th": text_th})

    out = tmp_dir / "segments_th.json"
    out.write_text(json.dumps(translated, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("translate: wrote %d translated segments -> %s", len(translated), out)
    return out


def _postprocess(raw: str, prompt: str) -> str:
    text = raw[len(prompt):] if raw.startswith(prompt) else raw
    text = text.split("\n", 1)[0]
    text = _EXPLANATION_TAIL.sub("", text)
    return text.strip().strip('"').strip("'").strip()

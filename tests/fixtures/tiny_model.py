"""Builds a tiny Hugging Face causal LM + a REAL trained byte-level BPE tokenizer on disk.

Purpose: exercise BACKEND_MODE=real (RealBackend, model server, token-ID accounting,
cancellation) without downloading weights. The model has random weights: its OUTPUT IS
MEANINGLESS and its speed says nothing about Qwen/Llama on an M3. It proves the code path,
nothing about model quality or performance.
"""
from __future__ import annotations

import json
import os

CORPUS = [
    "The quick brown fox jumps over the lazy dog.",
    "def add(a, b):\n    return a + b\n",
    "for i in range(10): print(i)",
    "Answer with only the answer. Question: What is the capital of France? Answer: Paris",
    "naïve café résumé façade",
    "東京は日本の首都です。", "Привет, как дела?", "مرحبا بالعالم", "🚀🔥👍 emoji test",
    "Summarize in one sentence. The council approved longer library hours.",
    '{"name": "Alice", "age": 30}',
] * 50


def build(path: str) -> str:
    if os.path.exists(os.path.join(path, "config.json")):
        return path
    import torch
    from tokenizers import ByteLevelBPETokenizer
    from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

    os.makedirs(path, exist_ok=True)
    bpe = ByteLevelBPETokenizer()
    bpe.train_from_iterator(CORPUS, vocab_size=600, min_frequency=1, special_tokens=["<s>", "</s>", "<pad>"])
    from tokenizers.processors import TemplateProcessing
    bpe.post_processor = TemplateProcessing(single="<s> $A", special_tokens=[("<s>", bpe.token_to_id("<s>"))])
    tok = PreTrainedTokenizerFast(tokenizer_object=bpe, bos_token="<s>", eos_token="</s>", pad_token="<pad>")
    tok.save_pretrained(path)
    torch.manual_seed(0)
    cfg = LlamaConfig(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                      num_attention_heads=4, num_key_value_heads=2, max_position_embeddings=1024,
                      bos_token_id=tok.bos_token_id, eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)
    LlamaForCausalLM(cfg).save_pretrained(path)
    json.dump({"WARNING": "random weights; for code-path tests only"}, open(os.path.join(path, "FIXTURE.json"), "w"))
    return path


if __name__ == "__main__":
    import sys
    print(build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/slaforge_tiny_model"))

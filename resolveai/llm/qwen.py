"""Offline Qwen inference using the pinned, locally cached safetensors."""
from functools import lru_cache
from hashlib import file_digest
import json
from pathlib import Path
from threading import RLock

from resolveai.config import settings
from resolveai.llm.provider import Generation, ProviderUnavailable

MODEL = "Qwen2.5-0.5B-Instruct"
MANIFEST = Path(__file__).with_name("manifest.json")
DEFAULT_PATH = settings.database.parent / "models" / MODEL


def verify(path):
    expected = json.loads(MANIFEST.read_text())
    if not path.is_dir() or {p.name for p in path.iterdir()} != set(expected):
        raise ProviderUnavailable("Local Qwen files are missing or unexpected")
    for filename, digest in expected.items():
        file = path / filename
        if file.is_symlink() or not file.is_file():
            raise ProviderUnavailable("Unsafe model file")
        with file.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ProviderUnavailable("Local Qwen checksum mismatch")


class Qwen:
    def __init__(self, device="auto", path=DEFAULT_PATH):
        if device not in {"auto", "cpu", "mps"}:
            raise ValueError("Expected auto, cpu or mps")
        self.preference = device
        self.path = path
        self.device = None
        self.lock = RLock()

    def load(self, device):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        verify(self.path)
        options = {"local_files_only": True, "trust_remote_code": False}
        tokenizer = AutoTokenizer.from_pretrained(self.path, **options)
        model = AutoModelForCausalLM.from_pretrained(
            self.path, **options, use_safetensors=True, torch_dtype=torch.float32,
            attn_implementation="sdpa",
        ).to(device).eval()
        self.model, self.tokenizer, self.device = model, tokenizer, device

    def predict(self, instructions, request, examples):
        import torch

        messages = [{"role": "system", "content": instructions}]
        for example, response in examples:
            messages.extend([{"role": "user", "content": example}, {"role": "assistant", "content": response}])
        # Escape chat-template token delimiters inside untrusted input.
        messages.append({"role": "user", "content": request.replace("<", "＜").replace(">", "＞")})
        template = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(template, return_tensors="pt").to(self.device)
        length = inputs.input_ids.shape[-1]
        with torch.inference_mode():
            ids = self.model.generate(**inputs, max_new_tokens=128, do_sample=False,
                                      temperature=None, top_p=None, top_k=None)
        new_ids = ids[0, length:].tolist()
        text = self.tokenizer.decode(new_ids, skip_special_tokens=True)
        return Generation(text, MODEL, self.device, length, len(new_ids))

    def generate(self, instructions, request, examples=()):
        import torch

        with self.lock:
            device = self.device or ("mps" if self.preference == "auto" and torch.backends.mps.is_available()
                                     else "cpu" if self.preference == "auto" else self.preference)
            try:
                if self.device is None:
                    self.load(device)
                return self.predict(instructions, request, examples)
            except (OSError, ValueError, RuntimeError, NotImplementedError) as exc:
                if self.preference == "auto" and device == "mps" and not isinstance(exc, ProviderUnavailable):
                    self.device = None
                    try:
                        self.load("cpu")
                        return self.predict(instructions, request, examples)
                    except (OSError, ValueError, RuntimeError, NotImplementedError) as retry:
                        raise ProviderUnavailable("Local inference unavailable") from retry
                raise ProviderUnavailable("Local inference unavailable") from exc


@lru_cache(maxsize=3)
def local_planner(device="auto"):
    return Qwen(device)

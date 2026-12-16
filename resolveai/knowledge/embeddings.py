"""Verified, offline Sentence Transformers inference."""
from functools import lru_cache
from hashlib import file_digest, sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import RLock

MANIFEST = Path(__file__).with_name("model_manifest.json")
MANIFEST_BYTES = MANIFEST.read_bytes()
MODEL = json.loads(MANIFEST_BYTES)
MODEL_FINGERPRINT = sha256(MANIFEST_BYTES).hexdigest()


def verify_model(path: Path):
    files = {str(file.relative_to(path)) for file in path.rglob("*") if file.is_file()}
    if files != set(MODEL["sha256"]):
        raise ValueError("Model directory does not match the verified file list")
    for relative, expected in MODEL["sha256"].items():
        file = path / relative
        if file.is_symlink() or not file.resolve().is_relative_to(path.resolve()):
            raise ValueError(f"Missing or external model file: {relative}")
        with file.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Model checksum differs: {relative}")


def import_model(source: Path, destination: Path):
    """Stage an exact copy before publishing it into the local runtime."""
    verify_model(source)
    if destination.exists():
        verify_model(destination)
        return
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with TemporaryDirectory(prefix="model-import-", dir=destination.parent) as temporary:
        staged = Path(temporary) / destination.name
        staged.mkdir(mode=0o700)
        for relative in MODEL["sha256"]:
            output = staged / relative
            output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copyfile(source / relative, output)
            output.chmod(0o600)
        verify_model(staged)
        staged.rename(destination)


class Encoder:
    def __init__(self, path: Path, device: str = "auto"):
        from sentence_transformers import SentenceTransformer
        import torch

        verify_model(path)
        self.lock = RLock()
        self.requested_device = device
        self.device = "mps" if device != "cpu" and torch.backends.mps.is_available() else "cpu"
        if device == "mps" and self.device != "mps":
            raise RuntimeError("PyTorch MPS unavailable")
        try:
            self.model = self.load(SentenceTransformer, path, self.device)
        except (RuntimeError, NotImplementedError):
            if device != "auto" or self.device != "mps":
                raise
            self.device = "cpu"
            self.model = self.load(SentenceTransformer, path, self.device)
        if self.model.get_embedding_dimension() != MODEL["dimensions"]:
            raise ValueError("Unexpected model dimension")

    @staticmethod
    def load(model_class, path, device):
        return model_class(str(path.resolve()), device=device, local_files_only=True,
                           trust_remote_code=False, model_kwargs={"use_safetensors": True})

    def encode(self, texts: list[str]):
        import numpy as np

        with self.lock:
            try:
                vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            except (RuntimeError, NotImplementedError):
                if self.requested_device != "auto" or self.device != "mps":
                    raise
                self.model.to("cpu")
                self.device = "cpu"
                vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            if (vectors.shape != (len(texts), MODEL["dimensions"]) or not np.isfinite(vectors).all()
                    or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)):
                raise ValueError("Invalid embeddings")
            return vectors.tolist()


@lru_cache(maxsize=4)
def encoder(path: Path, device: str):
    return Encoder(path, device)

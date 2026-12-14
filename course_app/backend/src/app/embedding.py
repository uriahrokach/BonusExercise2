from pathlib import Path

from huggingface_hub import snapshot_download
from onnxruntime import InferenceSession
from tokenizers import Tokenizer

MODEL = "BAAI/bge-m3"
# Pinned, because embeddings from different model versions can't be compared.
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
MAX_TOKENS = 8192


class Embedder:
    """Turns text into embeddings with BGE-M3, on this computer."""

    def __init__(self) -> None:
        # Downloads about 2.3 GB the first time, then reads the local copy.
        folder = Path(
            snapshot_download(MODEL, revision=MODEL_REVISION, allow_patterns="onnx/*")
        )
        self.tokenizer = Tokenizer.from_file(str(folder / "onnx" / "tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.session = InferenceSession(folder / "onnx" / "model.onnx")

    def embed(self, text: str) -> list[float]:
        encoding = self.tokenizer.encode(text)
        inputs = {
            "input_ids": [encoding.ids],
            "attention_mask": [encoding.attention_mask],
        }
        [embedding] = self.session.run(["sentence_embedding"], inputs)
        # This model returns a plain array, though the library allows other types.
        return embedding[0].tolist()  # ty: ignore[not-subscriptable]

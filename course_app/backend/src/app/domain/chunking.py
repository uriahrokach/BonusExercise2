import textwrap

# Roughly 500 tokens of English or 800 of Hebrew, which uses more tokens per letter.
MAX_CHUNK_CHARS = 2000


def split_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split text between lines, and inside a line only when it is too long."""
    chunks: list[str] = []
    current = ""
    for line in text.splitlines():
        pieces = [line] if len(line) <= max_chars else textwrap.wrap(line, max_chars)
        for piece in pieces:
            if current and len(current) + 1 + len(piece) > max_chars:
                chunks.append(current.strip())
                current = piece
            else:
                current = f"{current}\n{piece}" if current else piece
    chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk]

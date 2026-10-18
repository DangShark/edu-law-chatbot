"""Complete token-window coverage without silently truncating passages."""


def token_windows(length: int, *, width: int, overlap: int) -> tuple[tuple[int, int], ...]:
    if length < 1 or width < 1 or not 0 <= overlap < width:
        raise ValueError("Invalid token window bounds")
    output = []
    start = 0
    while True:
        end = min(start + width, length)
        output.append((start, end))
        if end == length:
            return tuple(output)
        start = end - overlap

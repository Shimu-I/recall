"""Split a transcript into ordered chunks without cutting segments in half."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Seg:
    index: int
    text: str
    start: float | None
    end: float | None


@dataclass(frozen=True)
class Chunk:
    index: int
    segments: list[Seg]
    # Segments that only repeat the previous chunk's tail (context overlap).
    overlap: int = 0

    @property
    def words(self) -> int:
        return sum(len(s.text.split()) for s in self.segments)


def make_chunks(segments: list[Seg], target_words: int, overlap_segments: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    current: list[Seg] = []
    words = 0
    carried = 0
    for seg in segments:
        seg_words = len(seg.text.split())
        if current and words + seg_words > target_words and len(current) > carried:
            chunks.append(Chunk(len(chunks), current, carried))
            tail = current[-overlap_segments:] if overlap_segments else []
            current, carried = list(tail), len(tail)
            words = sum(len(s.text.split()) for s in current)
        current.append(seg)
        words += seg_words
    if current and len(current) > carried:
        chunks.append(Chunk(len(chunks), current, carried))
    return chunks

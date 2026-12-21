import json
import re
from typing import Any

from app.services.youtube import CaptionTrack, VideoInfo

VID = "dQw4w9WgXcQ"

VTT = """WEBVTT

00:00:01.000 --> 00:00:05.000
Welcome. Today we cover embeddings. An embedding maps text to a vector.

00:00:06.000 --> 00:00:10.000
Check the docs at https://example.org/embeddings for details.

00:00:11.000 --> 00:00:15.000
Step one is to tokenize the text. Step two is to run the model.

00:00:16.000 --> 00:00:20.000
Remember this is important: always normalize your vectors.
"""


class FakeYouTube:
    def __init__(self) -> None:
        self.captions = [
            CaptionTrack("en", "manual", "vtt", "https://www.youtube.com/api/timedtext?lang=en")
        ]
        self.subtitle = VTT
        self.description = "Notes: https://github.com/example/repo"

    def get_info(self, video_id: str) -> VideoInfo:
        return VideoInfo(
            video_id=video_id,
            title="Intro to embeddings",
            channel="Study Channel",
            duration_seconds=600,
            thumbnail_url=None,
            description=self.description,
            language="en",
            captions=self.captions,
        )

    def download_subtitle(self, track: CaptionTrack) -> str:
        return self.subtitle


class FakeLlm:
    """Deterministic stand-in for Ollama. Behaviour is selected by the system prompt."""

    def __init__(self) -> None:
        self.models = ["fake-model:latest"]
        self.calls: list[dict[str, Any]] = []
        self.bad_replies = 0  # number of upcoming calls that return invalid JSON
        self.fail_with: Exception | None = None
        self.on_call: Any = None
        self.hallucinate = False  # add a block with an invented number
        self.check_supported = True  # answer of the second-pass checker

    def list_models(self) -> list[str]:
        return self.models

    def chat_json(self, *, model: str, system: str, user: str, schema: dict[str, Any]) -> str:
        self.calls.append({"model": model, "system": system, "user": user})
        if self.on_call:
            self.on_call(len(self.calls))
        if self.fail_with:
            raise self.fail_with
        if self.bad_replies > 0:
            self.bad_replies -= 1
            return "this is not json"
        if "fact checker" in system:
            return json.dumps({"supported": self.check_supported, "unsupported_details": ["x"]})
        if "extract items" in system:
            ids = [int(x) for x in _segment_ids(user)]
            return json.dumps(
                {
                    "items": [
                        {
                            "kind": "definition",
                            "topic": "Embeddings",
                            "text": "An embedding maps text to a vector.",
                            "source_segments": [ids[0], 999],  # 999 is not a real segment
                        },
                        {
                            "kind": "procedure",
                            "topic": "Embedding workflow",
                            "text": "Tokenize the text, then run the model.",
                            "source_segments": [i for i in ids if i >= 2][:1] or [ids[0]],
                        },
                    ]
                }
            )
        source = user.split("SOURCE SEGMENTS:")[1]
        ids = [int(x) for x in _segment_ids(source)]
        first_text = re.findall(rf"^\[{ids[0]}\] (.*)$", source, flags=re.MULTILINE)[0]
        blocks = [
            {"type": "paragraph", "text": first_text, "source_segments": [ids[0]]},
            {"type": "paragraph", "text": "No source.", "source_segments": [4242]},
        ]
        if self.hallucinate:
            blocks.append(
                {
                    "type": "paragraph",
                    "text": f"{first_text} It costs 500 dollars at https://made-up.dev.",
                    "source_segments": [ids[0]],
                }
            )
        return json.dumps({"blocks": blocks})


def _segment_ids(text: str) -> list[str]:
    return re.findall(r"^\[(\d+)\]", text, flags=re.MULTILINE)

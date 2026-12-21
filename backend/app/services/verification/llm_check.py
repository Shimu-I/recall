"""Optional second-pass check by the local model. It can only add doubt, never remove it."""

from pydantic import BaseModel, ValidationError

from app.services.llm import LlmClient


class Verdict(BaseModel):
    supported: bool
    unsupported_details: list[str] = []


SYSTEM = (
    "You are a strict fact checker. You check whether a note is fully supported by the "
    "transcript excerpt. Mark supported=false if the note adds, changes or exaggerates anything "
    "that the excerpt does not say. List what is unsupported. Respond only as JSON: "
    '{"supported": bool, "unsupported_details": [str]}.'
)


def make_llm_check(llm: LlmClient, model: str):  # type: ignore[no-untyped-def]
    def check(note_text: str, source_text: str) -> tuple[bool, str]:
        user = f"TRANSCRIPT EXCERPT:\n{source_text}\n\nNOTE:\n{note_text}"
        try:
            raw = llm.chat_json(
                model=model, system=SYSTEM, user=user, schema=Verdict.model_json_schema()
            )
            verdict = Verdict.model_validate_json(raw)
        except ValidationError:
            return True, ""  # an unreadable reply is not evidence of a problem
        return verdict.supported, "; ".join(verdict.unsupported_details) or "unspecified"

    return check

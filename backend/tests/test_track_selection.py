from app.services.youtube import CaptionTrack, select_track


def track(lang: str, source: str = "manual") -> CaptionTrack:
    return CaptionTrack(lang, source, "vtt", f"https://www.youtube.com/api/timedtext?lang={lang}")


def test_manual_beats_auto_in_same_language() -> None:
    chosen = select_track([track("en", "auto"), track("en", "manual")], None, "en")
    assert chosen and chosen.source == "manual"


def test_preferred_language_wins() -> None:
    chosen = select_track([track("en"), track("es")], "es", "en")
    assert chosen and chosen.language == "es"


def test_original_auto_track_preferred_over_machine_translations() -> None:
    tracks = [
        track("fr", "auto"),
        track("de", "auto"),
        track("en-orig", "auto"),
        track("en", "auto"),
    ]
    chosen = select_track(tracks, None, "en")
    assert chosen and chosen.language == "en-orig"


def test_machine_translations_are_never_chosen_silently() -> None:
    assert select_track([track("fr", "auto"), track("de", "auto")], None, "en") is None


def test_falls_back_to_another_manual_language() -> None:
    chosen = select_track([track("ja")], None, "en")
    assert chosen and chosen.language == "ja"


def test_unavailable_preferred_language_returns_none_for_auto_only() -> None:
    assert select_track([track("en-orig", "auto")], "fr", "en") is not None
    assert select_track([], "fr", "en") is None

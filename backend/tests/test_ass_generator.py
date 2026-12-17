from app.models import SubtitleWindow
from app.services.ass_generator import WordTimestamp, generate_ass_content


def _sample_words():
    return [
        WordTimestamp("No", 1.00, 1.25),
        WordTimestamp("way", 1.26, 1.55),
        WordTimestamp("chat", 1.56, 1.90),
        WordTimestamp("let's", 2.00, 2.30),
        WordTimestamp("go!", 2.31, 2.80),
    ]


def test_gaming_pop_ass_contains_scale_animation():
    win = SubtitleWindow(start="00:00:01", end="00:00:03", style="gaming_pop", words_per_line=3)
    ass = generate_ass_content([(win, _sample_words())])
    assert "PlayResX: 1920" in ass
    assert "PlayResY: 1080" in ass
    assert "Style: gaming_pop," in ass
    assert "\\t(0,85,\\fscx115\\fscy115)" in ass
    assert "CHAT" in ass


def test_karaoke_highlight_ass_emits_per_word_highlights():
    win = SubtitleWindow(start="00:00:01", end="00:00:03", style="karaoke_highlight", words_per_line=3)
    ass = generate_ass_content([(win, _sample_words())])
    dialogue_lines = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    # 5 words -> 5 timed active-word highlight events
    assert len(dialogue_lines) == 5
    assert "\\c&H0032FF9A&" in ass


def test_neon_glow_and_minimal_clean_presets():
    w_neon = SubtitleWindow(start="00:00:01", end="00:00:03", style="neon_glow", words_per_line=4)
    w_min = SubtitleWindow(start="00:00:04", end="00:00:06", style="minimal_clean", words_per_line=4)
    ass = generate_ass_content([
        (w_neon, _sample_words()[:3]),
        (w_min, [WordTimestamp("Clean", 4.1, 4.5), WordTimestamp("{caption}", 4.6, 5.0)]),
    ])
    assert "\\3c&H00FF00FF&\\bord4\\blur6" in ass
    assert "Style: minimal_clean," in ass
    # Verify curly braces in spoken text are escaped
    assert "\\{caption\\}" in ass

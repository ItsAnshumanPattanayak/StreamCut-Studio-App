from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from ..models import SubtitleStyle, SubtitleWindow, VerticalSubtitleConfig, format_ass_timestamp


@dataclass(frozen=True)
class WordTimestamp:
    word: str
    start: float
    end: float


def _escape_ass_text(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\n", " ")
        .strip()
    )


def _group_words(words: list[WordTimestamp], words_per_line: int) -> list[list[WordTimestamp]]:
    if not words:
        return []
    groups: list[list[WordTimestamp]] = []
    current: list[WordTimestamp] = []
    for w in words:
        if not w.word.strip():
            continue
        # Start a new group if a noticeable pause (>0.45s) occurs or chunk size reached
        if current and (
            len(current) >= words_per_line or (w.start - current[-1].end) > 0.45
        ):
            groups.append(current)
            current = []
        current.append(w)
    if current:
        groups.append(current)
    return groups


def _ass_header(play_res_x: int = 1920, play_res_y: int = 1080) -> str:
    s = play_res_y / 1080.0
    m_lr = int(round(80 * s))
    m_v = int(round(95 * s))
    m_v_min = int(round(85 * s))
    fs_gp = int(round(72 * s))
    fs_kh = int(round(66 * s))
    fs_ng = int(round(68 * s))
    fs_mc = int(round(54 * s))
    return (
        "[Script Info]\n"
        "Title: StreamCut Studio Subtitles\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {play_res_x}\n"
        f"PlayResY: {play_res_y}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        # gaming_pop: Bold white/yellow text, thick black outline
        f"Style: gaming_pop,Impact,{fs_gp},&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,1,0,1,{6*s:.1f},{3*s:.1f},2,{m_lr},{m_lr},{m_v},1\n"
        # karaoke_highlight: Crisp bold white base, active highlight yellow/green
        f"Style: karaoke_highlight,Arial Black,{fs_kh},&H00FFFFFF,&H0000FF7F,&H00000000,&H90000000,"
        f"-1,0,0,0,100,100,0.5,0,1,{5*s:.1f},{2*s:.1f},2,{m_lr},{m_lr},{m_v},1\n"
        # neon_glow: Vibrant cyan primary, magenta glow outline, centered placement (Alignment=5)
        f"Style: neon_glow,Montserrat,{fs_ng},&H00FFFF00,&H00FF00FF,&H00FF00FF,&H00000000,"
        f"-1,0,0,0,100,100,1.5,0,1,{4*s:.1f},0,5,{m_lr},{m_lr},{int(round(40*s))},1\n"
        # minimal_clean: Semi-transparent dark pill background (BorderStyle=3), crisp sans-serif
        f"Style: minimal_clean,Segoe UI,{fs_mc},&H00F8FAFC,&H0094A3B8,&H9611131C,&H9611131C,"
        f"-1,0,0,0,100,100,0,0,3,{16*s:.1f},0,2,{int(round(90*s))},{int(round(90*s))},{m_v_min},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def _format_gaming_pop_line(
    group: list[WordTimestamp],
    font_size: int,
) -> list[str]:
    start_ts = format_ass_timestamp(group[0].start)
    end_ts = format_ass_timestamp(max(group[-1].end, group[0].start + 0.12))
    rendered_words: list[str] = []
    for idx, w in enumerate(group):
        clean = _escape_ass_text(w.word).upper()
        # Highlight alternating / emphatic words in bright yellow (&H0000FFFF&)
        if idx == len(group) - 1 or len(clean) >= 5:
            rendered_words.append(f"{{\\c&H0000FFFF&}}{clean}{{\\c&H00FFFFFF&}}")
        else:
            rendered_words.append(clean)
    body = " ".join(rendered_words)
    anim = f"{{\\fs{font_size}\\fscx80\\fscy80\\t(0,85,\\fscx115\\fscy115)\\t(85,165,\\fscx100\\fscy100)}}"
    return [f"Dialogue: 0,{start_ts},{end_ts},gaming_pop,,0,0,0,,{anim}{body}"]


def _format_karaoke_highlight_lines(
    group: list[WordTimestamp],
    font_size: int,
) -> list[str]:
    """Emit per-word active highlight events so the spoken word glows bright yellow/green."""
    events: list[str] = []
    group_end = max(group[-1].end, group[0].start + 0.15)
    for active_idx, active_word in enumerate(group):
        w_start = active_word.start
        w_end = (
            group[active_idx + 1].start
            if active_idx + 1 < len(group)
            else group_end
        )
        w_end = max(w_end, w_start + 0.06)

        parts: list[str] = []
        for idx, w in enumerate(group):
            clean = _escape_ass_text(w.word)
            if idx == active_idx:
                # Bright yellow-green active highlight + subtle punch
                parts.append(
                    f"{{\\c&H0032FF9A&\\fscx110\\fscy110}}{clean}{{\\c&H00FFFFFF&\\fscx100\\fscy100}}"
                )
            elif idx < active_idx:
                parts.append(f"{{\\c&H0000E5FF&}}{clean}{{\\c&H00FFFFFF&}}")
            else:
                parts.append(clean)

        text = f"{{\\fs{font_size}}}" + " ".join(parts)
        events.append(
            f"Dialogue: 0,{format_ass_timestamp(w_start)},{format_ass_timestamp(w_end)},"
            f"karaoke_highlight,,0,0,0,,{text}"
        )
    return events


def _format_neon_glow_line(
    group: list[WordTimestamp],
    font_size: int,
) -> list[str]:
    start_ts = format_ass_timestamp(group[0].start)
    end_ts = format_ass_timestamp(max(group[-1].end, group[0].start + 0.12))
    words_txt = " ".join(_escape_ass_text(w.word).upper() for w in group)
    # Cyan fill + magenta neon glow via blur & thick outline + pop-in fade
    tag = (
        f"{{\\fs{font_size}\\c&H00FFFF00&\\3c&H00FF00FF&\\bord4\\blur6"
        f"\\fad(70,70)\\fscx95\\fscy95\\t(0,110,\\fscx105\\fscy105)\\t(110,200,\\fscx100\\fscy100)}}"
    )
    return [f"Dialogue: 0,{start_ts},{end_ts},neon_glow,,0,0,0,,{tag}{words_txt}"]


def _format_minimal_clean_line(
    group: list[WordTimestamp],
    font_size: int,
) -> list[str]:
    start_ts = format_ass_timestamp(group[0].start)
    end_ts = format_ass_timestamp(max(group[-1].end, group[0].start + 0.12))
    words_txt = " ".join(_escape_ass_text(w.word) for w in group)
    eff_size = max(32, int(round(font_size * 0.82)))
    tag = f"{{\\fs{eff_size}\\fad(80,80)}}"
    return [f"Dialogue: 0,{start_ts},{end_ts},minimal_clean,,0,0,0,,{tag}{words_txt}"]


def generate_ass_content(
    word_segments: Iterable[tuple[SubtitleWindow, list[WordTimestamp]]],
    play_res_x: int = 1920,
    play_res_y: int = 1080,
) -> str:
    """Build complete .ass subtitle file text from windowed word timestamps."""
    lines: list[str] = [_ass_header(play_res_x=play_res_x, play_res_y=play_res_y)]

    formatters = {
        "gaming_pop": _format_gaming_pop_line,
        "karaoke_highlight": _format_karaoke_highlight_lines,
        "neon_glow": _format_neon_glow_line,
        "minimal_clean": _format_minimal_clean_line,
    }

    scale = play_res_y / 1080.0
    for window, words in word_segments:
        style: SubtitleStyle = window.style
        formatter = formatters.get(style, _format_gaming_pop_line)
        scaled_font_size = max(24, int(round(window.font_size * scale)))
        groups = _group_words(list(words), window.words_per_line)
        for group in groups:
            lines.extend(formatter(group, scaled_font_size))

    return "\n".join(lines) + "\n"


def write_ass_file(
    output_path: Path,
    word_segments: Iterable[tuple[SubtitleWindow, list[WordTimestamp]]],
    play_res_x: int = 1920,
    play_res_y: int = 1080,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = generate_ass_content(
        word_segments=word_segments,
        play_res_x=play_res_x,
        play_res_y=play_res_y,
    )
    output_path.write_text(content, encoding="utf-8")
    return output_path


def hex_to_ass_color(hex_color: str, alpha_hex: str = "00") -> str:
    """Convert HTML #RRGGBB into ASS &HAABBGGRR& (reversed RGB -> BGR byte order)."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected #RRGGBB hex color, got '{hex_color}'")
    rr = cleaned[0:2].upper()
    gg = cleaned[2:4].upper()
    bb = cleaned[4:6].upper()
    aa = alpha_hex.strip().upper().zfill(2)
    return f"&H{aa}{bb}{gg}{rr}&"


def _group_vertical_words(words: list[WordTimestamp], max_words: int = 3) -> list[list[WordTimestamp]]:
    if not words:
        return []
    groups: list[list[WordTimestamp]] = []
    current: list[WordTimestamp] = []
    for w in words:
        if not w.word.strip():
            continue
        if current and (len(current) >= max_words or (w.start - current[-1].end) > 0.42):
            groups.append(current)
            current = []
        current.append(w)
    if current:
        groups.append(current)
    return groups


def generate_vertical_ass_content(
    words: list[WordTimestamp],
    config: VerticalSubtitleConfig,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
) -> str:
    """Build 9:16 portrait .ass subtitle script with word-by-word highlight pop animations."""
    base_ass = hex_to_ass_color(config.base_color, "00")
    highlight_ass = hex_to_ass_color(config.highlight_color, "00")
    font_size = max(36, int(round(play_res_x * 0.07)))
    margin_lr = max(40, int(round(play_res_x * 0.06)))

    if config.position == "center":
        alignment = 5
        margin_v = 0
    elif config.position == "lower_third":
        alignment = 2
        margin_v = int(round(play_res_y * 0.09))
    else:
        # below_gameplay: ~76% down the 9:16 frame
        alignment = 2
        margin_v = int(round(play_res_y * 0.21))

    if config.background == "none":
        border_style = 1
        outline_col = "&H00000000&"
        back_col = "&H80000000&"
        outline_px = max(3, int(round(play_res_x * 0.004)))
        shadow_px = max(2, int(round(play_res_x * 0.003)))
    else:
        border_style = 3
        outline_px = max(10, int(round(play_res_x * 0.013)))
        shadow_px = 0
        if config.background == "dark_translucent":
            outline_col = "&H59000000&"
            back_col = "&H59000000&"
        elif config.background == "solid_black":
            outline_col = "&H00000000&"
            back_col = "&H00000000&"
        else:
            # solid_white
            outline_col = "&H00FFFFFF&"
            back_col = "&H00FFFFFF&"

    header = (
        "[Script Info]\n"
        "Title: StreamCut Studio Vertical Shorts Subtitles\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {play_res_x}\n"
        f"PlayResY: {play_res_y}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: vertical_pop,Impact,{font_size},{base_ass},{highlight_ass},{outline_col},{back_col},"
        f"-1,0,0,0,100,100,1,0,{border_style},{outline_px},{shadow_px},"
        f"{alignment},{margin_lr},{margin_lr},{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    lines: list[str] = [header]
    clean_words = [w for w in words if w.word.strip()]

    if config.pop_style == "single_word_pop":
        for idx, w in enumerate(clean_words):
            w_start = w.start
            w_end = max(w.end, w_start + 0.08)
            if idx + 1 < len(clean_words) and clean_words[idx + 1].start < w_end:
                w_end = max(w_start + 0.06, clean_words[idx + 1].start)
            txt = _escape_ass_text(w.word).upper()
            tag = (
                f"{{\\1c{highlight_ass}\\fscx85\\fscy85"
                f"\\t(0,90,\\fscx115\\fscy115)\\t(90,180,\\fscx100\\fscy100)}}"
            )
            lines.append(
                f"Dialogue: 0,{format_ass_timestamp(w_start)},{format_ass_timestamp(w_end)},"
                f"vertical_pop,,0,0,0,,{tag}{txt}{{\\r}}"
            )
    else:
        # word_highlight_pop: 2-4 uppercase words, active spoken word turns highlight color & pops
        groups = _group_vertical_words(clean_words, max_words=config.words_per_phrase)
        for group in groups:
            group_end = max(group[-1].end, group[0].start + 0.14)
            for active_idx, active_w in enumerate(group):
                w_start = active_w.start
                w_end = group[active_idx + 1].start if active_idx + 1 < len(group) else group_end
                w_end = max(w_end, w_start + 0.06)

                parts: list[str] = []
                for idx, w in enumerate(group):
                    clean = _escape_ass_text(w.word).upper()
                    if idx == active_idx:
                        parts.append(
                            f"{{\\1c{highlight_ass}\\t(0,90,\\fscx112\\fscy112)\\t(90,180,\\fscx100\\fscy100)}}"
                            f"{clean}{{\\r}}"
                        )
                    else:
                        parts.append(f"{{\\1c{base_ass}}}{clean}")

                lines.append(
                    f"Dialogue: 0,{format_ass_timestamp(w_start)},{format_ass_timestamp(w_end)},"
                    f"vertical_pop,,0,0,0,,{' '.join(parts)}"
                )

    return "\n".join(lines) + "\n"


def write_vertical_ass_file(
    output_path: Path,
    words: list[WordTimestamp],
    config: VerticalSubtitleConfig,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = generate_vertical_ass_content(
        words=words,
        config=config,
        play_res_x=play_res_x,
        play_res_y=play_res_y,
    )
    output_path.write_text(content, encoding="utf-8")
    return output_path

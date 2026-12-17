"""Locate review groups and complete bullets in the verbatim extracted source."""

import re
from bisect import bisect_right
from dataclasses import dataclass

_MARKER = re.compile(r"[-*•‣▪◦●]\s+\S")
_SECTIONS = {
    "about", "achievements", "additional experience", "awards", "certifications",
    "coursework", "education", "employment", "employment history", "experience",
    "honors", "leadership", "professional experience", "professional summary",
    "projects", "publications", "qualifications", "relevant experience", "research",
    "research experience", "selected projects", "skills", "summary", "technical skills",
    "volunteer experience", "volunteering", "work experience", "work history",
}
_EXPERIENCE_SECTIONS = {
    "additional experience", "education", "employment", "employment history", "experience",
    "leadership", "professional experience", "projects", "relevant experience", "research",
    "research experience", "selected projects", "volunteer experience", "volunteering",
    "work experience", "work history",
}
_ROLE_SEPARATOR = re.compile(r"\s[|–—@-]\s")
_DATE_END = re.compile(r"\b(?:19\d{2}|20\d{2}|present|current)\s*$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ReviewGroup:
    offset: int
    section: str | None
    experience: str | None = None


@dataclass(frozen=True, slots=True)
class BulletRange:
    start: int
    body: int
    end: int


def _heading(line: str) -> str | None:
    title = line.lstrip("#").strip().removesuffix(":").rstrip()
    return title if title.casefold() in _SECTIONS else None


def _experience_heading(line: str, section: str | None) -> bool:
    if section is None or section.casefold() not in _EXPERIENCE_SECTIONS or len(line) > 160:
        return False
    if line.endswith((".", "!", "?", ";")) or not any(c.isalpha() for c in line):
        return False
    return bool(_ROLE_SEPARATOR.search(line) or _DATE_END.search(line))


class ResumeLayout:
    def __init__(self, text: str):
        self.text = text
        groups = [ReviewGroup(0, None)]
        bullets = []
        start = body = end = None
        marker_indent = 0
        offset = 0
        previous = ""
        for raw in text.splitlines(keepends=True):
            leading = raw.lstrip()
            line = leading.rstrip()
            line_start = offset + len(raw) - len(leading)
            indent = len(raw[:len(raw) - len(leading)].expandtabs())
            line_end = line_start + len(line)
            is_bullet = bool(_MARKER.match(line))
            section = _heading(line)
            can_start_experience = start is None or (indent <= marker_indent and line[:1].isupper())
            experience = (not is_bullet and not section and can_start_experience
                          and _experience_heading(line, groups[-1].section))
            if section or experience:
                groups.append(ReviewGroup(line_start, section or groups[-1].section,
                                          line if experience else None))

            flat_wrap = line[:1].islower() and not previous.endswith((".", "!", "?", ";", ":"))
            continues = (start is not None and bool(line) and not (is_bullet or section or experience)
                         and (indent > marker_indent or flat_wrap))
            if continues:
                end = line_end
            else:
                if start is not None:
                    bullets.append(BulletRange(start, body, end))
                if is_bullet:
                    start, end = line_start, line_end
                    body = start + len(line) - len(line[1:].lstrip())
                    marker_indent = indent
                else:
                    start = body = end = None
            previous = line
            offset += len(raw)
        if start is not None:
            bullets.append(BulletRange(start, body, end))
        self._groups = tuple(groups)
        self._group_offsets = tuple(group.offset for group in groups)
        self._bullets = tuple(bullets)
        self._bullet_offsets = tuple(bullet.start for bullet in bullets)
        self.bullet_excerpts = {text[start:bullet.end] for bullet in bullets for start in (bullet.start, bullet.body)}

    def locate(self, excerpt: str) -> tuple[ReviewGroup | None, BulletRange | None]:
        start = self.text.find(excerpt)
        if start < 0 or self.text.find(excerpt, start + 1) >= 0:
            return None, None
        end = start + len(excerpt)
        group_index = bisect_right(self._group_offsets, start) - 1
        group = self._groups[group_index] if self._groups[group_index].section is not None else None
        if group_index + 1 < len(self._groups) and end > self._groups[group_index + 1].offset:
            group = None
        bullet_index = bisect_right(self._bullet_offsets, start) - 1
        bullet = self._bullets[bullet_index] if bullet_index >= 0 else None
        return group, bullet if bullet is not None and end <= bullet.end else None

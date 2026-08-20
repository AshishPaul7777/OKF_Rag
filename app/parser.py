"""
OKF (Open Knowledge Format) parsing.

An OKF file is:
    ---
    <yaml frontmatter>
    ---
    <markdown body>

Required frontmatter field: `type`.
Optional: title, description, resource, tags, timestamps.
"""
import re
from dataclasses import dataclass, field

import yaml

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)
# Matches standard markdown links to local .md files: [text](target.md) or [text](./sub/target.md)
MD_LINK_RE = re.compile(r"\[[^\]\[]*\]\(([^)\s]+\.md)(?:#[^)]*)?\)")


class OKFParseError(Exception):
    pass


@dataclass
class OKFDocument:
    frontmatter: dict
    body: str
    warnings: list[str] = field(default_factory=list)

    @property
    def type(self) -> str:
        return self.frontmatter.get("type")

    @property
    def title(self) -> str | None:
        return self.frontmatter.get("title")

    @property
    def description(self) -> str | None:
        return self.frontmatter.get("description")

    @property
    def resource(self) -> str | None:
        return self.frontmatter.get("resource")

    @property
    def tags(self) -> list[str]:
        tags = self.frontmatter.get("tags") or []
        if isinstance(tags, str):
            return [t.strip() for t in tags.split(",") if t.strip()]
        return list(tags)


def parse_okf(raw_text: str, source_name: str = "<unknown>") -> OKFDocument:
    """Split frontmatter from body, validate, and return an OKFDocument.

    Raises OKFParseError if the file has no frontmatter block or is missing
    the required `type` field. Missing title/description only produce warnings.
    """
    match = FRONTMATTER_RE.match(raw_text)
    if not match:
        raise OKFParseError(f"{source_name}: no YAML frontmatter block found")

    yaml_block, body = match.group(1), match.group(2)

    try:
        frontmatter = yaml.safe_load(yaml_block) or {}
    except yaml.YAMLError as e:
        raise OKFParseError(f"{source_name}: invalid YAML frontmatter: {e}")

    if not isinstance(frontmatter, dict):
        raise OKFParseError(f"{source_name}: frontmatter must be a YAML mapping")

    if not frontmatter.get("type"):
        raise OKFParseError(f"{source_name}: missing required field 'type'")

    warnings = []
    if not frontmatter.get("title"):
        warnings.append(f"{source_name}: missing optional field 'title'")
    if not frontmatter.get("description"):
        warnings.append(f"{source_name}: missing optional field 'description'")

    return OKFDocument(frontmatter=frontmatter, body=body.strip(), warnings=warnings)


def extract_markdown_links(body: str) -> list[str]:
    """Extract outbound markdown links that point to other .md files (e.g. [text](target.md))."""
    targets = MD_LINK_RE.findall(body)
    # normalize: strip leading "./" and any path, keep just the filename for graph lookups
    normalized = []
    for t in targets:
        t = t.split("/")[-1]
        normalized.append(t)
    # de-dupe, preserve order
    seen = set()
    result = []
    for t in normalized:
        if t not in seen:
            seen.add(t)
            result.append(t)
    return result


def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 150) -> list[str]:
    """Simple recursive-ish splitter: split on paragraphs first, then pack into
    chunks of ~chunk_size chars with overlap. Good enough for POC scale.
    """
    if not text.strip():
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text.strip()]

    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            # paragraph itself too long: hard-split it
            for i in range(0, len(para), chunk_size - overlap):
                piece = para[i:i + chunk_size]
                if current:
                    chunks.append(current)
                    current = ""
                chunks.append(piece)
            continue

        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = para

    if current:
        chunks.append(current)

    # apply overlap between consecutive chunks
    if overlap > 0 and len(chunks) > 1:
        overlapped = [chunks[0]]
        for i in range(1, len(chunks)):
            prev_tail = chunks[i - 1][-overlap:]
            overlapped.append(prev_tail + "\n\n" + chunks[i])
        return overlapped

    return chunks

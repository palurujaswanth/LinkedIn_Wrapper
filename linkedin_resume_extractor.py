#!/usr/bin/env python3
"""Extract resume-ready certifications and achievements from LinkedIn content."""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List
from zipfile import ZipFile

CERTIFICATION_PATTERNS = [
    re.compile(r"\b(earned|completed|passed|achieved|received|obtained)\b.{0,80}\b(certification|certificate|certified|credential|badge)\b", re.IGNORECASE),
    re.compile(r"\b(aws|azure|gcp|google cloud|pmp|scrum master|cissp|comptia|salesforce|oracle|cisco|kubernetes)\b", re.IGNORECASE),
]

ACHIEVEMENT_PATTERNS = [
    re.compile(r"\b(promoted|promotion|award|recognized|honored|won|winner|milestone|achievement|accomplished)\b", re.IGNORECASE),
    re.compile(r"\b(increased|improved|reduced|delivered|launched|built|led|scaled|grew|saved)\b", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?\s*%\b", re.IGNORECASE),
]

NOISE_HASHTAG = re.compile(r"#\w+")
WHITESPACE = re.compile(r"\s+")


@dataclass
class Post:
    source: str
    text: str


@dataclass
class ExtractedItem:
    category: str
    summary: str
    source: str


def clean_text(text: str) -> str:
    text = NOISE_HASHTAG.sub("", text)
    text = text.replace("\n", " ")
    return WHITESPACE.sub(" ", text).strip(" -\t")


def split_sentences(text: str) -> List[str]:
    chunks = re.split(r"(?<=[.!?])\s+", text)
    return [clean_text(chunk) for chunk in chunks if clean_text(chunk)]


def is_certification(sentence: str) -> bool:
    return any(pattern.search(sentence) for pattern in CERTIFICATION_PATTERNS)


def is_achievement(sentence: str) -> bool:
    return any(pattern.search(sentence) for pattern in ACHIEVEMENT_PATTERNS)


def normalize_for_resume(sentence: str) -> str:
    sentence = sentence.strip()
    if not sentence:
        return sentence
    sentence = sentence[0].upper() + sentence[1:]
    if not sentence.endswith("."):
        sentence += "."
    return sentence


def dedupe_items(items: Iterable[ExtractedItem]) -> List[ExtractedItem]:
    seen = set()
    unique: List[ExtractedItem] = []
    for item in items:
        key = (item.category.lower(), item.summary.lower())
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def load_posts_from_json(path: Path) -> List[Post]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("posts", [])

    posts = []
    for idx, row in enumerate(data, start=1):
        if isinstance(row, str):
            posts.append(Post(source=f"json:{idx}", text=row))
        elif isinstance(row, dict):
            text = row.get("text") or row.get("content") or row.get("post") or ""
            src = row.get("id") or row.get("url") or f"json:{idx}"
            if text:
                posts.append(Post(source=str(src), text=str(text)))
    return posts


def load_posts_from_csv(path: Path) -> List[Post]:
    posts = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for idx, row in enumerate(reader, start=1):
            text = row.get("text") or row.get("content") or row.get("ShareCommentary") or row.get("Commentary") or ""
            src = row.get("id") or row.get("url") or row.get("ShareLink") or f"csv:{idx}"
            if text:
                posts.append(Post(source=str(src), text=str(text)))
    return posts


def load_posts_from_text(path: Path) -> List[Post]:
    raw = path.read_text(encoding="utf-8")
    separators = re.split(r"\n\s*\n+", raw)
    return [Post(source=f"txt:{idx}", text=segment.strip()) for idx, segment in enumerate(separators, start=1) if segment.strip()]


def load_posts(path: Path) -> List[Post]:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        return load_posts_from_json(path)
    if suffix == ".csv":
        return load_posts_from_csv(path)
    return load_posts_from_text(path)


def load_posts_from_linkedin_export(zip_path: Path) -> List[Post]:
    if not zip_path.exists():
        raise FileNotFoundError(f"Export zip not found: {zip_path}")

    preferred_csv_patterns = [
        re.compile(r".*shares.*\.csv$", re.IGNORECASE),
        re.compile(r".*posts?.*\.csv$", re.IGNORECASE),
        re.compile(r".*ugc.*\.csv$", re.IGNORECASE),
    ]

    posts: List[Post] = []
    with ZipFile(zip_path) as zf:
        names = zf.namelist()
        candidate_csvs = [name for name in names if name.lower().endswith(".csv")]

        for pattern in preferred_csv_patterns:
            for name in candidate_csvs:
                if pattern.match(name):
                    content = zf.read(name).decode("utf-8", errors="ignore")
                    temp = Path("_temp_linkedin_export.csv")
                    temp.write_text(content, encoding="utf-8")
                    try:
                        posts.extend(load_posts_from_csv(temp))
                    finally:
                        temp.unlink(missing_ok=True)
                    if posts:
                        return posts

        for name in names:
            if not (name.lower().endswith(".txt") or name.lower().endswith(".json")):
                continue
            content = zf.read(name).decode("utf-8", errors="ignore")
            for idx, chunk in enumerate(re.split(r"\n\s*\n+", content), start=1):
                cleaned = clean_text(chunk)
                if len(cleaned) >= 20:
                    posts.append(Post(source=f"{name}:{idx}", text=cleaned))

    return posts


def extract_items(posts: Iterable[Post]) -> List[ExtractedItem]:
    extracted: List[ExtractedItem] = []
    for post in posts:
        for sentence in split_sentences(post.text):
            summary = normalize_for_resume(sentence)
            if is_certification(sentence):
                extracted.append(ExtractedItem("Certification", summary, post.source))
            elif is_achievement(sentence):
                extracted.append(ExtractedItem("Achievement", summary, post.source))
    return dedupe_items(extracted)


def format_markdown(profile_url: str, items: List[ExtractedItem]) -> str:
    certs = [item.summary for item in items if item.category == "Certification"]
    achievements = [item.summary for item in items if item.category == "Achievement"]

    lines = [f"# Resume-ready Highlights for {profile_url}", "", "## Certifications"]
    lines.extend([f"- {line}" for line in certs] or ["- No explicit certification statements were detected."])

    lines.extend(["", "## Achievements"])
    lines.extend([f"- {line}" for line in achievements] or ["- No explicit achievement statements were detected."])

    return "\n".join(lines) + "\n"


def format_plain_resume_block(items: List[ExtractedItem]) -> str:
    certs = [item.summary for item in items if item.category == "Certification"]
    achievements = [item.summary for item in items if item.category == "Achievement"]

    lines = ["CERTIFICATIONS"]
    lines.extend([f"• {line}" for line in certs] or ["• Add relevant certifications here."])
    lines.extend(["", "ACHIEVEMENTS"])
    lines.extend([f"• {line}" for line in achievements] or ["• Add measurable achievements here."])
    return "\n".join(lines) + "\n"


def write_outputs(profile_url: str, items: List[ExtractedItem], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    (output_dir / "resume_highlights.md").write_text(format_markdown(profile_url, items), encoding="utf-8")
    (output_dir / "resume_section.txt").write_text(format_plain_resume_block(items), encoding="utf-8")

    payload = {
        "profile_url": profile_url,
        "count": len(items),
        "items": [asdict(item) for item in items],
    }
    (output_dir / "resume_highlights.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze LinkedIn posts and generate resume-ready highlights.")
    parser.add_argument("--profile-url", required=True, help="LinkedIn profile URL")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Directory for generated files")

    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--posts-file", type=Path, help="Path to posts (.json, .csv, or .txt)")
    source.add_argument("--linkedin-export-zip", type=Path, help="Path to downloaded LinkedIn data export ZIP")

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.linkedin_export_zip:
        posts = load_posts_from_linkedin_export(args.linkedin_export_zip)
    else:
        posts = load_posts(args.posts_file)

    items = extract_items(posts)
    write_outputs(args.profile_url, items, args.output_dir)

    print(f"Processed {len(posts)} posts and extracted {len(items)} highlights.")
    print(f"Created: {args.output_dir / 'resume_highlights.md'}")
    print(f"Created: {args.output_dir / 'resume_section.txt'}")
    print(f"Created: {args.output_dir / 'resume_highlights.json'}")


if __name__ == "__main__":
    main()

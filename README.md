# LinkedIn Resume Highlights Extractor

This project helps you convert LinkedIn content into clean resume bullets for:
- Certifications
- Achievements

It now supports two source modes:
1. A direct posts file (`.json`, `.csv`, `.txt`)
2. A downloaded **LinkedIn Data Export ZIP**

## What this solves

You asked for a tool that takes a LinkedIn user URL and outputs certifications and achievements in a resume-paste format. This CLI does exactly that, using your profile URL plus your post data source.

## Usage

### Option A: Analyze from posts file

```bash
python3 linkedin_resume_extractor.py \
  --profile-url "https://www.linkedin.com/in/example-user/" \
  --posts-file sample_posts.txt \
  --output-dir output
```

### Option B: Analyze from LinkedIn export ZIP

```bash
python3 linkedin_resume_extractor.py \
  --profile-url "https://www.linkedin.com/in/example-user/" \
  --linkedin-export-zip LinkedInDataExport.zip \
  --output-dir output
```

## Supported input formats

- `.json` (array of post strings or objects with `text` / `content`)
- `.csv` (columns such as `text`, `content`, `ShareCommentary`, `Commentary`)
- `.txt` (blank-line-separated posts)
- `.zip` (LinkedIn data export; script auto-discovers likely post/share files)

## Output files

- `output/resume_highlights.md` → human-readable sections
- `output/resume_section.txt` → plain bullet block ready to paste into resume
- `output/resume_highlights.json` → structured data for integrations

## Notes

- This tool does **not** scrape LinkedIn directly.
- Always review generated bullets before adding them to your resume.

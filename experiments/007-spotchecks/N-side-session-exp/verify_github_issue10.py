#!/usr/bin/env python3
"""
Independent read-only GitHub API verification for Item 1:
peterosterlund2/texel#10 and recent commits / tromp/ChessPositionRanking metadata
against experiments/028-side-research/upstream_github_20261206.txt and board #9.
"""

import datetime
import json
import os
import urllib.request

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(OUT_DIR, "verify_github_issue10_output.txt")
AUTHOR_LOG = os.path.abspath(
    os.path.join(OUT_DIR, "..", "..", "028-side-research", "upstream_github_20261206.txt")
)

HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "verifier-exp-independent-check",
}

ENDPOINTS = [
    ("texel_issue_10", "https://api.github.com/repos/peterosterlund2/texel/issues/10"),
    ("texel_issue_10_comments", "https://api.github.com/repos/peterosterlund2/texel/issues/10/comments?per_page=100"),
    ("texel_commits_5", "https://api.github.com/repos/peterosterlund2/texel/commits?per_page=5"),
    ("cpr_commits_5", "https://api.github.com/repos/tromp/ChessPositionRanking/commits?per_page=5"),
    ("cpr_issues_5", "https://api.github.com/repos/tromp/ChessPositionRanking/issues?state=all&per_page=5"),
]


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        status = resp.status
        raw = resp.read().decode("utf-8")
        return status, dict(resp.headers), json.loads(raw), raw


def main():
    lines = []
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines.append(f"# Independent GitHub API Verification Log (verifier-exp)")
    lines.append(f"Timestamp (UTC): {ts}")
    lines.append(f"Author file checked: {AUTHOR_LOG}")
    lines.append("")

    results = {}
    for name, url in ENDPOINTS:
        status, hdrs, data, raw = fetch_json(url)
        results[name] = data
        lines.append(f"## Endpoint: {name}")
        lines.append(f"URL: {url}")
        lines.append(f"HTTP Status: {status}")
        lines.append(f"Date header: {hdrs.get('Date', 'N/A')}")
        lines.append(f"RateLimit remaining: {hdrs.get('X-RateLimit-Remaining', 'N/A')}")
        lines.append("")

    issue = results["texel_issue_10"]
    comments = results["texel_issue_10_comments"]
    texel_commits = results["texel_commits_5"]
    cpr_commits = results["cpr_commits_5"]
    cpr_issues = results["cpr_issues_5"]

    lines.append("=== VERIFIED LIVE FACTS (peterosterlund2/texel#10) ===")
    lines.append(f"html_url:   {issue['html_url']}")
    lines.append(f"state:      {issue['state']}")
    lines.append(f"title:      {issue['title']!r}")
    lines.append(f"author:     {issue['user']['login']!r}")
    lines.append(f"created_at: {issue['created_at']}")
    lines.append(f"updated_at: {issue['updated_at']}")
    lines.append(f"comments_n: {issue['comments']} (fetched {len(comments)})")
    for c in comments:
        lines.append(f"comment id={c['id']} user={c['user']['login']!r} created_at={c['created_at']} updated_at={c['updated_at']} assoc={c['author_association']}")
        lines.append(f"comment body repr: {c['body']!r}")
    lines.append("")

    lines.append("=== VERIFIED LIVE FACTS (latest texel commits) ===")
    for cm in texel_commits[:3]:
        lines.append(f"  {cm['sha'][:10]} | {cm['commit']['author']['date']} | {cm['commit']['message'].splitlines()[0]!r}")
    lines.append("")

    lines.append("=== VERIFIED LIVE FACTS (latest ChessPositionRanking commits & issues) ===")
    for cm in cpr_commits[:3]:
        lines.append(f"  {cm['sha'][:10]} | {cm['commit']['author']['date']} | {cm['commit']['message'].splitlines()[0]!r}")
    for iss in cpr_issues[:5]:
        lines.append(f"  issue #{iss['number']} [{iss['state']}] {iss['created_at']} by {iss['user']['login']}: {iss['title']!r}")
    lines.append("")

    # Strict assertions against #9 claims
    expected_title = "proofgame -f stage 1 can reject legal positions (missing e.p. predecessor; assumed unforced capture)"
    expected_quote = (
        "Thanks, this is much appreciated.\n\n"
        "I can confirm that these are bugs and that the 2M sample is unaffected. "
        "I will also check my `rndfen` sample before pushing the fixes."
    )

    checks = [
        ("issue html_url", issue["html_url"] == "https://github.com/peterosterlund2/texel/issues/10"),
        ("issue state == open", issue["state"] == "open"),
        ("issue title exact match", issue["title"] == expected_title),
        ("issue author == camerononggg", issue["user"]["login"] == "camerononggg"),
        ("issue created_at == 2026-12-04T13:27:35Z", issue["created_at"] == "2026-12-04T13:27:35Z"),
        ("issue updated_at == 2026-12-05T13:10:27Z", issue["updated_at"] == "2026-12-05T13:10:27Z"),
        ("comment count == 1", len(comments) == 1),
        ("comment id == 7438524486", comments[0]["id"] == 7438524486),
        ("comment user == peterosterlund2", comments[0]["user"]["login"] == "peterosterlund2"),
        ("comment author_association == OWNER", comments[0]["author_association"] == "OWNER"),
        ("comment created_at == 2026-12-05T13:10:27Z", comments[0]["created_at"] == "2026-12-05T13:10:27Z"),
        ("comment body exact verbatim match", comments[0]["body"].replace("\r\n", "\n") == expected_quote),
        ("latest texel commit sha prefix == b1883f8ddf", texel_commits[0]["sha"].startswith("b1883f8ddf")),
        ("latest texel commit author date == 2026-09-19T22:26:54Z", texel_commits[0]["commit"]["author"]["date"] == "2026-09-19T22:26:54Z"),
        ("latest cpr commit sha prefix == e7882b74f4", cpr_commits[0]["sha"].startswith("e7882b74f4")),
        ("latest cpr commit msg == fix incorrect ep counts bug", cpr_commits[0]["commit"]["message"].splitlines()[0] == "fix incorrect ep counts bug"),
    ]

    # Also verify author's saved log contains matching JSON objects
    with open(AUTHOR_LOG, "r", encoding="utf-8") as f:
        author_text = f.read()

    checks.extend([
        ("author log contains exact issue JSON title", json.dumps(expected_title) in author_text),
        ("author log contains exact comment id 7438524486", '"id":7438524486' in author_text),
        ("author log contains exact verbatim comment body", json.dumps(expected_quote) in author_text or json.dumps(comments[0]["body"]) in author_text),
        ("author log contains b1883f8ddf", "b1883f8ddf28802871a5ae0b1e930982bac40d37" in author_text),
        ("author log contains e7882b74f4", "e7882b74f4" in author_text),
    ])

    lines.append("=== ASSERTION RESULTS ===")
    failures = 0
    for label, ok in checks:
        status_str = "PASS" if ok else "FAIL"
        lines.append(f"  [{status_str}] {label}")
        if not ok:
            failures += 1

    lines.append("")
    lines.append(f"SUMMARY: {len(checks) - failures}/{len(checks)} checks passed, {failures} failures.")
    lines.append("")
    lines.append("=== RAW JSON: texel_issue_10_comments ===")
    lines.append(json.dumps(comments, indent=2))

    report = "\n".join(lines) + "\n"
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

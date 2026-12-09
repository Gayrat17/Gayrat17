"""Generate GitHub stats SVG cards using the workflow's built-in GITHUB_TOKEN.

Outputs:
  assets/stats.svg       - stars, commits, PRs, issues, contributions, followers
  assets/top-langs.svg   - most used languages across owned public repos
"""
import html
import json
import os
import urllib.request

USER = os.environ.get("GH_USER", "Gayrat17")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = "assets"

BG, BORDER = "#1a1b27", "#1a1b27"
TITLE, TEXT, ICON = "#70a5fd", "#38bdae", "#bf91f3"

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    name
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions }
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER,
                 isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def gql(variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        data = json.load(resp)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def fetch():
    cursor, repos, user = None, [], None
    while True:
        page = gql({"login": USER, "cursor": cursor})
        user = user or page
        repos += page["repositories"]["nodes"]
        info = page["repositories"]["pageInfo"]
        if not info["hasNextPage"]:
            break
        cursor = info["endCursor"]

    langs = {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#858585"
            size, _ = langs.get(name, (0, color))
            langs[name] = (size + edge["size"], color)

    cc = user["contributionsCollection"]
    return {
        "name": user["name"] or USER,
        "stars": sum(r["stargazerCount"] for r in repos),
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "contribs": cc["contributionCalendar"]["totalContributions"],
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "followers": user["followers"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "langs": sorted(langs.items(), key=lambda kv: kv[1][0], reverse=True)[:8],
    }


STYLE = f"""<style>
  .title {{ font: 600 18px 'Segoe UI', Ubuntu, sans-serif; fill: {TITLE}; }}
  .label {{ font: 600 14px 'Segoe UI', Ubuntu, sans-serif; fill: {TEXT}; }}
  .value {{ font: 700 14px 'Segoe UI', Ubuntu, sans-serif; fill: {TEXT}; }}
  .lang  {{ font: 400 12px 'Segoe UI', Ubuntu, sans-serif; fill: {TEXT}; }}
  .dot   {{ fill: {ICON}; }}
</style>"""


def card(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">'
        f"{STYLE}"
        f'<rect x="0.5" y="0.5" rx="6" width="{width - 1}" height="{height - 1}" '
        f'fill="{BG}" stroke="{BORDER}"/>'
        f'<text x="25" y="35" class="title">{html.escape(title)}</text>'
        f"{body}</svg>"
    )


def stats_svg(s):
    rows = [
        ("Total Stars", s["stars"]),
        ("Commits (last year)", s["commits"]),
        ("Contributions (last year)", s["contribs"]),
        ("Pull Requests", s["prs"]),
        ("Issues", s["issues"]),
        ("Public Repos", s["repos"]),
        ("Followers", s["followers"]),
    ]
    body = ""
    for i, (label, value) in enumerate(rows):
        y = 70 + i * 25
        body += (
            '<g>'
            f'<circle cx="31" cy="{y - 5}" r="4" class="dot"/>'
            f'<text x="45" y="{y}" class="label">{label}:</text>'
            f'<text x="260" y="{y}" class="value">{value:,}</text></g>'
        )
    return card(400, 70 + len(rows) * 25, f"{s['name']}'s GitHub Stats", body)


def langs_svg(s):
    langs = s["langs"]
    total = sum(size for _, (size, _) in langs) or 1
    width, bar_w = 350, 300
    body, x = '<mask id="m"><rect x="25" y="55" width="300" height="8" rx="4" fill="#fff"/></mask><g mask="url(#m)">', 25.0
    for name, (size, color) in langs:
        w = bar_w * size / total
        body += f'<rect x="{x:.2f}" y="55" width="{w:.2f}" height="8" fill="{color}"/>'
        x += w
    body += "</g>"
    for i, (name, (size, color)) in enumerate(langs):
        col, row = i % 2, i // 2
        cx, cy = 30 + col * 155, 90 + row * 25
        body += (
            '<g>'
            f'<circle cx="{cx}" cy="{cy - 4}" r="5" fill="{color}"/>'
            f'<text x="{cx + 12}" y="{cy}" class="lang">{html.escape(name)} '
            f"{100 * size / total:.1f}%</text></g>"
        )
    rows = max(1, (len(langs) + 1) // 2)
    return card(width, 80 + rows * 25, "Most Used Languages", body)


def main():
    s = fetch()
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(f"{OUT_DIR}/stats.svg", "w") as f:
        f.write(stats_svg(s))
    with open(f"{OUT_DIR}/top-langs.svg", "w") as f:
        f.write(langs_svg(s))
    print(json.dumps({k: v for k, v in s.items() if k != "langs"}), [n for n, _ in s["langs"]])


if __name__ == "__main__":
    main()

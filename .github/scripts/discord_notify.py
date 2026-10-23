#!/usr/bin/env python3
"""Gửi thông báo của nhóm Padminton lên Discord.

Các lệnh:
  digest     Tóm tắt board GitHub Project mỗi sáng      -> DISCORD_DIGEST_WEBHOOK
  weekly     Tổng kết tuần (chạy tối thứ 6)             -> DISCORD_DIGEST_WEBHOOK
  reminders  Nhắc deadline PA + weekly report           -> DISCORD_REMINDER_WEBHOOK
  meeting    Nhắc họp tuần (tag @everyone)              -> DISCORD_REMINDER_WEBHOOK
  metrics    Bảng §2.5 Metrics cho weekly report         -> DISCORD_DIGEST_WEBHOOK

Biến môi trường:
  PROJECT_TOKEN        classic PAT có quyền read:project + repo (cho digest/weekly)
  PROJECT_NUMBER       số của GitHub Project (trong URL .../projects/<số>)
  DISCORD_DIGEST_WEBHOOK, DISCORD_REMINDER_WEBHOOK
  DISCORD_USER_MAP     (tùy chọn) JSON {"github_login": "discord_user_id"} để tag đúng người
  DISCORD_LEAD_MENTION (tùy chọn) ví dụ "<@&123456789>" (role Lead/PM) hoặc "<@123...>"
  DRY_RUN=1            in ra màn hình thay vì gửi lên Discord

Chỉ dùng thư viện chuẩn của Python, không cần pip install.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

VN_TZ = dt.timezone(dt.timedelta(hours=7))
ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / ".github/discord/config.json").read_text(encoding="utf-8"))
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
VN_WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def now_vn() -> dt.datetime:
    override = os.environ.get("NOW_OVERRIDE")  # dùng khi test, ví dụ 2026-10-16T20:00
    if override:
        return dt.datetime.fromisoformat(override).replace(tzinfo=VN_TZ)
    return dt.datetime.now(VN_TZ)


# ---------------------------------------------------------------- Discord
def post_discord(webhook_env: str, payload: dict) -> None:
    if os.environ.get("DRY_RUN") == "1":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    url = os.environ.get(webhook_env)
    if not url:
        sys.exit(f"Thiếu secret {webhook_env}")
    payload.setdefault("username", "Padminton Bot")
    payload.setdefault("allowed_mentions", {"parse": ["users", "roles"]})
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "padminton-discord-notify"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        if resp.status >= 300:
            sys.exit(f"Discord trả về {resp.status}")


def mention(login: str) -> str:
    try:
        user_map = json.loads(os.environ.get("DISCORD_USER_MAP") or "{}")
    except json.JSONDecodeError:
        user_map = {}
    return f"<@{user_map[login]}>" if login in user_map else f"@{login}"


def lead_mention() -> str:
    return os.environ.get("DISCORD_LEAD_MENTION") or "Lead/PM"


# ---------------------------------------------------------------- GitHub Project
QUERY = """
query($login: String!, $number: Int!, $cursor: String) {
  OWNER(login: $login) {
    projectV2(number: $number) {
      title
      url
      items(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          updatedAt
          fieldValues(first: 20) {
            nodes {
              ... on ProjectV2ItemFieldSingleSelectValue { name field { ... on ProjectV2FieldCommon { name } } }
              ... on ProjectV2ItemFieldNumberValue { number field { ... on ProjectV2FieldCommon { name } } }
              ... on ProjectV2ItemFieldDateValue { date field { ... on ProjectV2FieldCommon { name } } }
            }
          }
          content {
            __typename
            ... on Issue { number title url state assignees(first: 5) { nodes { login } } }
            ... on PullRequest { number title url state assignees(first: 5) { nodes { login } } }
            ... on DraftIssue { title assignees(first: 5) { nodes { login } } }
          }
        }
      }
    }
  }
}
"""


def graphql(query: str, variables: dict, token_env: str = "PROJECT_TOKEN") -> dict:
    token = os.environ.get(token_env)
    if not token:
        sys.exit(f"Thiếu secret {token_env}")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "padminton-discord-notify"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read())
    if data.get("errors"):
        sys.exit(f"GitHub GraphQL lỗi: {data['errors']}")
    return data["data"]


def load_items() -> tuple[str, str, list[dict]]:
    """Trả về (tên project, url, danh sách item đã chuẩn hóa)."""
    sample = os.environ.get("SAMPLE_PROJECT_JSON")  # dùng khi test offline
    if sample:
        data = json.loads(Path(sample).read_text(encoding="utf-8"))
        return data["title"], data["url"], data["items"]

    owner_key = "organization" if CONFIG.get("project_owner_type") == "organization" else "user"
    query = QUERY.replace("OWNER", owner_key)
    number = int(os.environ["PROJECT_NUMBER"])
    items, cursor, title, url = [], None, "", ""
    while True:
        data = graphql(query, {"login": CONFIG["project_owner"], "number": number, "cursor": cursor})
        project = data[owner_key]["projectV2"]
        title, url = project["title"], project["url"]
        for node in project["items"]["nodes"]:
            items.append(normalize(node))
        page = project["items"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]
    return title, url, items


def normalize(node: dict) -> dict:
    fields = {}
    for fv in node["fieldValues"]["nodes"]:
        if not fv or "field" not in fv:
            continue
        name = fv["field"].get("name")
        for key in ("name", "number", "date"):
            if key in fv:
                fields[name] = fv[key]
                break
    content = node.get("content") or {}

    def pick_date(candidates: list[str]) -> str | None:
        for c in candidates:
            if fields.get(c):
                return fields[c]
        return None

    return {
        "number": content.get("number"),
        "title": content.get("title", "(không có tiêu đề)"),
        "url": content.get("url"),
        "state": content.get("state"),
        "assignees": [a["login"] for a in (content.get("assignees") or {}).get("nodes", [])],
        "status": fields.get(CONFIG["status_field"]) or "No status",
        "estimate": fields.get(CONFIG["estimate_field"]),
        "start": pick_date(CONFIG["start_date_fields"]),
        "due": pick_date(CONFIG["due_date_fields"]),
        "updated_at": node["updatedAt"],
    }


def due_info(it: dict, today: dt.date) -> tuple[int | None, str]:
    """(số ngày còn lại, nhãn ngắn). Âm = đã trễ. None = chưa có ngày."""
    if not it.get("due"):
        return None, ""
    due = dt.date.fromisoformat(it["due"][:10])
    left = (due - today).days
    if it.get("status") == "Done":
        return left, f"📅 {due:%d/%m}"
    if left < 0:
        return left, f"🔴 trễ {-left} ngày (hạn {due:%d/%m})"
    if left == 0:
        return left, f"🟠 hạn **hôm nay** {due:%d/%m}"
    if left <= CONFIG["due_soon_days"]:
        return left, f"🟡 còn {left} ngày (hạn {due:%d/%m})"
    return left, f"📅 hạn {due:%d/%m}"


def timeline(it: dict) -> str:
    if not it.get("due"):
        return ""
    start = dt.date.fromisoformat(it["start"][:10]) if it.get("start") else None
    due = dt.date.fromisoformat(it["due"][:10])
    return f"{start:%d/%m} → {due:%d/%m}" if start and start != due else f"{due:%d/%m}"


def fmt_item(it: dict, with_owner: bool = True, today: dt.date | None = None) -> str:
    ref = f"[#{it['number']}]({it['url']})" if it.get("number") else "•"
    owners = ", ".join(mention(a) for a in it["assignees"]) if it["assignees"] else "⚠️ chưa ai nhận"
    line = f"{ref} {it['title']}" + (f" — {owners}" if with_owner else "")
    if today is not None:
        _, label = due_info(it, today)
        if label:
            line += f" · {label}"
    return line


def by_due(items: list[dict]) -> list[dict]:
    return sorted(items, key=lambda i: (i.get("due") is None, i.get("due") or ""))


def clip(lines: list[str], limit: int = 15, max_chars: int = 1000) -> str:
    """Ghép dòng cho 1 field embed: tối đa `limit` dòng và `max_chars` ký tự, không cắt ngang dòng."""
    if not lines:
        return "_(trống)_"
    out: list[str] = []
    for i, line in enumerate(lines):
        rest = len(lines) - i
        more = f"…và {rest} task nữa"
        if len(out) >= limit or len("\n".join(out + [line, more])) > max_chars:
            out.append(more)
            break
        out.append(line)
    return "\n".join(out)


def age_days(iso: str, now: dt.datetime) -> float:
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (now - t).total_seconds() / 86400


# ---------------------------------------------------------------- commands
def cmd_digest() -> None:
    now = now_vn()
    title, url, items = load_items()
    by_status: dict[str, list[dict]] = {}
    for it in items:
        by_status.setdefault(it["status"], []).append(it)

    order = CONFIG["status_order"] + sorted(set(by_status) - set(CONFIG["status_order"]))
    summary = " · ".join(f"**{s}** {len(by_status.get(s, []))}" for s in order if s in by_status or s in CONFIG["status_order"])

    today = now.date()
    open_items = [i for i in items if i["status"] != "Done"]
    overdue = [i for i in open_items if (due_info(i, today)[0] or 0) < 0]
    soon = [i for i in open_items if (d := due_info(i, today)[0]) is not None and 0 <= d <= CONFIG["due_soon_days"]]
    starting = [i for i in by_status.get("To do", [])
                if i.get("start") and (dt.date.fromisoformat(i["start"][:10]) - today).days <= CONFIG["due_soon_days"]]

    fields = []
    if overdue or soon:
        summary += f"\n🔴 Trễ hạn: **{len(overdue)}** · ⏰ Hạn trong {CONFIG['due_soon_days']} ngày: **{len(soon)}**"
    if overdue:
        fields.append({"name": f"🔴 Trễ hạn ({len(overdue)})",
                       "value": clip([fmt_item(i, today=today) for i in by_due(overdue)])[:1024]})
    if starting:
        fields.append({"name": f"🚀 Sắp/đã tới ngày bắt đầu nhưng còn ở To do ({len(starting)})",
                       "value": clip([f"{fmt_item(i)} · bắt đầu {timeline(i)}" for i in by_due(starting)])[:1024]})
    for status in ("In progress", "In review"):
        group = by_due(by_status.get(status, []))
        fields.append({"name": f"{status} ({len(group)})",
                       "value": clip([fmt_item(i, today=today) for i in group])[:1024]})

    warnings = []
    stale = CONFIG["in_review_stale_days"]
    for it in by_status.get("In review", []):
        if age_days(it["updated_at"], now) >= stale:
            warnings.append(f"⏳ {fmt_item(it)} nằm ở In review ≥ {stale} ngày, cần người review")
    for it in open_items:
        if not it["assignees"]:
            warnings.append(f"🙋 {fmt_item(it, with_owner=False)} chưa có người nhận")
        if not it.get("due"):
            warnings.append(f"📅 {fmt_item(it, with_owner=False)} chưa có ngày trên Roadmap")
        if it["status"] in ("To do", "In progress") and it.get("estimate") in (None, 0):
            warnings.append(f"📏 {fmt_item(it, with_owner=False)} chưa có Estimate")
    if warnings:
        fields.append({"name": "Cần xử lý", "value": clip(warnings, 10)[:1024]})

    post_discord("DISCORD_DIGEST_WEBHOOK", {"embeds": [{
        "title": f"☀️ Board sáng {VN_WEEKDAYS[now.weekday()]} {now:%d/%m} — {title}",
        "url": url,
        "description": summary,
        "color": 0x2ECC71,
        "fields": fields,
    }]})


def cmd_weekly() -> None:
    now = now_vn()
    title, url, items = load_items()
    week = course_week(now.date())
    today = now.date()
    done = [i for i in items if i["status"] == "Done" and age_days(i["updated_at"], now) <= 7]
    doing = by_due([i for i in items if i["status"] in ("In progress", "In review")])
    todo = [i for i in items if i["status"] == "To do"]
    overdue = by_due([i for i in items if i["status"] != "Done" and (due_info(i, today)[0] or 0) < 0])
    next_week = by_due([i for i in items if i["status"] != "Done"
                        and (d := due_info(i, today)[0]) is not None and 0 <= d <= 7])

    per_person: dict[str, int] = {}
    for it in done:
        for a in it["assignees"] or ["(chưa gán)"]:
            per_person[a] = per_person.get(a, 0) + 1
    contrib = ", ".join(f"{mention(a) if a != '(chưa gán)' else a}: {n}" for a, n in sorted(per_person.items())) or "_(chưa có)_"

    post_discord("DISCORD_DIGEST_WEBHOOK", {"embeds": [{
        "title": f"📊 Tổng kết tuần {week} — {title}",
        "url": url,
        "description": ("Dùng phần này để viết weekly report "
                        f"`W{week}-status` (Done → Completed, In progress → Next week, Cần xử lý → Issues/Risks)."),
        "color": 0x3498DB,
        "fields": [
            {"name": f"✅ Done trong 7 ngày ({len(done)})", "value": clip([fmt_item(i) for i in done])[:1024]},
            {"name": f"🔨 Đang làm ({len(doing)})",
             "value": clip([f"[{i['status']}] " + fmt_item(i, today=today) for i in doing])[:1024]},
            {"name": f"🔴 Trễ hạn ({len(overdue)}) → ghi vào Issues/Risks",
             "value": clip([fmt_item(i, today=today) for i in overdue])[:1024]},
            {"name": f"📆 Hạn trong 7 ngày tới ({len(next_week)}) → Plan for next week",
             "value": clip([f"{fmt_item(i)} · {timeline(i)}" for i in next_week])[:1024]},
            {"name": "📋 Còn trong To do", "value": f"{len(todo)} task", "inline": True},
            {"name": "👥 Task Done theo người", "value": contrib[:1024], "inline": True},
        ],
    }]})


def week1_start() -> dt.date:
    return dt.date.fromisoformat(CONFIG["course_week1_start"])


def course_week(day: dt.date) -> int:
    """Tuần học (1, 2, …). Tuần bắt đầu từ ngày trong course_week1_start (thứ 5)."""
    return (day - week1_start()).days // 7 + 1


def week_end(week: int) -> dt.datetime:
    """23:59 ngày cuối của tuần học (ngày thứ 7 tính từ ngày bắt đầu tuần)."""
    last_day = week1_start() + dt.timedelta(weeks=week - 1, days=6)
    return dt.datetime.combine(last_day, dt.time(23, 59), VN_TZ)


def report_deadline(week: int) -> dt.datetime | None:
    """Thời điểm deadline weekly report nằm trong tuần học `week`, hoặc None nếu chưa cấu hình."""
    wr = CONFIG["weekly_report"]
    if not wr.get("deadline_weekday") or not wr.get("deadline_time"):
        return None
    first = week1_start() + dt.timedelta(weeks=week - 1)
    offset = (WEEKDAYS.index(wr["deadline_weekday"]) - first.weekday()) % 7
    hh, mm = map(int, wr["deadline_time"].split(":"))
    return dt.datetime.combine(first + dt.timedelta(days=offset), dt.time(hh, mm), VN_TZ)


def report_exists(week: int) -> str | None:
    for pattern in CONFIG["weekly_report"]["path_patterns"]:
        path = ROOT / pattern.format(week=week)
        if path.exists():
            return pattern.format(week=week)
    return None


def cmd_reminders() -> None:
    now = now_vn()
    today = now.date()
    lines = []
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    morning = now.hour < 12  # lượt 08:00 nhắc deadline PA, lượt 18:00 kiểm tra weekly report

    # 1) Deadline PA
    overrides = {k: v for k, v in CONFIG.get("deadline_overrides", {}).items() if not k.startswith("_")}
    for d in CONFIG["deadlines"] if (morning or manual) else []:
        due = (dt.datetime.fromisoformat(overrides[d["name"]]).replace(tzinfo=VN_TZ)
               if d["name"] in overrides else week_end(d["week"]))
        days_left = (due.date() - today).days
        if days_left in CONFIG["remind_days_before"]:
            when = "**hôm nay**" if days_left == 0 else f"còn **{days_left} ngày**"
            extra = " Deadline nội bộ là hôm nay — phần của mỗi người phải xong để review." if days_left == 2 else ""
            lines.append(f"📌 **{d['name']}** hạn {VN_WEEKDAYS[due.weekday()]} {due:%d/%m %H:%M} ({when}).{extra}")

    # 2) Weekly report
    wr = CONFIG["weekly_report"]
    week = course_week(today)
    deadline = report_deadline(week)
    if deadline and (not morning or manual) and wr["first_week"] <= week <= wr["last_week"]:
        hours_left = (deadline - now).total_seconds() / 3600
        found = report_exists(week)
        if 0 < hours_left <= 30:
            if found:
                lines.append(f"✅ Weekly report tuần {week} đã có: `{found}`.")
            else:
                lines.append(
                    f"📝 {lead_mention()} weekly report **tuần {week}** chưa có trong repo. "
                    f"Hạn {VN_WEEKDAYS[deadline.weekday()]} {deadline:%d/%m %H:%M}, commit vào "
                    f"`docs/management/weekly/W{week:02d}/W{week:02d}-status.docx`. Báo cáo cũ không được sửa lại."
                )

    if not lines:
        print("Hôm nay không có gì cần nhắc.")
        return
    # Tag trong embed không gửi thông báo, nên tag Lead ở phần content khi thiếu report.
    ping = lead_mention() if any("chưa có trong repo" in l for l in lines) else None
    payload = {"embeds": [{
        "title": f"⏰ Nhắc việc {VN_WEEKDAYS[now.weekday()]} {now:%d/%m} — tuần {week}",
        "description": "\n\n".join(lines),
        "color": 0xE67E22,
    }]}
    if ping:
        payload["content"] = ping
    post_discord("DISCORD_REMINDER_WEBHOOK", payload)


def cmd_meeting() -> None:
    """Nhắc họp, chạy 30 phút trước giờ họp vào các ngày có họp (xem cron trong workflow)."""
    now = now_vn()
    today = WEEKDAYS[now.weekday()]
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    meetings = [m for m in CONFIG["meetings"] if m["weekday"] == today]
    if not meetings and manual:
        meetings = CONFIG["meetings"][:1]  # chạy tay để thử: gửi mẫu cuộc họp đầu tiên
    if not meetings:
        print("Hôm nay không có họp.")
        return
    week = course_week(now.date())
    for m in meetings:
        post_discord("DISCORD_REMINDER_WEBHOOK", {
            "content": (f"@everyone 🗓️ **{m['name']}** (tuần {week}) lúc **{m['time']}** tối nay "
                        f"ở voice **{CONFIG['meeting_voice_channel']}**.\n{m['agenda']}\n"
                        "Biên bản + điểm danh đăng ở #weekly-meeting. Ai vắng thì báo trước."),
            "allowed_mentions": {"parse": ["everyone"]},
        })


# ---------------------------------------------------------------- weekly metrics (§2.5 weekly report)
REPO_QUERY = """
query($owner: String!, $name: String!, $issueCursor: String, $prCursor: String, $bugLabels: [String!]) {
  repository(owner: $owner, name: $name) {
    issues(first: 100, after: $issueCursor, states: CLOSED) {
      pageInfo { hasNextPage endCursor }
      nodes { number closedAt stateReason assignees(first: 10) { nodes { login } } }
    }
    pullRequests(first: 50, after: $prCursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number mergedAt author { login }
        reviews(first: 50) { nodes { state submittedAt author { login } } }
      }
    }
    openBugs: issues(states: OPEN, labels: $bugLabels) { totalCount }
    assignableUsers(first: 30) { nodes { login } }
  }
}
"""


HISTORY_QUERY = """
query($owner: String!, $name: String!, $since: GitTimestamp!, $until: GitTimestamp!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef {
      target {
        ... on Commit {
          history(first: 100, after: $cursor, since: $since, until: $until) {
            pageInfo { hasNextPage endCursor }
            nodes { parents { totalCount } author { name user { login } } }
          }
        }
      }
    }
  }
}
"""


def metrics_window(now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    """Tuần metrics = 21:00 thứ 4 → 21:00 thứ 4 tuần sau. Lấy tuần đã kết thúc gần nhất."""
    m = CONFIG["metrics"]
    wd = WEEKDAYS.index(m["window_end_weekday"])
    days_back = (now.weekday() - wd) % 7
    end = dt.datetime.combine(now.date() - dt.timedelta(days=days_back),
                              dt.time.fromisoformat(m["window_end_time"]), VN_TZ)
    if end > now:  # chạy thứ 4 trước giờ chốt -> lấy tuần trước
        end -= dt.timedelta(days=7)
    if os.environ.get("METRICS_UP_TO_NOW"):  # chạy tay: tuần đang chạy, tính tới hiện tại
        return end, now
    return end - dt.timedelta(days=7), end


def git_commits(until: dt.datetime, since: dt.datetime | None = None) -> list[str]:
    """Tên tác giả của các commit (không tính merge commit) trên nhánh đang checkout."""
    import subprocess
    # --until của git tính cả mốc cuối, nên lùi 1 giây để cửa sổ là [since, until)
    until_excl = (until - dt.timedelta(seconds=1)).isoformat()
    cmd = ["git", "-C", str(ROOT), "log", "HEAD", "--no-merges", "--format=%an", f"--until={until_excl}"]
    if since:
        cmd.append(f"--since={since.isoformat()}")
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return [l for l in out.splitlines() if l.strip()]


def load_repo_activity() -> dict:
    sample = os.environ.get("SAMPLE_REPO_JSON")  # dùng khi test offline
    if sample:
        return json.loads(Path(sample).read_text(encoding="utf-8"))
    owner, name = os.environ["GITHUB_REPOSITORY"].split("/")
    token_env = "GITHUB_TOKEN" if os.environ.get("GITHUB_TOKEN") else "PROJECT_TOKEN"
    issues, prs, bugs, members = [], [], 0, []
    issue_cur = pr_cur = None
    more_issues = more_prs = True
    while more_issues or more_prs:
        data = graphql(REPO_QUERY, {"owner": owner, "name": name, "issueCursor": issue_cur,
                                    "prCursor": pr_cur, "bugLabels": CONFIG["metrics"]["defect_labels"]},
                       token_env)["repository"]
        bugs = data["openBugs"]["totalCount"]
        if more_issues:
            issues += data["issues"]["nodes"]
            more_issues = data["issues"]["pageInfo"]["hasNextPage"]
            issue_cur = data["issues"]["pageInfo"]["endCursor"]
        if more_prs:
            prs += data["pullRequests"]["nodes"]
            more_prs = data["pullRequests"]["pageInfo"]["hasNextPage"]
            pr_cur = data["pullRequests"]["pageInfo"]["endCursor"]
        members = [u["login"] for u in data["assignableUsers"]["nodes"]]
    return {"issues": issues, "prs": prs, "open_bugs": bugs, "members": members}


def commit_logins(start: dt.datetime, end: dt.datetime) -> list[str]:
    """GitHub login (hoặc tên git nếu commit chưa gắn tài khoản) của các commit không phải merge trong [start, end)."""
    sample = os.environ.get("SAMPLE_REPO_JSON")
    if sample:
        return json.loads(Path(sample).read_text(encoding="utf-8")).get("commit_logins") or git_commits(end, start)
    owner, name = os.environ["GITHUB_REPOSITORY"].split("/")
    token_env = "GITHUB_TOKEN" if os.environ.get("GITHUB_TOKEN") else "PROJECT_TOKEN"
    until = (end - dt.timedelta(seconds=1)).isoformat()
    out, cursor = [], None
    while True:
        data = graphql(HISTORY_QUERY, {"owner": owner, "name": name, "since": start.isoformat(),
                                       "until": until, "cursor": cursor}, token_env)
        hist = data["repository"]["defaultBranchRef"]["target"]["history"]
        for c in hist["nodes"]:
            if c["parents"]["totalCount"] > 1:
                continue
            user = (c["author"] or {}).get("user")
            out.append(user["login"] if user else f"{(c['author'] or {}).get('name', '?')} (chưa gắn GitHub)")
        if not hist["pageInfo"]["hasNextPage"]:
            return out
        cursor = hist["pageInfo"]["endCursor"]


def alias(login: str) -> str:
    """Đổi tài khoản/tên git phụ sang tài khoản chính (config metrics.author_aliases)."""
    aliases = CONFIG["metrics"].get("author_aliases", {})
    key = login.replace(" (chưa gắn GitHub)", "")
    return aliases.get(key, aliases.get(login, login))


def _ts(iso: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")) if iso else None


def current_pa(report_week: int) -> str:
    for d in CONFIG["deadlines"]:
        if d["week"] >= report_week:
            return d["name"].split(" ")[0]
    return CONFIG["deadlines"][-1]["name"].split(" ")[0]


def cmd_metrics() -> None:
    now = now_vn()
    start, end = metrics_window(now)
    partial = end == now  # chạy tay: tuần chưa chốt
    # report nộp thứ 4 = ngày chốt cửa sổ metrics
    report_week = course_week((start + dt.timedelta(days=7) if partial else end).date())
    act = load_repo_activity()

    def in_week(t: dt.datetime | None) -> bool:
        return t is not None and start <= t < end

    def before_end(t: dt.datetime | None) -> bool:
        return t is not None and t < end

    done = [i for i in act["issues"] if i.get("stateReason") not in ("NOT_PLANNED", "DUPLICATE")]
    tasks_week = sum(in_week(_ts(i["closedAt"])) for i in done)
    tasks_total = sum(before_end(_ts(i["closedAt"])) for i in done)

    commits_week_authors = git_commits(end, start)
    commits_total = len(git_commits(end))

    def real_reviews(pr: dict) -> list[dt.datetime]:
        return [_ts(r["submittedAt"]) for r in pr["reviews"]["nodes"]
                if r["state"] != "PENDING" and r.get("submittedAt")]

    merged_week = sum(in_week(_ts(p["mergedAt"])) for p in act["prs"])
    merged_total = sum(before_end(_ts(p["mergedAt"])) for p in act["prs"])
    reviewed_week = sum(any(in_week(t) for t in real_reviews(p)) for p in act["prs"])
    reviewed_total = sum(any(before_end(t) for t in real_reviews(p)) for p in act["prs"])

    pa = current_pa(report_week)
    if pa in CONFIG["metrics"]["defects_from"]:
        defects_week = defects_total = str(act["open_bugs"])
    else:
        defects_week = defects_total = f"N/A – {pa}"

    rows = [
        ("Metric", "This week", "Total"),
        ("Tasks completed", str(tasks_week), str(tasks_total)),
        ("Commits", str(len(commits_week_authors)), str(commits_total)),
        ("Pull requests merged / reviewed", f"{merged_week} / {reviewed_week}", f"{merged_total} / {reviewed_total}"),
        (f"Open defects (PA5)", defects_week, defects_total),
    ]
    w = [max(len(r[i]) for r in rows) for i in range(3)]
    table = "\n".join(f"{a:<{w[0]}} | {b:<{w[1]}} | {c}" for a, b, c in rows)

    # ---- theo từng thành viên (GitHub login) trong tuần
    stats: dict[str, dict[str, int]] = {}

    def bump(login: str, key: str) -> None:
        login = alias(login)
        stats.setdefault(login, {"tasks": 0, "commits": 0, "merged": 0, "reviews": 0})[key] += 1

    for m in act.get("members", []):
        m = alias(m)
        stats.setdefault(m, {"tasks": 0, "commits": 0, "merged": 0, "reviews": 0})
    for i in done:
        if in_week(_ts(i["closedAt"])):
            for a in (i.get("assignees") or {}).get("nodes", []):
                bump(a["login"], "tasks")
    try:
        logins = commit_logins(start, end)
    except (KeyError, SystemExit):
        logins = commits_week_authors
    for login in logins:
        bump(login, "commits")
    for p in act["prs"]:
        if in_week(_ts(p.get("mergedAt"))) and p.get("author"):
            bump(p["author"]["login"], "merged")
        reviewers = {(r.get("author") or {}).get("login") for r in p["reviews"]["nodes"]
                     if r["state"] != "PENDING" and in_week(_ts(r.get("submittedAt")))}
        pr_author = alias((p.get("author") or {}).get("login") or "")
        for rv in {alias(r) for r in reviewers - {None}} - {pr_author}:
            bump(rv, "reviews")

    # dòng Commits của bảng chính lấy cùng nguồn với bảng thành viên cho khớp số
    rows[2] = ("Commits", str(len(logins)), rows[2][2])
    w = [max(len(r[i]) for r in rows) for i in range(3)]
    table = "\n".join(f"{a:<{w[0]}} | {b:<{w[1]}} | {c}" for a, b, c in rows)

    member_rows = [("Member", "Tasks", "Commits", "PR merged", "PR reviewed")]
    for login, st in sorted(stats.items(), key=lambda kv: (-sum(kv[1].values()), kv[0].lower())):
        member_rows.append((login, str(st["tasks"]), str(st["commits"]), str(st["merged"]), str(st["reviews"])))
    mw = [max(len(r[i]) for r in member_rows) for i in range(5)]
    member_table = "\n".join(" | ".join(f"{c:<{mw[i]}}" for i, c in enumerate(r)).rstrip() for r in member_rows)

    notes = []
    if os.environ.get("PROJECT_TOKEN") and (os.environ.get("PROJECT_NUMBER") or os.environ.get("SAMPLE_PROJECT_JSON")):
        try:
            _, _, items = load_items()
            not_closed = [i for i in items if i["status"] == "Done" and i.get("state") == "OPEN" and i.get("number")]
            if not_closed:
                refs = ", ".join(f"#{i['number']}" for i in not_closed[:10])
                notes.append(f"⚠️ {len(not_closed)} task đã Done trên board nhưng issue chưa close ({refs}) → chưa được tính vào Tasks completed.")
        except SystemExit:
            pass

    repo = os.environ.get("GITHUB_REPOSITORY", "thphuc06/Padminton")
    partial_note = " — ⏳ **tạm tính tới hiện tại, tuần chưa chốt**" if partial else ""
    content = (
        f"{lead_mention()} 📊 **Weekly metrics** (copy vào §2.5 của `W{report_week}-status`)\n"
        f"Metrics for week {VN_WEEKDAYS[start.weekday()]} {start:%d/%m %H:%M} → "
        f"{VN_WEEKDAYS[end.weekday()]} {end:%d/%m/%Y %H:%M} ({repo}){partial_note}\n"
        f"```\n{table}\n```\n"
        f"**Theo từng thành viên (tuần này)** — dùng cho bảng Member Contribution:\n```\n{member_table}\n```\n"
        + ("\n".join(notes) + "\n" if notes else "")
        + "_Tasks = issue đã close · Commits = commit vào main, không tính merge commit · "
          "Reviewed = PR có ít nhất 1 review · Tasks theo người = issue close được assign cho người đó · "
          "PR reviewed theo người = số PR người đó review (không tính PR của chính mình)._"
    )
    post_discord("DISCORD_DIGEST_WEBHOOK", {"content": content[:2000]})


if __name__ == "__main__":
    commands = {"digest": cmd_digest, "weekly": cmd_weekly, "reminders": cmd_reminders,
                "meeting": cmd_meeting, "metrics": cmd_metrics}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(f"Cách dùng: {sys.argv[0]} {{{'|'.join(commands)}}}")
    commands[sys.argv[1]]()

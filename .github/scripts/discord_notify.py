#!/usr/bin/env python3
"""Gửi thông báo của nhóm Padminton lên Discord.

Các lệnh:
  digest     Tóm tắt board GitHub Project mỗi sáng      -> DISCORD_DIGEST_WEBHOOK
  weekly     Tổng kết tuần (chạy tối thứ 6)             -> DISCORD_DIGEST_WEBHOOK
  reminders  Nhắc deadline PA + weekly report           -> DISCORD_REMINDER_WEBHOOK
  meeting    Nhắc họp tuần (tag @everyone)              -> DISCORD_REMINDER_WEBHOOK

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
    return os.environ.get("DISCORD_LEAD_MENTION", "Lead/PM")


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


def graphql(query: str, variables: dict) -> dict:
    token = os.environ.get("PROJECT_TOKEN")
    if not token:
        sys.exit("Thiếu secret PROJECT_TOKEN")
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
        fields[name] = fv.get("name", fv.get("number"))
    content = node.get("content") or {}
    return {
        "number": content.get("number"),
        "title": content.get("title", "(không có tiêu đề)"),
        "url": content.get("url"),
        "state": content.get("state"),
        "assignees": [a["login"] for a in (content.get("assignees") or {}).get("nodes", [])],
        "status": fields.get(CONFIG["status_field"]) or "No status",
        "estimate": fields.get(CONFIG["estimate_field"]),
        "updated_at": node["updatedAt"],
    }


def fmt_item(it: dict, with_owner: bool = True) -> str:
    ref = f"[#{it['number']}]({it['url']})" if it.get("number") else "•"
    owners = ", ".join(mention(a) for a in it["assignees"]) if it["assignees"] else "⚠️ chưa ai nhận"
    return f"{ref} {it['title']}" + (f" — {owners}" if with_owner else "")


def clip(lines: list[str], limit: int = 15) -> str:
    if len(lines) > limit:
        lines = lines[:limit] + [f"…và {len(lines) - limit} task nữa"]
    return "\n".join(lines) if lines else "_(trống)_"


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

    fields = []
    for status in ("In progress", "In review"):
        fields.append({"name": f"{status} ({len(by_status.get(status, []))})",
                       "value": clip([fmt_item(i) for i in by_status.get(status, [])])[:1024]})

    warnings = []
    stale = CONFIG["in_review_stale_days"]
    for it in by_status.get("In review", []):
        if age_days(it["updated_at"], now) >= stale:
            warnings.append(f"⏳ {fmt_item(it)} nằm ở In review ≥ {stale} ngày, cần người review")
    for it in items:
        if it["status"] != "Done" and not it["assignees"]:
            warnings.append(f"🙋 {fmt_item(it, with_owner=False)} chưa có người nhận")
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
    done = [i for i in items if i["status"] == "Done" and age_days(i["updated_at"], now) <= 7]
    doing = [i for i in items if i["status"] in ("In progress", "In review")]
    todo = [i for i in items if i["status"] == "To do"]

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
            {"name": f"🔨 Đang làm ({len(doing)})", "value": clip([f"[{i['status']}] " + fmt_item(i) for i in doing])[:1024]},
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
                    f"`docs/management/weekly/W{week}-status.md`. Báo cáo cũ không được sửa lại."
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


if __name__ == "__main__":
    commands = {"digest": cmd_digest, "weekly": cmd_weekly, "reminders": cmd_reminders, "meeting": cmd_meeting}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(f"Cách dùng: {sys.argv[0]} {{{'|'.join(commands)}}}")
    commands[sys.argv[1]]()

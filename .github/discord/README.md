# Discord integration — Padminton

Ba luồng tự động đổ vào server Discord của nhóm:

| Kênh Discord | Nguồn | Khi nào |
|---|---|---|
| `#github-feed` | Webhook của repo (cài trong Settings, không cần code) | Tức thì: issue, PR, review, push, CI |
| `#board-digest` | `workflows/discord-board-digest.yml` | 08:00 mỗi ngày + 12:00 thứ 4 (tổng kết tuần để viết weekly report) |
| `#reminders` | `workflows/discord-reminders.yml` | 08:00 deadline PA (trước 7 / 2 / 0 ngày), 18:00 kiểm tra weekly report (thứ 3 + thứ 4), 20:30 thứ 3 & thứ 6 nhắc họp 21:00 (@everyone) |

Webhook Discord cho cả 3 kênh đã được tạo sẵn (tên GitHub, Board Digest, Reminders).
Copy URL: Discord → kênh → Chỉnh sửa kênh → Tích hợp → Webhooks → chọn webhook → **Sao Chép URL Webhook**.

## Cài đặt (làm 1 lần)

### 1. Feed tức thì cho `#github-feed`
1. Discord → `#github-feed` → Chỉnh sửa kênh → Tích hợp → Webhooks → **GitHub** → **Sao Chép URL Webhook**.
2. GitHub → repo → **Settings → Webhooks → Add webhook**
   - Payload URL: URL vừa copy **thêm `/github` vào cuối**
   - Content type: `application/json`
   - Chọn *Let me select individual events*: Issues, Pull requests, Pull request reviews, Pushes, Workflow runs.

### 2. Secrets & variables cho Actions
Repo → **Settings → Secrets and variables → Actions**

**Secrets**
| Tên | Giá trị |
|---|---|
| `DISCORD_DIGEST_WEBHOOK` | URL webhook của `#board-digest` |
| `DISCORD_REMINDER_WEBHOOK` | URL webhook của `#reminders` |
| `PROJECT_TOKEN` | Classic PAT của chủ board (thphuc06), quyền `read:project` + `repo` |

**Variables**
| Tên | Giá trị |
|---|---|
| `PROJECT_NUMBER` | Số trong URL board: `github.com/users/thphuc06/projects/<số>` |
| `DISCORD_LEAD_MENTION` | (tùy chọn) `<@&ID_role_Lead/PM>` để tag Lead khi thiếu weekly report |
| `DISCORD_USER_MAP` | (tùy chọn) `{"github_login": "discord_user_id", ...}` để hiện đúng tên Discord |

> Lấy ID: Discord → Cài đặt người dùng → Nâng cao → bật **Chế độ nhà phát triển**, rồi chuột phải vào người/role → *Sao chép ID*.

### 3. Chạy thử
Tab **Actions** → chọn workflow → **Run workflow**.

## Chỉnh lịch
Mọi mốc thời gian nằm trong `config.json`:
- `course_week1_start`: ngày bắt đầu tuần 1. Tuần học chạy **thứ 5 → thứ 4** (tuần 2 = 08/10–14/10).
- `meetings`: planning thứ 6 21:00, check-in thứ 3 21:00, ở voice Meeting. Đổi ngày thì sửa cả cron `30 13 * * 2,5` trong `discord-reminders.yml`.
- `weekly_report`: deadline thứ 4, 21:00 (ngày cuối tuần học). Để `null` thì bot không nhắc.
- `deadlines`: tuần của từng PA theo Guidelines, hạn mặc định 23:59 thứ 4 cuối tuần đó. Nếu Moodle ghi ngày khác, thêm vào `deadline_overrides`.

## Bảng §2.5 Metrics (weekly report)
21:05 thứ 4, bot đăng vào `#board-digest` bảng Metrics của tuần **21:00 thứ 4 tuần trước → 21:00 thứ 4 tuần này**, tag Lead (`DISCORD_LEAD_MENTION`):
- **Tasks completed** = issue đã close (không tính *Close as not planned*). Task kéo sang Done mà chưa close sẽ được bot cảnh báo.
- **Commits** = commit vào `main`, không tính merge commit.
- **PR merged / reviewed** = PR merge trong tuần / PR có ít nhất 1 review trong tuần.
- **Open defects** = issue đang mở có label `bug`, chỉ đếm từ PA5 (trước đó ghi `N/A – PAx`).
Kèm bảng **theo từng thành viên** (GitHub login): task close được assign, commit, PR merge, PR đã review (không tính PR của mình). Commit chưa gắn tài khoản GitHub hiện là `tên (chưa gắn GitHub)` → kiểm tra `git config user.email`.
Chạy tay: Actions → *Discord – board digest* → Run workflow → `metrics` → bảng tạm tính từ 21:00 thứ 4 gần nhất **tới thời điểm chạy** (tuần chưa chốt). Bảng chính thức là bản bot tự đăng lúc 21:05 thứ 4.

## Timeline trong bản tóm tắt
Bot đọc ngày bắt đầu/kết thúc của task trên board (view Roadmap). Tên field mặc định: `Start date` và `End date`/`Target date`. Nếu board dùng tên khác, thêm tên đó vào `start_date_fields` / `due_date_fields` trong `config.json`.
Bản tóm tắt sáng hiện: 🔴 trễ hạn, ⏰ hạn trong 2 ngày (`due_soon_days`), 🚀 task tới ngày bắt đầu mà vẫn ở To do, và task chưa có ngày.

## Chạy thử trên máy (không gửi lên Discord)
```bash
DRY_RUN=1 NOW_OVERRIDE=2026-10-17T18:00 python .github/scripts/discord_notify.py reminders
```

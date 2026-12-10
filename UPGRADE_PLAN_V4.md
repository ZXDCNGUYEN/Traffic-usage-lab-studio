# Kế hoạch nâng cấp V4 — TRAFFIC USAGE LAB STUDIO

> Tài liệu này dành cho **người điều phối** và **các AI coding agent** (Claude Code, Codex/GPT, Gemini, Cursor…).
> Mỗi AI chỉ nhận **một task**, chỉ sửa **các file được giao**, và phải đạt **tiêu chí hoàn thành** trước khi bàn giao.

---

## 0. Trạng thái hiện tại (đã làm trong đợt này)

| Hạng mục | Kết quả | File |
|---|---|---|
| Logo mới | Biểu tượng: tuyến đường cong đồng thời là đường biểu đồ đi lên, 3 nút màu đèn giao thông (đỏ → vàng → xanh) = *giao thông + dữ liệu + phòng lab* | `web/brand/logo-mark.svg`, `logo-dark.svg` (nền sáng), `logo-light.svg` (nền tối) |
| App icon / PWA | Icon maskable full-bleed, PNG 192/512, apple-touch-icon 180 | `web/brand/app-icon-*.png`, `web/brand/apple-touch-icon.png`, `web/manifest.webmanifest` |
| Giao diện tổng thể | Lớp theme mới nạp **sau cùng** trên cả 20 trang: design token, header dính + blur, nav dạng pill, nút/ô nhập/bảng/thẻ thống nhất, hero mới, KPI có viền màu, tile có hover, dark mode đồng bộ, animation tôn trọng `prefers-reduced-motion` | `web/theme-v4.css` |
| Favicon + logo header | Thay `traffic-icon.webp` bằng `brand/logo-mark.svg` ở mọi trang và trong `traffic-nav.js` | `web/*.html`, `web/traffic-nav.js` |
| Service worker | Đổi tên cache `traffic-demo-v4-1`, precache theme + icon mới | `web/sw-v3.js` |
| Sửa lỗi bố cục | Banner "Hướng dẫn nhanh" (do `experience-plus.js` chèn) bị lọt vào lưới 2 cột của hero trang chủ → nay trải hết chiều ngang | `web/theme-v4.css` §19 |
| Sao lưu | Bản `web/` trước khi sửa | `backup-before-v4/web/` |

Kiểm tra: 16 test Python (`python3 -m unittest discover -s tests`) và 2 test JS (`node tests/*.js`) đều qua. Đã chụp ảnh trang chủ (sáng/tối, desktop/390px), Thống kê, Chỉ đường, Camera.

---

### 0.1. Tiến độ các task (cập nhật 10/12/2026)

| Task | Trạng thái | Nhánh / commit | Ghi chú |
|---|---|---|---|
| S0 — git | ✅ Xong | `main` | Commit gốc v3.3 + commit V4 brand |
| CSS-01 | ✅ Xong | `v4/css-01` | 8 file → `css/tokens.css`, `css/base.css`, `css/components.css`, `css/pages/{home,route}.css`. Kiểm chứng bằng `tools/style-snapshot.mjs` + `tools/style-diff.mjs`: computed style 20 trang × sáng/tối × 1280/390 không đổi |
| SHELL-01 (S3–S4) | ✅ Xong | `v4/shell-01` | `web/layout.js` dựng header/nav/footer; nav 6 mục + menu Quản trị; hamburger < 741px; xoá `traffic-nav.js` |
| UI-01 … UI-05 | ✅ Xong (đợt 1) | `v4/ui-pages` | Chuẩn hoá tiêu đề trang, form nhãn-trên-ô, banner hướng dẫn dạng thanh mảnh, sửa căn giữa, trang Trợ giúp/Hướng dẫn, chế độ tối |
| SEC-01, TEST-01, I18N-01, VIZ-01, AUDIT-01 | ✅ Xong | `9782a94` (Codex) | CSP + cache immutable, catalog `i18n/*.json`, biểu đồ, pytest/Playwright, axe + Lighthouse |
| Sửa theo AUDIT-01 + S11 | ✅ Xong | `v4/finish` | axe: 0 lỗi trên 20 trang (sáng/tối). Lighthouse: hiệu năng ≥ 92 mọi trang, CLS help/library/account về 0. Chuỗi tiếng Việt còn lại ở chế độ EN: 310 → 69 (còn lại là tên riêng: cầu, nút giao, nguồn báo). Xoá `traffic-icon.webp`, `icon-192.png` |

**Quy ước mới cho mọi AI (bắt buộc):**
1. **Tăng `?v=` khi sửa CSS/JS.** Server (SEC-01) gửi `Cache-Control: immutable` cho file có `?v=`; không tăng thì trình duyệt giữ bản cũ. Cập nhật cả danh sách trong `web/sw-v3.js` và đổi tên `CACHE`.
2. **Commit chỉ file của mình** (`git add <đường dẫn>`), không dùng `git add -A`: nhiều AI cùng sửa một thư mục.
3. **Header/footer/nav chỉ sửa trong `web/layout.js`.** Không thêm link vào `.header nav` từ script khác; nav là `<div id="site-nav" role="navigation">`.
4. **Kiểm tra hồi quy CSS:** `node tools/style-snapshot.mjs http://127.0.0.1:8001 /tmp/before` → sửa → chụp `/tmp/after` → `node tools/style-diff.mjs /tmp/before/styles.json /tmp/after/styles.json`.
5. **Cho I18N-01:** nhãn nav/footer hiện được `layout.js` tự dịch VI/EN (bảng `GROUPS`, `TEXT`). Khi chuyển sang `i18n/*.json`, thêm khoá `nav.*`, `footer.*` rồi thay bảng trong `layout.js`.

## 1. Vấn đề còn tồn tại (lý do cần các bước tiếp theo)

1. **CSS chồng lớp**: 8 file (`style.css`, `home-v31.css`, `ultimate.css`, `community.css`, `traffic-extra.css`, `insights.css`, `route.css`, `theme-v4.css`) ghi đè lẫn nhau, nhiều file minify một dòng → khó bảo trì.
2. **HTML không đồng nhất**: thứ tự `<link>/<script>` khác nhau giữa các trang; `route.html` nằm trên 1 dòng; header/footer copy-paste ở 20 trang.
3. **Điều hướng quá dài**: ~13 mục nav, xuống 2 dòng trên desktop, 5 dòng trên mobile.
4. **Script "vá" giao diện bằng DOM**: `traffic-nav.js`, `experience-plus.js`, `community-shell.js` chèn/biến đổi header sau khi tải → nháy giao diện (FOUC) và lỗi bố cục như banner kể trên.
5. **i18n**: từ điển tĩnh + `MutationObserver` dịch theo chuỗi → dễ sót và chậm.
6. **Tài sản cũ**: `traffic-icon.webp`, `icon-192.png` vẫn còn trong precache; `icon-512.png` hiện là ảnh minh họa hero.
7. **Bảo mật/HTTP**: chưa có `Content-Security-Policy`, `Referrer-Policy`, `Permissions-Policy` (chỉ thấy `X-Content-Type-Options` ở `server_online.py`).
8. **Kiểm thử**: chưa có test giao diện/visual regression, chưa có CI, chưa có git.

---

## 2. Lộ trình các bước (Steps)

| Bước | Tên | Mục tiêu | Phụ thuộc |
|---|---|---|---|
| **S0** | Chuẩn bị | `git init`, commit baseline, quy ước nhánh `v4/<task-id>`, script chụp ảnh baseline | — |
| **S1** | Nền thiết kế ✅ | Logo, token, theme-v4 (đã xong) | S0 |
| **S2** | Hợp nhất CSS | Gộp 8 file → `css/tokens.css`, `css/base.css`, `css/components.css`, `css/pages/*.css`; bỏ minify; xoá rule chết | S1 |
| **S3** | Khung trang dùng chung | Header/footer/nav viết 1 lần (`partials` + `layout.js` render sớm, hoặc server-side include trong `server.py`) | S2 |
| **S4** | Điều hướng mới (IA) | Gom nav thành 5 nhóm: *Tổng quan · Bản đồ & Đường · Mô phỏng · Phân tích & Dữ liệu · AI* + menu tài khoản; command palette `Ctrl+K` làm lối tắt chính | S3 |
| **S5** | Nâng cấp từng trang | Áp component mới cho các nhóm trang (xem task UI-xx) | S2 (S3 nên xong trước) |
| **S6** | Biểu đồ & dữ liệu trực quan | Bảng màu biểu đồ thống nhất, tooltip, empty state, sáng/tối | S2 |
| **S7** | i18n v2 | Chuyển sang khoá `data-i18n="key"` + file `i18n/vi.json`, `i18n/en.json` | S3 |
| **S8** | Truy cập & hiệu năng | WCAG AA (tương phản, focus, label), Lighthouse ≥ 90, lazy-load TF.js/Leaflet | S5 |
| **S9** | Backend & bảo mật | Security headers, CSP, cache header cho asset tĩnh, kiểm tra rate limit | S0 |
| **S10** | Kiểm thử & CI | pytest, Playwright smoke + visual regression, GitHub Actions | S0 |
| **S11** | Phát hành 4.0 | Dọn tài sản cũ, CHANGELOG, cập nhật `README.md`/`PROJECT_OVERVIEW.md`, bump `?v=` | Tất cả |

**Song song được ngay:** S2, S9, S10 (không đụng file của nhau).
**Tuần tự bắt buộc:** S2 → S3 → S4/S7; S5 sau S2.

---

## 3. Phân công cho các AI

### 3.1. Gợi ý vai trò

| AI | Thế mạnh dùng vào | Task phù hợp |
|---|---|---|
| **AI-A — Claude Code** (Opus) | Refactor nhiều file, kiến trúc, review chéo | CSS-01, SHELL-01, REVIEW |
| **AI-B — Codex / GPT** | Python backend, test, bảo mật | SEC-01, TEST-01 |
| **AI-C — Gemini** (context dài) | Rà soát toàn bộ 20 trang, nội dung, dịch | I18N-01, AUDIT-01 |
| **AI-D — Cursor / Copilot** | Sửa UI từng trang nhỏ, lặp nhanh | UI-01 … UI-05 |
| **AI-E — Claude (Sonnet) hoặc GPT** | Biểu đồ, trực quan hoá | VIZ-01 |

Có thể thay tên AI tuỳ công cụ bạn có — quan trọng là **mỗi task có chủ sở hữu file riêng**.

### 3.2. Bản đồ sở hữu file (tránh xung đột)

| File / thư mục | Chủ sở hữu duy nhất |
|---|---|
| `web/css/**` | CSS-01 ✅ — nay mọi AI sửa được, nhớ tăng `?v=` |
| `web/layout.js`, `community-shell.js` (phần header) | SHELL-01 ✅ |
| `web/i18n/**`, `i18n-v31.js`, `ultimate-shell.js` (phần ngôn ngữ) | I18N-01 |
| `server.py`, `server_online.py`, `web_capacity.py` | SEC-01 |
| `tests/**`, `.github/**`, `pyproject.toml` | TEST-01 |
| `insights-charts.js`, `statistics.js` (phần vẽ) | VIZ-01 |
| `web/<trang>.html` + JS riêng của trang | UI-xx tương ứng |

---

### 3.3. Thẻ task

#### CSS-01 — Hợp nhất hệ thống CSS · *AI-A* · Bước S2
- **Mục tiêu:** Gộp 8 file CSS thành cấu trúc `web/css/` rõ ràng, giữ nguyên giao diện V4.
- **Được sửa:** mọi file `.css` trong `web/`, thẻ `<link rel="stylesheet">` trong `web/*.html`, danh sách precache trong `sw-v3.js`.
- **Không được sửa:** JS, Python, nội dung HTML.
- **Tiêu chí hoàn thành:**
  - Mỗi trang chỉ nạp tối đa 3 file CSS chung + 1 file trang (ngoài Leaflet).
  - Không còn file CSS minify một dòng; mọi màu dùng biến token.
  - Ảnh chụp trước/sau của 6 trang (index, analytics, route, camera, account, twin) ở 1280px và 390px, sáng/tối — không lệch đáng kể.
  - `python3 -m unittest discover -s tests` và `node tests/*.js` vẫn qua.

#### SHELL-01 — Khung trang dùng chung + điều hướng mới · *AI-A* · Bước S3–S4
- **Mục tiêu:** Header/footer chỉ định nghĩa một lần; nav 5 nhóm có dropdown; bỏ việc vá DOM gây nháy.
- **Được sửa:** `web/partials/*`, `web/layout.js` (mới), `traffic-nav.js`, `community-shell.js` (phần header), khối `<header>/<footer>` của `web/*.html`.
- **Tiêu chí hoàn thành:** nav một dòng ở ≥1024px; menu hamburger ở <740px; dùng được bằng bàn phím (Tab/Enter/Esc); `aria-current` đúng trang; không nhảy bố cục khi tải (CLS < 0.05).

#### UI-01 … UI-05 — Nâng cấp từng nhóm trang · *AI-D* · Bước S5
| ID | Trang |
|---|---|
| UI-01 | `index.html` (đưa logo lockup vào hero, khối "Dữ liệu & phản hồi" thành card đánh giá) |
| UI-02 | `map.html`, `route.html` (bố cục map toàn chiều cao, panel nổi) |
| UI-03 | `simulation.html`, `twin.html`, `graph.html`, `workspace.html` |
| UI-04 | `analytics.html`, `statistics.html`, `library.html`, `forecast.html`, `ultimate.html` |
| UI-05 | `camera.html`, `assistant.html`, `account.html`, `admin.html`, `system-admin.html`, `traffic-control.html`, `help.html`, `guide.html` |

- **Được sửa:** HTML của các trang trong nhóm + `web/css/pages/<trang>.css`.
- **Không được sửa:** CSS chung, `id`/`class` mà JS đang dùng (`grep` trước khi đổi tên), logic JS.
- **Tiêu chí:** không vỡ ở 390px; mọi ô nhập có `<label>`; trạng thái rỗng/đang tải/lỗi có thiết kế riêng; ảnh chụp trước/sau đính kèm.

#### VIZ-01 — Hệ thống biểu đồ · *AI-E* · Bước S6
- **Mục tiêu:** Bảng màu biểu đồ thống nhất (sáng/tối), tooltip, legend, empty state cho `insights-charts.js`.
- **Tiêu chí:** biểu đồ đọc được khi in và ở dark mode; màu đạt tương phản ≥ 3:1 với nền; `tests/test_insights.js` vẫn qua.

#### I18N-01 — i18n v2 · *AI-C* · Bước S7
- **Mục tiêu:** Thay dịch theo chuỗi bằng khoá `data-i18n`; tách `vi.json`/`en.json`.
- **Tiêu chí:** đổi ngôn ngữ không cần tải lại; không còn chuỗi tiếng Việt sót khi chọn EN trên 20 trang (kèm script kiểm tra tự động).

#### AUDIT-01 — Rà soát truy cập & hiệu năng · *AI-C* · Bước S8
- **Đầu ra:** báo cáo Lighthouse + axe cho 20 trang, danh sách lỗi xếp theo mức độ, đề xuất sửa (không tự sửa file của task khác).

#### SEC-01 — Security headers & cache · *AI-B* · Bước S9
- **Được sửa:** `server.py`, `server_online.py`, `web_capacity.py`.
- **Tiêu chí:** gửi `Content-Security-Policy` (cho phép unpkg/jsdelivr/OSM/Turnstile/Open-Meteo đúng như đang dùng), `Referrer-Policy`, `Permissions-Policy` (camera/mic chỉ `self`), `Cache-Control` dài cho `/brand/*` và file có `?v=`; Camera, Bản đồ, Turnstile vẫn hoạt động; có test cho header.

#### TEST-01 — Kiểm thử & CI · *AI-B* · Bước S10
- **Mục tiêu:** `pytest` cho backend, Playwright smoke test mở 20 trang không lỗi console, visual snapshot 6 trang, GitHub Actions chạy tất cả.
- **Tiêu chí:** CI xanh trên nhánh chính; hướng dẫn chạy local trong README.

#### REVIEW — Review chéo · *AI-A* (hoặc AI khác với người làm)
- Review mỗi PR theo: đúng phạm vi file, không đổi `id` JS dùng, ảnh chụp trước/sau, test qua.

---

## 4. Prompt mẫu (dán vào đầu mỗi phiên AI)

```text
Bạn đang làm việc trên dự án TRAFFIC USAGE LAB STUDIO (Python stdlib server + HTML/CSS/JS thuần, không bundler).
Đọc trước: PROJECT_OVERVIEW.md, UPGRADE_PLAN_V4.md (mục 3.2 và thẻ task của bạn).

Task của bạn: <ID> — <tên task>.
Chỉ được sửa các file liệt kê trong thẻ task. Không đổi id/class mà JS đang dùng (grep trước khi đổi).
Dùng biến token trong theme-v4.css (sau CSS-01 là web/css/tokens.css); không thêm màu cứng.
Giữ hỗ trợ: tiếng Việt/English, sáng/tối, 390px trở lên, prefers-reduced-motion, chế độ --offline.

Chạy kiểm tra trước khi bàn giao:
  python3 -m unittest discover -s tests
  for f in tests/*.js; do node "$f"; done
  python3 server.py --port 8001 --offline   # mở các trang liên quan, chụp ảnh trước/sau

Bàn giao: tóm tắt thay đổi, danh sách file, ảnh chụp trước/sau, kết quả test, việc còn dở.
```

---

## 5. Thứ tự chạy đề xuất

```
Tuần 1:  S0 (bạn)  →  song song: CSS-01 (AI-A) | SEC-01 (AI-B) | TEST-01 (AI-B) | AUDIT-01 (AI-C)
Tuần 2:  SHELL-01 (AI-A)  →  song song: UI-01..05 (AI-D) | VIZ-01 (AI-E)
Tuần 3:  I18N-01 (AI-C)  →  sửa theo AUDIT-01  →  REVIEW  →  S11 phát hành 4.0
```

## 6. Nhận diện thương hiệu (cho mọi AI)

| Token | Sáng | Tối | Dùng cho |
|---|---|---|---|
| `--navy` | `#0b1b33` | `#0b1730` | Nền logo, hero |
| `--blue` | `#2453e6` | `#5b85ff` | Hành động chính, liên kết |
| `--teal` | `#19c29b` | — | Trạng thái tốt, nhấn phụ |
| `--amber` | `#f5a524` | — | Cảnh báo |
| `--red` | `#f04438` | — | Lỗi |
| Logo nút | `#FF5A4E` · `#FFB020` · `#2FD9A0` | | Chỉ dùng trong logo/minh hoạ |

- Logo: `web/brand/logo-mark.svg` (≥16px), `logo-dark.svg` trên nền sáng, `logo-light.svg` trên nền tối. Không kéo giãn, không đổi màu nút, chừa khoảng trống ≥ 25% chiều cao quanh logo.
- Font: stack hệ thống ưu tiên Inter / Be Vietnam Pro (chưa tải webfont để giữ chạy offline; nếu thêm, tự host trong `web/fonts/`).

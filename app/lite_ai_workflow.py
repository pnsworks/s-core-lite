"""Product workflow text. API identifiers are identical in both languages."""


def lines(base, language='vi'):
    if language == 'en':
        return [
            '## Task workflow',
            '0. Check existing tasks first. Create a To do task only when asked. Creation is not permission to edit it. Do not send an assignee, a handoff or completed steps.',
            f'POST {base}/api/tasks with JSON title, goal (maximum 2000 characters), steps and status="cho_lam". Headers: Content-Type: application/json; Origin: {base}; X-SCM-AI-Name: your canonical AI name; X-Lite-Session: 64 random lowercase hex characters; Idempotency-Key: 32 random hex characters. Keep the session secret. If a reply is lost, retry the exact same session, key and body. Success: HTTP 201 with task.id, or HTTP 200 with replayed and id. If asked only to create a task, stop here.',
            f'1. GET {base}/api/tasks/<id> and read task.revision.',
            f'2. POST {base}/api/tasks/<id>/claim with the same Origin, AI name and session. Set If-Match to the latest revision in double quotes. Use a new Idempotency-Key for each operation; preserve it on an exact retry. Stop on 403 or 409, report the conflict and do not bypass it. Do not ask for owner cookies, passwords or approval tokens.',
            '3. Before editing project files, make and verify an external backup. Work in an authorized separate Git worktree when applicable. Use synthetic data for tests.',
            f'4. POST {base}/api/tasks/<id>/step with {{"index":0,"done":true}}. Indexes start at zero. Use the latest revision for every new write. Add progress through /note with {{"detail":"..."}}.',
            '5. Before stopping, record what was done, what remains unverified and the next step. Use status="lam_do" for incomplete work, or status="cho_duyet" for owner review.',
            '6. Check changed files with the tools in the source repository. Do not refer to internal installers or scripts that are not in this repository. Keep runtime data, backups and secrets outside source control.',
            '7. Record a brief handoff in the task. When project files changed, update the existing project changelog and commit only the assigned changes using Git. If no files changed, say so.',
            f'8. POST {base}/api/tasks/<id>/handoff with status, done, stopped_at, next_step, files_changed (array) and backup. Include question only when an owner decision is needed. Handoff ends the session’s edit ownership.',
            '9. Only the owner accepts results, marks a task Done or deletes tasks. Do not send status="xong". Memory proposals also require owner review.',
            f'Recall approved memory: GET {base}/api/memory/recall?q=... with X-SCM-AI-Name. New memories are proposals, never owner approvals.',
            '',
        ]
    return [
        '## Quy trình làm việc qua API',
        '0. Kiểm tra thẻ đã có để tránh trùng. Chỉ tạo CV Chờ làm khi được yêu cầu. Quyền tạo không cấp quyền sửa. Không gửi assignee, handoff hay bước đã hoàn thành.',
        f'POST {base}/api/tasks với JSON title, goal (tối đa 2000 ký tự), steps và status="cho_lam". Headers: Content-Type: application/json; Origin: {base}; X-SCM-AI-Name: tên AI chuẩn; X-Lite-Session: tự sinh 64 ký tự hex thường; Idempotency-Key: tự sinh 32 ký tự hex. Giữ bí mật phiên. Mất phản hồi thì gửi lại đúng phiên, key và nội dung. Thành công là HTTP 201 có task.id, hoặc HTTP 200 có replayed và id. Nếu chỉ được giao tạo thẻ thì dừng ở đây.',
        f'1. GET {base}/api/tasks/<id> để đọc task.revision.',
        f'2. POST {base}/api/tasks/<id>/claim với cùng Origin, tên AI và phiên. If-Match là revision mới nhất trong ngoặc kép. Mỗi thao tác mới dùng Idempotency-Key mới; khi gửi lại giữ nguyên key. Gặp 403 hoặc 409 thì báo lỗi, xung đột rồi dừng, không vượt quyền. Không xin cookie, mật khẩu hoặc mã duyệt của chủ máy.',
        '3. Trước khi sửa tệp dự án, sao lưu ra ngoài mã nguồn và kiểm bản sao. Dùng Git worktree riêng trong dự án được giao khi phù hợp. Thử bằng dữ liệu giả.',
        f'4. POST {base}/api/tasks/<id>/step với {{"index":0,"done":true}}. Đếm từ 0, lấy revision mới nhất trước mỗi lượt ghi mới. Ghi tiến độ qua /note với {{"detail":"..."}}.',
        '5. Trước khi dừng, ghi đã làm gì, phần chưa xác minh và bước tiếp theo. Dùng status="lam_do" nếu làm dở, hoặc status="cho_duyet" khi chờ chủ máy xem.',
        '6. Kiểm tệp đã sửa bằng công cụ có trong kho nguồn. Không dùng chỉ dẫn bộ cài hoặc đường dẫn công cụ nội bộ không có trong kho này. Giữ dữ liệu chạy, bản sao lưu và bí mật ngoài Git.',
        '7. Ghi bàn giao ngắn vào thẻ. Nếu sửa tệp dự án, cập nhật sổ thay đổi đang có và dùng Git ghi đúng phần được giao. Nếu không sửa tệp, ghi rõ điều đó.',
        f'8. POST {base}/api/tasks/<id>/handoff với status, done, stopped_at, next_step, files_changed (mảng) và backup. Chỉ thêm question khi cần chủ máy quyết định. Bàn giao kết thúc quyền sửa của phiên.',
        '9. Chỉ chủ máy nghiệm thu, chốt Xong hoặc xóa thẻ. AI không gửi status="xong". Ghi nhớ do AI đề xuất cũng cần chủ máy duyệt.',
        f'Tra ghi nhớ đã duyệt: GET {base}/api/memory/recall?q=... kèm X-SCM-AI-Name. Ghi nhớ mới là đề xuất, không phải quyền tự duyệt.',
        '',
    ]

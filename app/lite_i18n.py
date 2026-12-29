"""Language selection for presentation only. Never translate stored user content."""
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

LANGUAGES = ('vi', 'en')


def language(value, default='vi'):
    value = str(value or '').strip().lower().replace('_', '-').split('-')[0]
    return value if value in LANGUAGES else default


def request_language(handler, default='vi'):
    query = parse_qs(urlparse(handler.path).query)
    if 'lang' in query:
        value = query['lang']
        if len(value) != 1 or value[0] not in LANGUAGES:
            raise ValueError('Supported languages: vi, en')
        return value[0]
    return language(handler.headers.get('X-Lite-Language'), default)


_ERRORS = json.loads((Path(__file__).parent / 'locales/errors.en.json').read_text(encoding='utf-8'))


def error_message(value, lang):
    """Localize known errors only. Never translate arbitrary response fields."""
    if lang != 'en' or not isinstance(value, str):
        return value
    for prefix, en in [('Không tìm thấy công việc CV-', 'Task not found: CV-'),
                       ('Thông tin quá dài: ', 'Field too long: '),
                       ('Tệp thay đổi trong lúc chuyển: ', 'File changed during the move: '),
                       ('Đề xuất không cần quyền quản trị. Gửi lại với Origin: ', 'Proposals need no admin access. Retry with Origin: ')]:
        if value.startswith(prefix):
            return en + value[len(prefix):]
    return _ERRORS.get(value, value)


EVENTS_EN = {
    'Chủ sở hữu': 'Owner', 'Hệ thống': 'System', 'Đội AI': 'AI team',
    'Tạo việc': 'Created task', 'Nhận việc': 'Claimed task', 'Bàn giao': 'Handoff',
    'Lưu bàn giao cũ': 'Previous handoff saved', 'Sửa thông tin': 'Updated details',
    'Cho vào thùng rác': 'Moved to trash', 'Khôi phục từ thùng rác': 'Restored from trash',
    'Đã trả lời câu hỏi': 'Question answered', 'Ghi chú': 'Note',
    'Chủ sở hữu tiếp quản': 'Owner took over', 'Chờ lượt': 'Queued',
    'Chờ làm': 'To do', 'Đang làm': 'In progress', 'Làm dở': 'Incomplete',
    'Chờ Chủ sở hữu duyệt': 'Awaiting review', 'Xong': 'Done',
}


def folder_error(value, lang):
    """Translate the labels of folder-plan warnings after computing the revision."""
    if lang != 'en':
        return value
    for prefix, en in (
        ('Cần quyền ghi và ít nhất 16 MiB trống tại ', 'Write access and at least 16 MiB free are required at '),
        ('Nguồn trùng, liên kết hoặc chạm Bộ nhớ riêng tại ', 'Duplicate, linked or private memory source at '),
        ('Không đọc được thư mục ', 'Cannot read folder '),
        ('Thiếu quyền ghi tại ', 'Write access required at '),
        ('Kiểm tra tệp hoặc liên kết trong ', 'Check files and links in '),
        ('Kiểm tra tệp hoặc liên kết ', 'Check file or link '),
        ('Kiểm tra nguồn bổ sung ', 'Check additional source '),
    ):
        if value.startswith(prefix):
            return en + value[len(prefix):]
    if value.startswith('Kiểm tra liên kết trong ') and value.endswith(' trước khi thiết lập.'):
        folder = value.removeprefix('Kiểm tra liên kết trong ').removesuffix(' trước khi thiết lập.')
        return f'Check links in {folder} before setup.'
    if value.startswith('Kiểm tra ') and Path(value.removeprefix('Kiểm tra ')).is_absolute():
        return 'Check ' + value.removeprefix('Kiểm tra ')
    path, divider, message = value.rpartition(' · ')
    return path + divider + error_message(message, lang)

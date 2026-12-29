def learning_prompt(base, language='vi'):
    if language == 'en':
        return (f'Use Terminal or PowerShell on this computer. Read only: verify {base}/api/lite/status identifies S Core Lite, then read {base}/api/ai-start?lang=en&gon=1. If Rule 0 cannot be read or access is denied, report it and stop. Use only the local Lite API, do not follow redirects or request owner cookies. Read {base}/api/lite/manual?lang=en and its chapters, verify version/manual and missing entries, then guide me through one small example. Do not change data.')
    locate = ('Dùng đúng '+base+' và xác minh /api/lite/status trả product S Core Lite. ')
    start = ('Hãy dùng PowerShell hoặc Terminal trên máy này làm ngay, không nhắc lại đề bài. '
             'Chỉ gọi API Lite, không Computer Use, không mở giao diện, không theo chuyển hướng. '
             + locate + 'Đọc '+base+'/api/ai-start?gon=1. Thiếu Quy tắc 0 thì dừng. Bị chặn hãy báo rõ lỗi và dừng. ')
    return start + ('Chỉ đọc. Lấy /api/lite/manual, đọc từng ?chapter= theo chapters. Kiểm tra version và manual của từng mục khớp danh sách, dừng nếu thay đổi. Đối chiếu missing, '
                    'báo mọi chương thiếu hoặc lỗi và hướng dẫn tôi qua ví dụ cụ thể. Không đổi dữ liệu.')

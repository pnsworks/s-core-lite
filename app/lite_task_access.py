"""Compatibility endpoint for AI clients predating direct task sessions."""


def manage(client, data, get_task, log, error):
    # Compatibility for older AI clients. No separate approval is needed.
    if data.get('op') == 'request':
        tid = data.get('id')
        if not client.candidate or not client.holder or type(tid) is not int or not 0 < tid < 2**63:
            raise error('Cần tên AI, mã phiên và số thẻ hợp lệ.', 400)
        task = get_task(tid)
        if task['archived'] or task['deleted_at']:
            raise error('Thẻ đã lưu trữ hoặc xóa.', 409)
        return {'ok':True,'id':tid,'actor':client.candidate,'state':'active','approval_required':False}
    if data.get('op') == 'list' and client.ui:
        return {'sessions':[]}
    raise error('Không còn bước duyệt quyền phiên AI. Nhận việc trực tiếp bằng claim.', 410)

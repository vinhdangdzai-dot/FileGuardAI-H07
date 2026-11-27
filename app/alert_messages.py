"""Localized security alert content; codes and severities are language independent."""

CATALOG = {
    'PT-001': ('HIGH',
        ("Dấu hiệu truy cập vượt thư mục", "Bộ kiểm tra xác nhận có thành phần thư mục cha.", "Xác minh mục đích truy cập theo mã sự kiện."),
        ("Path traversal indicator", "The validator confirmed a parent-directory component.", "Review the request purpose using the event ID.")),
    'PT-002': ('MEDIUM',
        ("Mã hóa đường dẫn bất thường", "Bộ kiểm tra phát hiện mã hóa cấu trúc URL còn sót lại.", "Kiểm tra cách ứng dụng khách mã hóa đường dẫn."),
        ("Unusual path encoding", "The validator detected residual structural URL encoding.", "Review how the client encodes the path.")),
    'PT-003': ('HIGH',
        ("Đường dẫn tuyệt đối bị từ chối", "Bộ kiểm tra xác nhận đường dẫn tuyệt đối.", "Chọn tệp từ kho được bảo vệ."),
        ("Absolute path rejected", "The validator confirmed an absolute path.", "Select a file from the protected repository.")),
    'PT-004': ('HIGH',
        ("Đường dẫn ngoài phạm vi bảo vệ", "Kiểm tra phạm vi xác định đường dẫn nằm ngoài kho tệp.", "Rà soát sự kiện và phạm vi kho được phép."),
        ("Path outside protected directory", "The boundary check found a path outside the file repository.", "Review the event and the permitted repository boundary.")),
    'PT-005': ('HIGH',
        ("Liên kết vượt phạm vi", "Hệ thống xác nhận đích liên kết nằm ngoài phạm vi.", "Kiểm tra đích liên kết và quyền kho tệp."),
        ("Link outside permitted boundary", "The system confirmed a link target outside the permitted boundary.", "Review the link target and repository permissions.")),
    'PT-006': ('MEDIUM',
        ("Ký tự đường dẫn không hợp lệ", "Bộ kiểm tra từ chối ký tự trong đường dẫn hoặc tên tệp.", "Chọn lại tệp từ danh sách tài liệu."),
        ("Invalid path character", "The validator rejected a character in the path or filename.", "Select the file again from the document list.")),
    'PT-007': ('LOW',
        ("Đường dẫn quá dài", "Độ dài vượt giới hạn của bộ kiểm tra.", "Chọn đường dẫn ngắn hơn từ kho tài liệu."),
        ("Path length limit exceeded", "The path exceeded the validator's length limit.", "Select a shorter path from the document repository.")),
    'PT-008': ('INFO',
        ("Yêu cầu chưa được cấp quyền", "Chính sách quyền tải từ chối yêu cầu.", "Đăng nhập để truy cập tài liệu hạn chế."),
        ("File access requires authorization", "The download authorization policy denied the request.", "Sign in to access restricted documents.")),
    'PT-009': ('LOW',
        ("Tham số đường dẫn không hợp lệ", "Yêu cầu phải có đúng một tham số đường dẫn.", "Chọn lại tệp từ danh sách tài liệu."),
        ("Invalid path parameter", "The request must contain exactly one path parameter.", "Select the file again from the document list.")),
    'AI-001': ('MEDIUM',
        ("AI phát hiện yêu cầu nghi vấn", "Logistic Regression gắn nhãn nghi vấn.", "Đối chiếu nhật ký và kết quả kiểm tra chính sách."),
        ("AI flagged a suspicious request", "Logistic Regression assigned a suspicious label.", "Review the log alongside the policy outcome.")),
    'AI-002': ('SAFE',
        ("AI không phát hiện bất thường", "Logistic Regression gắn nhãn lành tính.", "Đối chiếu kết quả với quyết định truy cập."),
        ("AI found no abnormal indicators", "Logistic Regression assigned a benign label.", "Review the result alongside the access decision.")),
    'AI-003': ('INFO',
        ("Mô hình AI sẵn sàng", "Mô hình Logistic Regression đã tải thành công.", "Theo dõi trạng thái mô hình."),
        ("AI model ready", "The Logistic Regression model loaded successfully.", "Monitor model status.")),
    'AI-004': ('HIGH',
        ("Không thể tải mô hình AI", "Khởi tạo mô hình Logistic Regression gặp lỗi.", "Kiểm tra nhật ký khởi tạo mô hình."),
        ("AI model failed to load", "Logistic Regression model initialization failed.", "Review model initialization logs.")),
    'AI-005': ('MEDIUM',
        ("Phân tích AI thất bại", "Phân tích Logistic Regression lỗi và IPS vẫn đưa ra quyết định.", "Kiểm tra trạng thái mô hình và nhật ký IPS."),
        ("AI analysis failed", "Logistic Regression analysis failed and IPS still issued a decision.", "Review model health and the IPS log.")),
    'IDS-001': ('HIGH',
        ("IDS phát hiện dấu hiệu Path Traversal", "Chế độ thực thi IDS đã từ chối yêu cầu theo cấu hình.", "Rà soát chỉ dấu phát hiện và ngưỡng thực thi."),
        ("IDS detected path traversal indicators", "Configured IDS enforcement denied the request.", "Review the detection indicators and enforcement threshold.")),
    'IPS-001': ('HIGH',
        ("IPS chặn truy cập ngoài phạm vi", "IPS đã áp dụng ranh giới kho tài liệu.", "Xác minh đích và chính sách kho tệp."),
        ("IPS blocked out-of-bound access", "IPS enforced the document repository boundary.", "Verify the target and repository policy.")),
    'IPS-002': ('HIGH',
        ("IPS từ chối theo chính sách", "Yêu cầu không đáp ứng chính sách truy cập tệp.", "Rà soát nguyên nhân đã ghi và chính sách áp dụng."),
        ("IPS denied access under policy", "The request did not meet the file access policy.", "Review the logged reason and the applied policy.")),
    'IPS-003': ('HIGH',
        ("IPS chặn yêu cầu dù AI không cảnh báo", "IPS từ chối yêu cầu có nhãn AI lành tính.", "Rà soát lý do IPS và kết quả mô hình theo mã sự kiện."),
        ("IPS blocked a request that AI did not flag", "IPS denied a request that AI labeled benign.", "Review the IPS reason and model result using the event ID.")),
    'IPS-004': ('SAFE',
        ("Yêu cầu đáp ứng chính sách truy cập", "Yêu cầu đã qua các bước kiểm tra quyền tải.", "Tiếp tục theo dõi nhật ký truy cập."),
        ("Request met the access policy", "The request passed download policy checks.", "Continue monitoring access logs.")),
}

REASON_CODES = {
    'Đường dẫn chứa mã hóa cấu trúc URL còn sót lại': 'PT-002',
    'Truy cập ngoài thư mục cho phép': 'PT-004',
    'Handle trỏ ngoài thư mục cho phép': 'PT-004',
    'Đường dẫn chứa ký tự điều khiển': 'PT-006',
    'Tên tệp chứa ký tự không hợp lệ': 'PT-006',
    'Yêu cầu phải có đúng một tham số path': 'PT-009',
}

LABELS = {
    'SAFE': ('An toàn', 'Safe'), 'INFO': ('Thông tin', 'Informational'),
    'LOW': ('Thấp', 'Low'), 'MEDIUM': ('Trung bình', 'Medium'),
    'HIGH': ('Cao', 'High'), 'CRITICAL': ('Nghiêm trọng', 'Critical'),
    'ALLOW': ('Cho phép', 'Allowed'), 'BLOCK': ('Từ chối', 'Blocked'),
    'ERROR': ('Lỗi xử lý', 'Processing error'), 'MISS': ('Không tìm thấy', 'Not found'),
    'PENDING': ('Đang chờ', 'Pending'), 'ANALYZING': ('Đang phân tích', 'Analyzing'),
    'COMPLETED': ('Hoàn tất', 'Completed'), 'FAILED': ('Thất bại', 'Failed'),
    'SKIPPED': ('Bỏ qua', 'Skipped'),
    'new': ('Mới phát hiện', 'New'), 'seen': ('Đã xem', 'Seen'),
    'resolved': ('Đã xử lý', 'Resolved'),
    'suspicious': ('Nghi vấn', 'Suspicious'), 'benign': ('Lành tính', 'Benign'),
    'unavailable': ('Không khả dụng', 'Unavailable'),
    'UNAVAILABLE': ('Không khả dụng', 'Unavailable'),
    'error': ('Lỗi', 'Error'), 'skipped': ('Bỏ qua', 'Skipped'),
    'ids_enforcement': ('IDS · chế độ thực thi', 'IDS · enforcement'),
    'ips_policy': ('IPS · chính sách', 'IPS · policy'),
    'authorization': ('Quyền tải', 'Download authorization'),
    'filesystem': ('Hệ thống tệp', 'Filesystem'),
    'path_policy': ('IPS · kiểm tra đường dẫn', 'IPS · path policy'),
}

TONES = {'SAFE': 'allow', 'INFO': 'info', 'LOW': 'warn', 'MEDIUM': 'warn',
         'HIGH': 'alert-high', 'CRITICAL': 'block'}

HTTP_MESSAGES = {
    400: (('Yêu cầu không hợp lệ', 'Invalid request'),
          ('Kiểm tra thông tin đã nhập và thử lại.', 'Check the request and try again.')),
    401: (('Yêu cầu đăng nhập', 'Sign-in required'),
          ('Đăng nhập để tiếp tục.', 'Sign in to continue.')),
    403: (('Yêu cầu đã bị từ chối', 'Request denied'),
          ('Kiểm tra quyền truy cập hoặc liên hệ quản trị viên.',
           'Check your access permissions or contact an administrator.')),
    404: (('Không tìm thấy tài nguyên', 'Resource not found'),
          ('Kiểm tra địa chỉ hoặc quay lại kho tệp.', 'Check the address or return to the file repository.')),
    409: (('Thao tác bị xung đột', 'Request conflict'),
          ('Kiểm tra trạng thái hiện tại trước khi thử lại.', 'Check the current state before retrying.')),
    429: (('Quá nhiều yêu cầu', 'Too many requests'),
          ('Vui lòng đợi rồi thử lại.', 'Wait before trying again.')),
    500: (('Lỗi máy chủ', 'Server error'),
          ('Thử lại sau hoặc liên hệ quản trị viên.', 'Try again later or contact an administrator.')),
    503: (('Dịch vụ tạm thời không khả dụng', 'Service temporarily unavailable'),
          ('Vui lòng thử lại sau.', 'Please try again later.')),
}


def localized_text(vi, en):
    from .i18n import display_locale
    return en if display_locale() == 'en' else vi


def alert_label(value):
    return localized_text(*LABELS[value]) if value in LABELS else value


def alert_message(code):
    severity, vi, en = CATALOG[code]
    title, description, recommendation = localized_text(vi, en)
    return dict(code=code, severity=severity, tone=TONES[severity], title=title,
                description=description, recommendation=recommendation)


def event_alert_codes(event, source, policy_code=None):
    action, label = event['action'], event['ml_label']
    codes = []
    if action == 'BLOCK':
        if source == 'authorization':
            codes.append('PT-008')
        elif source == 'ids_enforcement':
            codes.append('IDS-001')
        elif source == 'ips_policy':
            reason = policy_code or REASON_CODES.get(event['reason'])
            if reason:
                codes.append(reason)
            if reason == 'PT-004':
                codes.append('IPS-001')
            if not reason:
                codes.append('IPS-002')
            if label == 'benign':
                codes.append('IPS-003')
    elif action == 'ALLOW' and source == 'path_policy':
        codes.append('IPS-004')

    if label in {'suspicious', 'benign'}:
        codes.append('AI-001' if label == 'suspicious' else 'AI-002')
    elif label == 'error' and source in {'ips_policy', 'path_policy'}:
        codes.append('AI-005')
    return codes


def http_message(code):
    title, description = HTTP_MESSAGES.get(code, HTTP_MESSAGES[500])
    return localized_text(*title), localized_text(*description)


def analysis_status(status):
    if status in {'success', 'cached'}:
        return 'COMPLETED'
    if status in {'pending', 'waiting'}:
        return 'PENDING'
    if status in {'disabled', 'unsupported', 'skipped', 'canceled'}:
        return 'SKIPPED'
    return 'FAILED' if status else 'unavailable'

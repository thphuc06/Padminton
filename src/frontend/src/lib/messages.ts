import { ApiError, type FieldIssue } from '../api/client'

// The API returns stable codes; the web client shows Vietnamese text (team decision 04/12).
// Field messages follow the P-01 / P-02 mockups (PA3 Section 6.2.1).

const PASSWORD_RULE = 'Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số.'

const FIELD_MESSAGES: Record<string, Record<string, string>> = {
  email: {
    required: 'Vui lòng nhập email.',
    invalid_format: 'Email không hợp lệ. Ví dụ: ten@example.com',
    email_taken: 'Email này đã được dùng. Hãy đăng nhập hoặc dùng email khác.',
  },
  password: {
    required: 'Vui lòng nhập mật khẩu.',
    too_short: PASSWORD_RULE,
    letters_and_digits_required: PASSWORD_RULE,
    too_long: 'Mật khẩu tối đa 72 ký tự.',
  },
  display_name: {
    required: 'Vui lòng nhập họ và tên (1–50 ký tự).',
    too_long: 'Họ và tên tối đa 50 ký tự.',
  },
  phone: {
    required: 'Vui lòng nhập số điện thoại liên hệ.',
    too_long: 'Số điện thoại tối đa 20 ký tự.',
  },
  skill_level: {
    required: 'Vui lòng chọn trình độ.',
    out_of_range: 'Vui lòng chọn một mức trình độ từ 1 đến 5.',
  },
}

export function fieldMessage(field: string, code: string): string {
  return FIELD_MESSAGES[field]?.[code] ?? 'Giá trị không hợp lệ.'
}

/** Field → Vietnamese message, for the field errors of an InvalidInput response. */
export function fieldMessages(fields: readonly FieldIssue[]): Record<string, string> {
  return Object.fromEntries(fields.map((f) => [f.field, fieldMessage(f.field, f.code)]))
}

/** A Vietnamese sentence for a failed read (UC-04 E1: report the error and allow a retry). */
export function loadErrorMessage(error: unknown, what: string): string {
  if (error instanceof ApiError && error.code === 'network_error') {
    return `Không kết nối được máy chủ nên chưa tải được ${what}. Vui lòng kiểm tra mạng và thử lại.`
  }
  return `Không tải được ${what}. Vui lòng thử lại.`
}

/** A Vietnamese sentence for an error that is not tied to one field. */
export function generalMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return 'Đã có lỗi xảy ra. Vui lòng thử lại.'
  switch (error.code) {
    case 'network_error':
      return 'Không kết nối được máy chủ. Vui lòng kiểm tra mạng và thử lại.'
    case 'unauthorized':
      return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'
    case 'forbidden':
      return 'Bạn không có quyền thực hiện thao tác này.'
    case 'invalid_input':
      return 'Vui lòng kiểm tra lại các ô được đánh dấu.'
    default:
      return 'Không lưu được thay đổi. Vui lòng thử lại.'
  }
}

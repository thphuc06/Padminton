import { ApiError, type FieldIssue } from '../api/client'
import { MIN_HOLD_MINUTES, MIN_POST_LEAD } from './policy'

// The API returns stable codes; the web client shows Vietnamese text (team decision 04/12).
// Field messages follow the P-01 / P-02 mockups (PA3 Section 6.2.1).

const PASSWORD_RULE = 'Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số.'

const FIELD_MESSAGES: Record<string, Record<string, string>> = {
  group_size: {
    invalid_group_size: 'Số người trong nhóm phải từ 1 đến số chỗ còn lại.',
    int_type: 'Vui lòng nhập số nguyên.',
    greater_than_equal: 'Nhóm phải có ít nhất 1 người.',
  },
  group_skill_min: {
    invalid_group_skill: 'Vui lòng chọn khoảng trình độ hợp lệ.',
    join_skill_outside: 'Trình độ hồ sơ và khoảng trình độ nhóm phải nằm trong mức kèo nhận.',
  },
  message: {
    join_message_too_long: 'Lời nhắn tối đa 200 ký tự.',
    join_message_invalid: 'Lời nhắn có ký tự không hợp lệ.',
  },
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

  // F06 recruitment posts (M-03, M-04): codes of src/backend/README.md, "Recruitment posts".
  title: {
    required: 'Vui lòng nhập tiêu đề (1–100 ký tự).',
    too_long: 'Tiêu đề tối đa 100 ký tự.',
    invalid_characters: 'Tiêu đề chỉ gồm một dòng chữ, không chứa ký tự điều khiển.',
  },
  description: {
    too_long: 'Mô tả tối đa 500 ký tự.',
    invalid_characters: 'Mô tả chỉ được xuống dòng, không chứa ký tự điều khiển khác.',
  },
  skill_min: {
    required: 'Vui lòng chọn trình độ thấp nhất.',
    out_of_range: 'Vui lòng chọn một mức trình độ từ 1 đến 5.',
    int_parsing: 'Vui lòng chọn một mức trình độ từ 1 đến 5.',
    above_skill_max: 'Trình độ thấp nhất không được cao hơn trình độ cao nhất.',
  },
  skill_max: {
    required: 'Vui lòng chọn trình độ cao nhất.',
    out_of_range: 'Vui lòng chọn một mức trình độ từ 1 đến 5.',
    int_parsing: 'Vui lòng chọn một mức trình độ từ 1 đến 5.',
  },
  host_group_headcount: {
    required: 'Vui lòng nhập số người trong nhóm của bạn (ít nhất 1, gồm cả bạn).',
    out_of_range: 'Số người trong nhóm là số nguyên từ 1 trở lên, gồm cả bạn.',
    int_parsing: 'Số người trong nhóm là số nguyên từ 1 trở lên, gồm cả bạn.',
  },
  additional_places: {
    required: 'Vui lòng nhập số người cần tuyển thêm (ít nhất 1).',
    out_of_range: 'Số người cần tuyển thêm là số nguyên từ 1 trở lên.',
    int_parsing: 'Số người cần tuyển thêm là số nguyên từ 1 trở lên.',
    below_approved: 'Số người cần tuyển không được ít hơn số người đã được duyệt.',
    total_out_of_range: 'Nhóm của bạn và số người cần tuyển thêm cộng lại tối đa 32.767 người.',
  },
  images: {
    too_many: 'Mỗi kèo có tối đa 3 ảnh.',
    image_too_large: 'Mỗi ảnh tối đa 5 MB.',
    unsupported_image_type: 'Chỉ nhận ảnh JPG hoặc PNG.',
  },
  remove_image_ids: {
    not_found: 'Ảnh cần xoá không còn trong kèo. Ảnh của kèo vừa được tải lại, vui lòng kiểm tra rồi lưu lại.',
  },
  // F09 (UC-15): the booking headcount p of a converted hold (BR-18).
  headcount: {
    below_planned: 'Số người chơi phải ít nhất bằng nhóm của bạn cộng số người đã được duyệt.',
    out_of_range: 'Số người chơi tối đa 32.767.',
  },
  // The interval chosen on G-02 (UC-14, BR-07): shown above the form, with a link to choose again.
  court_id: {
    not_found: 'Sân này không tồn tại.',
    court_suspended: 'Sân đang tạm ngưng nhận lịch mới.',
    not_hold_interval: 'Phải xác nhận đúng sân đang giữ cho kèo.',
  },
  start: {
    in_past: 'Khung giờ này đã qua.',
    not_whole_slots: 'Khung giờ phải gồm các khung 60 phút trọn vẹn.',
    outside_operating_hours: 'Khung giờ nằm ngoài giờ mở cửa.',
    not_hold_interval: 'Phải xác nhận đúng và đủ khung giờ đang giữ cho kèo.',
    hold_window_too_short:
      `Cần tạo kèo trước giờ chơi ít nhất ${MIN_POST_LEAD}, để sân được giữ tạm tối thiểu ${MIN_HOLD_MINUTES} phút trước hạn hủy.`,
  },
  end: {
    not_after_start: 'Giờ kết thúc phải sau giờ bắt đầu.',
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
    case 'save_failed':
      return 'Máy chủ chưa lưu được thay đổi. Vui lòng thử lại sau ít phút.'
    case 'join_request_exists':
      return 'Bạn đã gửi yêu cầu tham gia kèo này.'
    case 'join_request_rejected':
      return 'Bạn không thể gửi lại yêu cầu sau khi bị chủ kèo từ chối.'
    case 'recruitment_unavailable':
      return 'Kèo hiện không nhận thêm yêu cầu tham gia.'
    case 'insufficient_places':
      return 'Số chỗ còn lại không đủ cho cả nhóm. Yêu cầu vẫn chờ duyệt.'
    // F09 hold conversion
    case 'hold_expired':
      return 'Đã hết hạn giữ sân nên không thể xác nhận đặt sân. Kèo đã đóng.'
    case 'hold_converted':
      return 'Sân của kèo này đã được đặt.'
    case 'price_changed':
      return 'Giá sân vừa thay đổi. Vui lòng xem tổng tiền mới và xác nhận lại.'
    // F06 recruitment posts
    case 'interval_taken':
      return 'Khung giờ này vừa được người khác giữ hoặc đặt. Vui lòng chọn khung giờ khác.'
    case 'hold_limit_reached':
      return 'Bạn đã giữ tạm số sân tối đa cho các kèo. Hãy chờ một kèo được đặt sân hoặc hết hạn giữ sân.'
    case 'post_not_editable':
      return 'Kèo đã đóng (hết hạn giữ sân, sân bị hủy hoặc đã đến giờ chơi) nên không thể sửa nữa.'
    case 'image_too_large':
      return 'Mỗi ảnh tối đa 5 MB.'
    case 'unsupported_image_type':
      return 'Chỉ nhận ảnh JPG hoặc PNG.'
    case 'not_found':
      return 'Không tìm thấy dữ liệu này. Có thể nó đã bị xoá.'
    default:
      return 'Không lưu được thay đổi. Vui lòng thử lại.'
  }
}

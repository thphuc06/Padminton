import type { SkillLevel } from '../api/accounts'

// BR-13 scale, lowest to highest. Labels and descriptions follow the P-02 mockup. Skill levels
// are self-reported and never verified (FR-02, NFR-16): always show the "Tự khai" note.
export const SKILL_LEVELS: ReadonlyArray<{
  value: SkillLevel
  label: string
  description: string
}> = [
  { value: 1, label: 'Mới chơi (Yếu)', description: 'Đang tập cầm vợt và các cú đánh cơ bản' },
  { value: 2, label: 'Trung bình yếu (TB-)', description: 'Đánh qua lại được, chưa ổn định' },
  { value: 3, label: 'Trung bình (TB)', description: 'Đánh ổn định, biết xoay vị trí đánh đôi cơ bản' },
  { value: 4, label: 'Trung bình khá (TB+)', description: 'Đập cầu ổn định, di chuyển tốt' },
  { value: 5, label: 'Khá', description: 'Trình độ câu lạc bộ thi đấu hoặc giải phong trào' },
]

/** "Mức 3 – Trung bình (TB)" */
export function skillOptionLabel(value: SkillLevel): string {
  const level = SKILL_LEVELS.find((s) => s.value === value)
  return level ? `Mức ${level.value} – ${level.label}` : `Mức ${value}`
}

export const SELF_REPORTED_NOTE = 'Tự khai, hệ thống không xác minh'

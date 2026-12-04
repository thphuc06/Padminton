import { Route, Routes } from 'react-router'

import { RequireAuth } from './auth/RequireAuth'
import { Layout } from './components/Layout'
import { AuthPage } from './pages/AuthPage'
import { CourtDetailsPage } from './pages/CourtDetailsPage'
import { CourtListPage } from './pages/CourtListPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { PlaceholderPage } from './pages/PlaceholderPage'
import { ProfilePage } from './pages/ProfilePage'
import { PATHS } from './routes'

/**
 * Screens of PA3 Section 6.1. F01 provides the frame, log-in, registration and profile; F02 the
 * court list and court details; the other screens are placeholders that each feature replaces
 * with its own page.
 */
function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<CourtListPage />} />
        <Route path={PATHS.court} element={<CourtDetailsPage />} />
        <Route
          path={PATHS.newBooking}
          element={
            <RequireAuth role="player">
              <PlaceholderPage
                title="Xác nhận đặt sân"
                screen="P-03 Xác nhận đặt sân"
                feature="F03"
                description="Nhập số người, xem giá do hệ thống tính và xác nhận trước khi hết thời gian giữ chỗ."
              />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.newMatch}
          element={
            <RequireAuth role="player">
              <PlaceholderPage
                title="Tạo kèo"
                screen="M-03 Tạo kèo"
                feature="F06"
                description="Tạo bài tuyển người và giữ sân tạm thời cho khung giờ đã chọn."
              />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.matches}
          element={
            <PlaceholderPage
              title="Kèo đang tuyển"
              screen="M-01 Bảng kèo"
              feature="F07"
              description="Tìm kèo theo trình độ, ngày và giờ chơi; sắp xếp theo giờ hoặc trình độ."
            />
          }
        />
        <Route path={PATHS.login} element={<AuthPage mode="login" />} />
        <Route path={PATHS.register} element={<AuthPage mode="register" />} />

        <Route
          path={PATHS.profile}
          element={
            <RequireAuth role="player">
              <ProfilePage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.myBookings}
          element={
            <RequireAuth role="player">
              <PlaceholderPage
                title="Lịch đặt của tôi"
                screen="P-04 Lịch đặt của tôi"
                feature="F03, F04"
                description="Danh sách sân bạn đã đặt, trạng thái và hủy lịch trước hạn."
              />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.myMatches}
          element={
            <RequireAuth role="player">
              <PlaceholderPage
                title="Kèo của tôi"
                screen="M-05 Kèo của tôi"
                feature="F06, F08"
                description="Các yêu cầu tham gia bạn đã gửi và các kèo bạn làm chủ."
              />
            </RequireAuth>
          }
        />

        <Route
          path={PATHS.admin}
          element={
            <RequireAuth role="admin">
              <PlaceholderPage
                title="Quản lý sân"
                screen="A-01 Quản lý sân"
                feature="F05"
                description="Thêm, sửa sân và chuyển trạng thái Hoạt động / Tạm ngưng."
              />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.adminHours}
          element={
            <RequireAuth role="admin">
              <PlaceholderPage
                title="Giờ mở cửa"
                screen="A-03 Giờ mở cửa"
                feature="F05"
                description="Đặt giờ mở và đóng cửa áp dụng cho mọi sân."
              />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.adminPrices}
          element={
            <RequireAuth role="admin">
              <PlaceholderPage
                title="Bảng giá"
                screen="A-04 Bảng giá"
                feature="F05"
                description="Giá cơ bản và giá giờ cao điểm theo khung giờ trong ngày."
              />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.adminSchedule}
          element={
            <RequireAuth role="admin">
              <PlaceholderPage
                title="Lịch sân"
                screen="A-05 Lịch sân"
                feature="F05"
                description="Lịch đặt toàn cơ sở theo ngày, nhập và hủy lịch đặt ngoài."
              />
            </RequireAuth>
          }
        />

        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

export default App

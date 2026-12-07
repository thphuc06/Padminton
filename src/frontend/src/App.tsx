import { Route, Routes } from 'react-router'

import { RequireAuth } from './auth/RequireAuth'
import { Layout } from './components/Layout'
import { AdminSchedulePage } from './pages/AdminSchedulePage'
import { AdminCourtsPage, AdminHoursPage, AdminPricesPage } from './pages/AdminSettingsPages'
import { AuthPage } from './pages/AuthPage'
import { BookingPage } from './pages/BookingPage'
import { MyBookingsPage } from './pages/MyBookingsPage'
import { CourtDetailsPage } from './pages/CourtDetailsPage'
import { CourtListPage } from './pages/CourtListPage'
import { HostMatchPage } from './pages/HostMatchPage'
import { MatchBoardPage } from './pages/MatchBoardPage'
import { MatchDetailsPage } from './pages/MatchDetailsPage'
import { MyMatchesPage } from './pages/MyMatchesPage'
import { NewMatchPage } from './pages/NewMatchPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { NotificationsPage } from './pages/NotificationsPage'
import { ProfilePage } from './pages/ProfilePage'
import { PATHS } from './routes'

/**
 * Screens of PA3 Section 6.1: F01 the frame, log-in, registration and profile; F02 the court list
 * and court details; F03/F04 P-03 and P-04; F05 the administrator screens A-01 to A-05; F06 M-03,
 * M-04 and M-05; F07 M-01 and M-02; F08 the join requests on M-02, M-04 and M-05; F09 the court
 * card of M-04; F10 the notifications page and the hold-expiry banner.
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
              <BookingPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.newMatch}
          element={
            <RequireAuth role="player">
              <NewMatchPage />
            </RequireAuth>
          }
        />
        <Route path={PATHS.matches} element={<MatchBoardPage />} />
        <Route path={PATHS.match} element={<MatchDetailsPage />} />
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
              <MyBookingsPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.notifications}
          element={
            <RequireAuth role="player">
              <NotificationsPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.myMatches}
          element={
            <RequireAuth role="player">
              <MyMatchesPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.myMatch}
          element={
            <RequireAuth role="player">
              <HostMatchPage />
            </RequireAuth>
          }
        />

        <Route
          path={PATHS.admin}
          element={
            <RequireAuth role="admin">
              <AdminCourtsPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.adminHours}
          element={
            <RequireAuth role="admin">
              <AdminHoursPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.adminPrices}
          element={
            <RequireAuth role="admin">
              <AdminPricesPage />
            </RequireAuth>
          }
        />
        <Route
          path={PATHS.adminSchedule}
          element={
            <RequireAuth role="admin">
              <AdminSchedulePage />
            </RequireAuth>
          }
        />

        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

export default App

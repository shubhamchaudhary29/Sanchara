import { Route, Routes } from 'react-router-dom'
import { useAuth } from './auth/AuthContext'
import { CATEGORIES } from './lib/categories'
import CategorySection from './components/CategorySection'
import Layout from './components/Layout'
import { AdminRoute, ProtectedRoute } from './components/ProtectedRoute'
import AdminPage from './pages/AdminPage'
import JourneyBookPage from './pages/journeys/JourneyBookPage'
import JourneysPage from './pages/journeys/JourneysPage'
import HomePage from './pages/HomePage'
import LandingPage from './pages/LandingPage'
import SellPage from './pages/vendor/SellPage'
import VendorDashboard from './pages/vendor/VendorDashboard'
import MovieBookPage from './pages/movies/MovieBookPage'
import MoviePage from './pages/movies/MoviePage'
import NowShowingPage from './pages/movies/NowShowingPage'
import LoginPage from './pages/LoginPage'
import MyBookingsPage from './pages/MyBookingsPage'
import RegisterPage from './pages/RegisterPage'
import VerifyEmailPage from './pages/VerifyEmailPage'
import { NotFoundPage } from './pages/StatusPage'

/** The front door: a landing page for visitors, the booking tiles once you're logged in. */
function Front() {
  const { isLoggedIn } = useAuth()
  return isLoggedIn ? <HomePage /> : <LandingPage />
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/" element={<Front />} />
        <Route element={<ProtectedRoute />}>
          {CATEGORIES.map((c) => (
            <Route key={c.key} path={c.path} element={<CategorySection category={c.key} />}>
              {c.key === 'movie' ? (
                <>
                  <Route index element={<NowShowingPage />} />
                  <Route path=":title" element={<MoviePage />} />
                  <Route path=":title/book/:id" element={<MovieBookPage />} />
                </>
              ) : (
                <>
                  <Route index element={<JourneysPage category={c.key} />} />
                  <Route path="book/:id" element={<JourneyBookPage category={c.key} />} />
                </>
              )}
            </Route>
          ))}
          <Route path="/bookings" element={<MyBookingsPage />} />
          <Route path="/sell" element={<SellPage />} />
          <Route path="/vendor" element={<VendorDashboard />} />
        </Route>
        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<AdminPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { AdminRoute, ProtectedRoute } from './components/ProtectedRoute'
import EventsPage from './pages/EventsPage'
import LoginPage from './pages/LoginPage'
import MyBookingsPage from './pages/MyBookingsPage'
import RegisterPage from './pages/RegisterPage'

function ComingSoon({ title }: { title: string }) {
  return <h1 className="text-3xl font-bold">{title}</h1>
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route element={<ProtectedRoute />}>
          <Route path="/" element={<EventsPage />} />
          <Route path="/bookings" element={<MyBookingsPage />} />
        </Route>
        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<ComingSoon title="Admin" />} />
        </Route>
      </Route>
    </Routes>
  )
}

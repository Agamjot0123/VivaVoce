import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import Board from './pages/Board'
import Order from './pages/Order'
import Staff from './pages/Staff'

export default function App() {
  return (
    <BrowserRouter>
      <nav className="nav">
        <Link to="/">Order</Link>
        <Link to="/board">Token board</Link>
        <Link to="/staff">Staff</Link>
      </nav>
      <Routes>
        <Route path="/" element={<Order />} />
        <Route path="/board" element={<Board />} />
        <Route path="/staff" element={<Staff />} />
      </Routes>
    </BrowserRouter>
  )
}

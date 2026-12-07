import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { UtensilsCrossed } from "lucide-react";
import { DemoPage } from "./pages/DemoPage";
import { GuestPage } from "./pages/GuestPage";
import { KitchenPage } from "./pages/KitchenPage";
import { LandingPage } from "./pages/LandingPage";
import { ManagerPage } from "./pages/ManagerPage";
import { StaffPage } from "./pages/StaffPage";

export function App() {
  return (
    <BrowserRouter>
      <header className="topbar">
        <NavLink to="/" className="topbar-brand">
          <UtensilsCrossed size={20} color="#f59e0b" />
          <span>Spice Garden QR Dine-In</span>
        </NavLink>
        <nav className="topbar-nav">
          <NavLink to="/" end className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
            Home
          </NavLink>
          <NavLink to="/t/3" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
            Guest (Table 3)
          </NavLink>
          <NavLink to="/staff" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
            Server PWA
          </NavLink>
          <NavLink to="/kitchen" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
            Kitchen / Bar
          </NavLink>
          <NavLink to="/manager" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
            Manager &amp; Printer
          </NavLink>
          <NavLink to="/demo" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
            Live Demo
          </NavLink>
        </nav>
      </header>

      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/t/:tableNumber" element={<GuestPage />} />
        <Route path="/staff" element={<StaffPage />} />
        <Route path="/kitchen" element={<KitchenPage />} />
        <Route path="/manager" element={<ManagerPage />} />
        <Route path="/demo" element={<DemoPage />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;

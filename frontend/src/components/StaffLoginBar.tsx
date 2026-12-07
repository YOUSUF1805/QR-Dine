import { useEffect, useState } from "react";
import { LogOut, UserCheck } from "lucide-react";
import { apiFetch } from "../api";
import { Staff } from "../types";

interface Props {
  allowedRoles: Staff["role"][];
  storageKey?: string;
  onAuthChange: (token: string | null, staff: Staff | null) => void;
  compact?: boolean;
}

export function StaffLoginBar({
  allowedRoles,
  storageKey = "staff_auth",
  onAuthChange,
  compact = false,
}: Props) {
  const [token, setToken] = useState<string | null>(() => {
    const raw = localStorage.getItem(storageKey);
    return raw ? JSON.parse(raw).token : null;
  });
  const [staff, setStaff] = useState<Staff | null>(() => {
    const raw = localStorage.getItem(storageKey);
    return raw ? JSON.parse(raw).staff : null;
  });
  const [demoUsers, setDemoUsers] = useState<Staff[]>([]);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("demo123");
  const [error, setError] = useState("");

  useEffect(() => {
    if (token && staff && allowedRoles.includes(staff.role)) {
      onAuthChange(token, staff);
    } else {
      onAuthChange(null, null);
    }
    apiFetch<Staff[]>("/api/auth/demo-staff")
      .then((list) => setDemoUsers(list.filter((s) => allowedRoles.includes(s.role))))
      .catch(() => {});
  }, []);

  const doLogin = async (user: string, pass: string) => {
    setError("");
    try {
      const res = await apiFetch<{ access_token: string; staff: Staff }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username: user, password: pass }),
      });
      if (!allowedRoles.includes(res.staff.role)) {
        setError(`Role ${res.staff.role} cannot access this view.`);
        return;
      }
      localStorage.setItem(storageKey, JSON.stringify({ token: res.access_token, staff: res.staff }));
      setToken(res.access_token);
      setStaff(res.staff);
      onAuthChange(res.access_token, res.staff);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const logout = () => {
    localStorage.removeItem(storageKey);
    setToken(null);
    setStaff(null);
    onAuthChange(null, null);
  };

  if (token && staff && allowedRoles.includes(staff.role)) {
    return (
      <div
        className="card"
        style={{
          marginBottom: 12,
          padding: compact ? "8px 12px" : "12px 16px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 8,
          flexWrap: "wrap",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <UserCheck size={16} color="#059669" />
          <strong>{staff.name}</strong>
          <span className="badge badge-blue">{staff.role}</span>
        </div>
        <button className="btn btn-outline btn-sm" onClick={logout}>
          <LogOut size={14} /> Switch Staff
        </button>
      </div>
    );
  }

  return (
    <div className="card" style={{ marginBottom: 14 }}>
      <div style={{ fontWeight: 700, marginBottom: 8 }}>Staff Sign-In ({allowedRoles.join(" / ")})</div>
      {error && <div className="alert-banner alert-red">{error}</div>}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        {demoUsers.map((u) => (
          <button
            key={u.id}
            className="btn btn-primary btn-sm"
            onClick={() => doLogin(u.username, "demo123")}
          >
            1-Click: {u.name} ({u.role})
          </button>
        ))}
      </div>
      {!compact && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            doLogin(username, password);
          }}
          style={{ display: "flex", gap: 8, flexWrap: "wrap" }}
        >
          <input
            className="input"
            style={{ maxWidth: 180 }}
            placeholder="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <input
            className="input"
            style={{ maxWidth: 160 }}
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <button className="btn btn-outline" type="submit">
            Login
          </button>
        </form>
      )}
    </div>
  );
}

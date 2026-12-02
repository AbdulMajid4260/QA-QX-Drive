import React, { useState, useEffect } from "react";
import { request, send, origin } from "./api";
import { Icons } from "./Icons";

export function SuperadminGate({ ready, act, onExit }) {
    const [email, setEmail] = useState("");
    const [otp, setOtp] = useState("");
    const [otpSent, setOtpSent] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [msg, setMsg] = useState("");

    async function handleSendOtp(e) {
        e.preventDefault();
        setError("");
        setMsg("");
        setLoading(true);
        try {
            await send("/office/auth/send-otp", {
                email: email.trim(),
                purpose: "superadmin",
            });
            setOtpSent(true);
            setMsg(`Superadmin verification code sent to ${email.trim()}. Please check your email inbox.`);
        } catch (err) {
            setError(err.message || "Unauthorized: Only the designated Superadmin can access this portal.");
        } finally {
            setLoading(false);
        }
    }

    async function handleVerifyOtp(e) {
        e.preventDefault();
        setError("");
        setLoading(true);
        try {
            await send("/office/auth/verify-otp", {
                email: email.trim(),
                otp: otp.trim(),
                purpose: "superadmin",
            });
            await ready();
            location.hash = "#/superadmin";
        } catch (err) {
            setError(err.message || "Invalid or expired OTP. Please check your email and try again.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", background: "#0b0f19", color: "#f8fafc", padding: "1.5rem" }}>
            <div style={{ width: "min(440px, 92%)", background: "#111827", border: "1px solid #1f2937", borderRadius: "12px", padding: "2.25rem", boxShadow: "0 25px 50px -12px rgba(0,0,0,0.5)" }}>
                <div style={{ textAlign: "center", marginBottom: "1.5rem" }}>
                    <div style={{ width: 52, height: 52, borderRadius: "12px", background: "linear-gradient(135deg, #4f46e5, #06b6d4)", display: "grid", placeItems: "center", margin: "0 auto 1rem" }}>
                        <span style={{ fontSize: "1.6rem" }}>🛡️</span>
                    </div>
                    <span style={{ fontSize: "0.75rem", fontWeight: 750, color: "#a5b4fc", letterSpacing: "0.1em", textTransform: "uppercase" }}>
                        RESTRICTED SECURITY ZONE
                    </span>
                    <h2 style={{ color: "#ffffff", fontSize: "1.6rem", margin: "0.35rem 0" }}>
                        Superadmin Portal
                    </h2>
                    <p style={{ color: "#9ca3af", fontSize: "0.88rem", margin: 0 }}>
                        Enter the designated superadmin email to access the administrative control center.
                    </p>
                </div>

                {error && (
                    <div style={{ background: "#7f1d1d", color: "#fecaca", padding: "0.75rem 1rem", borderRadius: "8px", fontSize: "0.85rem", marginBottom: "1rem", border: "1px solid #991b1b" }}>
                        {error}
                    </div>
                )}

                {msg && (
                    <div style={{ background: "#064e3b", color: "#a7f3d0", padding: "0.75rem 1rem", borderRadius: "8px", fontSize: "0.85rem", marginBottom: "1rem", border: "1px solid #047857" }}>
                        {msg}
                    </div>
                )}

                {!otpSent ? (
                    <form onSubmit={handleSendOtp} style={{ display: "grid", gap: "1rem" }}>
                        <label style={{ display: "block" }}>
                            <span style={{ fontSize: "0.85rem", color: "#d1d5db", fontWeight: 600, display: "block", marginBottom: "0.35rem" }}>
                                Superadmin Email Address
                            </span>
                            <input
                                type="email"
                                required
                                placeholder="Enter authorized email"
                                value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                style={{ width: "100%", padding: "0.65rem 0.85rem", background: "#1f2937", border: "1px solid #374151", color: "#fff", borderRadius: "8px" }}
                            />
                        </label>

                        <button
                            type="submit"
                            disabled={loading}
                            style={{ background: "#4f46e5", color: "#fff", border: "none", padding: "0.75rem", borderRadius: "8px", fontWeight: 600, cursor: "pointer", transition: "background 0.15s" }}
                        >
                            {loading ? "Authenticating..." : "Send Verification OTP →"}
                        </button>
                    </form>
                ) : (
                    <form onSubmit={handleVerifyOtp} style={{ display: "grid", gap: "1rem" }}>
                        <label style={{ display: "block" }}>
                            <span style={{ fontSize: "0.85rem", color: "#d1d5db", fontWeight: 600, display: "block", marginBottom: "0.35rem" }}>
                                6-Digit Email OTP
                            </span>
                            <input
                                type="text"
                                required
                                maxLength={6}
                                pattern="[0-9]{6}"
                                placeholder="• • • • • •"
                                value={otp}
                                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                                style={{ width: "100%", textAlign: "center", fontSize: "1.4rem", letterSpacing: "0.3em", padding: "0.6rem", background: "#1f2937", border: "1px solid #374151", color: "#fff", borderRadius: "8px", fontWeight: 700 }}
                                autoFocus
                            />
                        </label>

                        <button
                            type="submit"
                            disabled={loading || otp.length < 6}
                            style={{ background: "#4f46e5", color: "#fff", border: "none", padding: "0.75rem", borderRadius: "8px", fontWeight: 600, cursor: "pointer" }}
                        >
                            {loading ? "Verifying..." : "Unlock Superadmin Dashboard →"}
                        </button>

                        <div style={{ textAlign: "center" }}>
                            <button
                                type="button"
                                onClick={() => { setOtpSent(false); setOtp(""); }}
                                style={{ background: "none", border: "none", color: "#9ca3af", fontSize: "0.8rem", cursor: "pointer" }}
                            >
                                Change Email / Re-enter
                            </button>
                        </div>
                    </form>
                )}

                <div style={{ marginTop: "1.5rem", textAlign: "center", borderTop: "1px solid #1f2937", paddingTop: "1rem" }}>
                    <a
                        href="#/library"
                        onClick={(e) => {
                            if (onExit) {
                                e.preventDefault();
                                onExit();
                            }
                        }}
                        style={{ color: "#818cf8", fontSize: "0.85rem", textDecoration: "none" }}
                    >
                        ← Return to Company Workspace
                    </a>
                </div>
            </div>
        </div>
    );
}

export function SuperadminDashboard({ session, act, refresh }) {
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [search, setSearch] = useState("");
    const [statusMsg, setStatusMsg] = useState("");

    async function loadUsers() {
        setLoading(true);
        try {
            const data = await request("/office/superadmin/users");
            setUsers(data.users || []);
        } catch (err) {
            console.error("Failed to load superadmin users:", err);
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        loadUsers();
    }, []);

    async function handleRoleAction(userId, action, department = "") {
        try {
            await send("/office/superadmin/role", {
                user_id: userId,
                action,
                department,
            });
            setStatusMsg("Role updated successfully!");
            setTimeout(() => setStatusMsg(""), 3500);
            await loadUsers();
            await refresh();
        } catch (err) {
            alert(err.message || "Failed to update user role.");
        }
    }

    async function handleRemoveUser(user) {
        const name = user.name || `${user.first_name || ""} ${user.last_name || ""}`.trim() || user.email;
        const confirmed = window.confirm(
            `Are you sure you want to permanently remove employee "${name}" (${user.email})?\n\n` +
            `• Their account and active sessions will be deleted immediately.\n` +
            `• To regain access, this user will need to register again.`
        );
        if (!confirmed) return;

        try {
            const res = await send("/office/superadmin/role", {
                user_id: user.id,
                action: "remove_employee",
            });
            setStatusMsg(res.message || `Employee ${name} was permanently removed.`);
            setTimeout(() => setStatusMsg(""), 4500);
            await loadUsers();
            if (refresh) await refresh();
        } catch (err) {
            alert(err.message || "Failed to remove employee.");
        }
    }

    const filteredUsers = users.filter((u) => {
        const q = search.toLowerCase();
        return (
            (u.email || "").toLowerCase().includes(q) ||
            (u.first_name || "").toLowerCase().includes(q) ||
            (u.last_name || "").toLowerCase().includes(q) ||
            (u.department || "").toLowerCase().includes(q)
        );
    });

    const adminsCount = users.filter((u) => u.is_staff || u.is_superuser).length;
    const employeesCount = users.filter((u) => !u.is_staff && !u.is_superuser).length;

    return (
        <div style={{ maxWidth: 1040, margin: "0 auto", padding: "1.5rem 1rem" }}>
            {/* Top Bar Header */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem", marginBottom: "1.5rem" }}>
                <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                        <span style={{ fontSize: "1.4rem" }}>🛡️</span>
                        <h1 style={{ margin: 0, fontSize: "1.5rem" }}>Superadmin Control Center</h1>
                        <span className="badge badge-published-selected" style={{ fontSize: "0.72rem", background: "#4f46e5", color: "#fff" }}>
                            SUPERADMIN
                        </span>
                    </div>
                    <p style={{ margin: "0.25rem 0 0", color: "var(--fg-muted)", fontSize: "0.9rem" }}>
                        Logged in as <b>{session.email}</b>. Manage administrative permissions, user roles, and departments securely.
                    </p>
                </div>

                <div style={{ display: "flex", gap: "0.5rem" }}>
                    <button className="btn-secondary" onClick={loadUsers} title="Refresh User List">
                        <Icons.Sync size={14} /> Refresh
                    </button>
                    <a className="primary button" href="#/library" style={{ textDecoration: "none" }}>
                        View Office Library ↗
                    </a>
                </div>
            </div>

            {statusMsg && (
                <div className="ticket-success-banner" style={{ marginBottom: "1rem" }}>
                    <span>✓</span> {statusMsg}
                </div>
            )}

            {/* Quick Stats Grid */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
                <div className="panel" style={{ margin: 0, padding: "1.25rem" }}>
                    <small style={{ color: "var(--fg-subtle)", fontWeight: 700, textTransform: "uppercase", fontSize: "0.75rem" }}>
                        Total Users
                    </small>
                    <div style={{ fontSize: "1.8rem", fontWeight: 800, color: "var(--fg)", marginTop: "0.25rem" }}>
                        {users.length}
                    </div>
                    <small style={{ color: "var(--fg-muted)" }}>Registered accounts</small>
                </div>

                <div className="panel" style={{ margin: 0, padding: "1.25rem" }}>
                    <small style={{ color: "#4f46e5", fontWeight: 700, textTransform: "uppercase", fontSize: "0.75rem" }}>
                        Administrators
                    </small>
                    <div style={{ fontSize: "1.8rem", fontWeight: 800, color: "#4f46e5", marginTop: "0.25rem" }}>
                        {adminsCount}
                    </div>
                    <small style={{ color: "var(--fg-muted)" }}>With full management access</small>
                </div>

                <div className="panel" style={{ margin: 0, padding: "1.25rem" }}>
                    <small style={{ color: "#059669", fontWeight: 700, textTransform: "uppercase", fontSize: "0.75rem" }}>
                        Standard Employees
                    </small>
                    <div style={{ fontSize: "1.8rem", fontWeight: 800, color: "#059669", marginTop: "0.25rem" }}>
                        {employeesCount}
                    </div>
                    <small style={{ color: "var(--fg-muted)" }}>Library & ticket contributors</small>
                </div>
            </div>

            {/* Search Bar */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", gap: "1rem" }}>
                <h3 style={{ margin: 0 }}>All System Users ({filteredUsers.length})</h3>
                <div style={{ position: "relative", minWidth: 280 }}>
                    <input
                        type="search"
                        placeholder="Search by name, email, department..."
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        style={{ paddingLeft: "2rem", width: "100%" }}
                    />
                    <span style={{ position: "absolute", left: "0.7rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                        <Icons.Search size={14} />
                    </span>
                </div>
            </div>

            {/* Users Table */}
            <div className="items-table">
                {filteredUsers.map((u) => {
                    const isSuper = Boolean(u.is_superuser);
                    const isAdmin = u.is_staff || isSuper;
                    const name = u.name || `${u.first_name || ""} ${u.last_name || ""}`.trim() || u.email.split("@")[0];

                    return (
                        <div className="item-row" key={u.id} style={{ gridTemplateColumns: "1fr 140px 140px auto", padding: "0.85rem 1rem" }}>
                            {/* User Avatar & Info */}
                            <div className="item-main">
                                <div className="user-avatar" style={{ width: 40, height: 40, fontSize: "1rem", background: isSuper ? "linear-gradient(135deg, #4f46e5, #06b6d4)" : isAdmin ? "#4f46e5" : undefined, color: "#fff" }}>
                                    {(name || "U")[0].toUpperCase()}
                                </div>
                                <div>
                                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                        <b style={{ fontSize: "0.95rem" }}>{name}</b>
                                        <span style={{ fontSize: "0.72rem", color: "var(--fg-subtle)", fontFamily: "monospace", background: "var(--bg-subtle)", padding: "1px 5px", borderRadius: "4px", border: "1px solid var(--border)" }}>
                                            ID #{u.id}
                                        </span>
                                    </div>
                                    <small style={{ color: "var(--fg-muted)", display: "block" }}>
                                        {u.email} · Joined {new Date(u.date_joined).toLocaleDateString()}
                                    </small>
                                </div>
                            </div>

                            {/* Department Assignment */}
                            <div>
                                <select
                                    value={u.department || "General"}
                                    onChange={(e) => handleRoleAction(u.id, "set_department", e.target.value)}
                                    style={{ fontSize: "0.8rem", padding: "0.3rem 0.5rem", borderRadius: "6px" }}
                                    title="Assign Department"
                                >
                                    <option value="General">General</option>
                                    <option value="HR Department">HR Department</option>
                                    <option value="Management">Management</option>
                                    <option value="IT & Infrastructure">IT & Infra</option>
                                    <option value="Quality Assurance">Quality Assurance</option>
                                    <option value="Software Engineering">Engineering</option>
                                    <option value="Learning & Dev">Learning & Dev</option>
                                </select>
                            </div>

                            {/* Current Role Badge */}
                            <div>
                                {isSuper ? (
                                    <span className="badge badge-published-selected" style={{ background: "#4338ca", color: "#fff" }}>
                                        🛡️ Superadmin
                                    </span>
                                ) : isAdmin ? (
                                    <span className="badge badge-published-selected">
                                        Admin (Manager)
                                    </span>
                                ) : (
                                    <span className="badge badge-unpublished">
                                        Employee
                                    </span>
                                )}
                            </div>

                            {/* Action Buttons */}
                            <div style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
                                {isSuper ? (
                                    <small style={{ color: "var(--fg-subtle)", fontStyle: "italic", alignSelf: "center" }}>
                                        Primary Owner
                                    </small>
                                ) : (
                                    <>
                                        {isAdmin ? (
                                            <button
                                                type="button"
                                                className="btn-secondary btn-sm"
                                                style={{ color: "var(--danger)" }}
                                                onClick={() => handleRoleAction(u.id, "demote_employee")}
                                                title="Demote this admin to regular employee"
                                            >
                                                Demote
                                            </button>
                                        ) : (
                                            <button
                                                type="button"
                                                className="btn-secondary btn-sm"
                                                style={{ color: "var(--primary)" }}
                                                onClick={() => handleRoleAction(u.id, "promote_admin")}
                                                title="Grant Administrator rights"
                                            >
                                                <Icons.UserPlus size={13} /> Make Admin
                                            </button>
                                        )}

                                        <button
                                            type="button"
                                            className="btn-secondary btn-sm"
                                            style={{
                                                color: "#ef4444",
                                                borderColor: "rgba(239, 68, 68, 0.35)",
                                                background: "rgba(239, 68, 68, 0.05)",
                                                display: "inline-flex",
                                                alignItems: "center",
                                                gap: "0.3rem"
                                            }}
                                            onClick={() => handleRemoveUser(u)}
                                            title="Permanently remove employee (they must register again)"
                                        >
                                            <Icons.Trash size={12} /> Remove Employee
                                        </button>
                                    </>
                                )}
                            </div>
                        </div>
                    );
                })}

                {!filteredUsers.length && (
                    <div className="empty" style={{ margin: "2rem" }}>
                        <h2>No Users Found</h2>
                        <p>{search ? "No users matched your search criteria." : "No registered users in the database."}</p>
                    </div>
                )}
            </div>
        </div>
    );
}

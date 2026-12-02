import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { request, send, kind, origin, formatSize } from "./api";
import { Sources } from "./Sources";
import { Viewer, SpreadsheetViewer, Pdf, TextViewer } from "./Viewer";
import { People, Support } from "./Personal";
import { SuperadminGate, SuperadminDashboard } from "./Superadmin";
import { StickyNoteWidget } from "./StickyNote";
import { Icons, FileIcon } from "./Icons";
import "./style.css";
import folderCoverArt from "./assets/card-folder-3d.jpg";
import pdfCoverArt from "./assets/card-pdf-3d.jpg";
import videoCoverArt from "./assets/card-video-3d.jpg";
import sheetCoverArt from "./assets/card-sheet-3d.jpg";
import docCoverArt from "./assets/card-doc-3d.jpg";

const readRoute = () => location.hash.slice(2).split("/");

function Brand({ onDark = false }) {
    return (
        <div className="brand" style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
            <Icons.BrandIcon size={30} />
            <div className="brand-text">
                <span className="brand-title" style={{ color: onDark ? "#ffffff" : undefined }}>Qx-Drive</span>
                <span className="brand-subtitle" style={{ color: onDark ? "#a5b4fc" : undefined }}>Qualitrix Office</span>
            </div>
        </div>
    );
}

function Login({ ready, act, onStartTour }) {
    const [reg, setReg] = useState(false);
    const [firstName, setFirstName] = useState("");
    const [lastName, setLastName] = useState("");
    const [email, setEmail] = useState("");
    const [otp, setOtp] = useState("");
    const [otpSent, setOtpSent] = useState(false);
    const [loading, setLoading] = useState(false);
    const [msg, setMsg] = useState("");
    const [err, setErr] = useState("");

    // Send OTP
    async function handleSendOtp(e) {
        if (e) e.preventDefault();
        if (!email.trim()) {
            setErr("Please enter your email address.");
            return;
        }
        setLoading(true);
        setErr("");
        setMsg("");
        try {
            await send("/office/auth/send-otp", {
                email: email.trim(),
                purpose: reg ? "register" : "login",
            });
            setOtpSent(true);
            setMsg(`Verification code sent to ${email.trim()}. Please check your email inbox.`);
        } catch (error) {
            const errStr = error.message || "";
            if (errStr.includes("No account found") || errStr.includes("not found")) {
                setErr("No account found with this email. Redirecting you to Registration...");
                setTimeout(() => {
                    setReg(true);
                    setErr("");
                    setOtpSent(false);
                }, 1500);
            } else if (errStr.includes("already registered")) {
                setErr("This email is already registered. Redirecting you to Sign In...");
                setTimeout(() => {
                    setReg(false);
                    setErr("");
                    setOtpSent(false);
                }, 1500);
            } else {
                setErr(errStr || "Failed to send verification code. Please try again.");
            }
        } finally {
            setLoading(false);
        }
    }

    // Verify OTP & Sign In / Register
    async function handleVerifyOtp(e) {
        if (e) e.preventDefault();
        if (!otp.trim()) {
            setErr("Please enter the 6-digit verification code.");
            return;
        }
        setLoading(true);
        setErr("");
        try {
            const res = await send("/office/auth/verify-otp", {
                email: email.trim(),
                otp: otp.trim(),
                purpose: reg ? "register" : "login",
                first_name: firstName.trim(),
                last_name: lastName.trim(),
            });
            if (res.is_new && onStartTour) {
                onStartTour();
            }
            await ready();
        } catch (error) {
            setErr(error.message || "Invalid or expired OTP. Please try again.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <main className="login">
            <div className="entrybrand">
                <Brand onDark />
                <div>
                    <small style={{ color: "#a5b4fc", fontWeight: 700, letterSpacing: "0.1em" }}>
                        QUALITRIX CLOUD WORKSPACE
                    </small>
                    <h1 style={{ color: "#fff", fontSize: "clamp(2.5rem, 5vw, 4rem)", margin: "0.5rem 0 1rem" }}>
                        Your company workspace.
                    </h1>
                    <p style={{ color: "#cbd5e1", fontSize: "1.1rem", maxWidth: 480 }}>
                        Access official corporate guides, training modules, Google Drive folders, and shared office resources.
                    </p>
                </div>
                <div style={{ display: "flex", gap: "1.5rem", color: "#94a3b8", fontSize: "0.85rem" }}>
                    <span>✓ Google Drive Connected</span>
                    <span>✓ Passwordless OTP Access</span>
                    <span>✓ Qualitrix Enterprise</span>
                </div>
            </div>

            <div style={{ display: "grid", placeItems: "center", padding: "2rem" }}>
                <div className="entryform">
                    <h2>{reg ? "Create Account" : "Sign In to Qx-Drive"}</h2>
                    <p>
                        {reg
                            ? "Register with your details. An OTP will be sent to verify your email."
                            : "Enter your corporate email to receive a secure login OTP code."}
                    </p>

                    {err && (
                        <div className="login-alert alert-error">
                            <span>⚠</span> <div>{err}</div>
                        </div>
                    )}

                    {msg && (
                        <div className="login-alert alert-success">
                            <span>✓</span>
                            <div>{msg}</div>
                        </div>
                    )}

                    {!otpSent ? (
                        <form onSubmit={handleSendOtp}>
                            {reg && (
                                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" }}>
                                    <label style={{ margin: 0 }}>
                                        First Name
                                        <input
                                            type="text"
                                            required
                                            placeholder="John"
                                            value={firstName}
                                            onChange={(e) => setFirstName(e.target.value)}
                                        />
                                    </label>
                                    <label style={{ margin: 0 }}>
                                        Last Name
                                        <input
                                            type="text"
                                            required
                                            placeholder="Doe"
                                            value={lastName}
                                            onChange={(e) => setLastName(e.target.value)}
                                        />
                                    </label>
                                </div>
                            )}

                            <label>
                                Email address
                                <input
                                    autoComplete="email"
                                    type="email"
                                    required
                                    placeholder="you@qualitrix.com"
                                    value={email}
                                    onChange={(e) => setEmail(e.target.value)}
                                />
                            </label>

                            <button className="primary" style={{ marginTop: "0.75rem", width: "100%" }} disabled={loading}>
                                {loading ? "Sending Code..." : reg ? "Verify Email / Send OTP →" : "Send Verification OTP →"}
                            </button>
                        </form>
                    ) : (
                        <form onSubmit={handleVerifyOtp}>
                            <div style={{ marginBottom: "1rem", background: "var(--bg-subtle)", padding: "0.75rem", borderRadius: "var(--radius)", border: "1px solid var(--border)" }}>
                                <small style={{ color: "var(--fg-muted)", display: "block" }}>Email Address</small>
                                <b style={{ fontSize: "0.95rem" }}>{email}</b>
                                <button
                                    type="button"
                                    onClick={() => { setOtpSent(false); setOtp(""); setMsg(""); }}
                                    style={{ float: "right", fontSize: "0.75rem", background: "none", border: "none", color: "var(--primary)", cursor: "pointer", padding: 0 }}
                                >
                                    Change
                                </button>
                            </div>

                            <label>
                                Enter 6-Digit OTP Code
                                <input
                                    type="text"
                                    required
                                    maxLength={6}
                                    pattern="[0-9]{6}"
                                    placeholder="• • • • • •"
                                    value={otp}
                                    onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                                    style={{ textAlign: "center", fontSize: "1.3rem", letterSpacing: "0.3em", fontWeight: 700 }}
                                    autoFocus
                                />
                            </label>

                            <button className="primary" style={{ marginTop: "0.75rem", width: "100%" }} disabled={loading || otp.length < 6}>
                                {loading ? "Verifying..." : reg ? "Complete Registration & Sign In →" : "Verify & Sign In →"}
                            </button>

                            <div style={{ textAlign: "center", marginTop: "0.75rem" }}>
                                <button
                                    type="button"
                                    className="btn-link"
                                    style={{ fontSize: "0.82rem", background: "none", border: "none", color: "var(--primary)", cursor: "pointer" }}
                                    onClick={handleSendOtp}
                                    disabled={loading}
                                >
                                    Didn't receive code? Resend OTP
                                </button>
                            </div>
                        </form>
                    )}

                    <div style={{ borderTop: "1px solid var(--border)", marginTop: "1.25rem", paddingTop: "1rem", textAlign: "center" }}>
                        <button
                            type="button"
                            className="btn-secondary"
                            style={{ width: "100%" }}
                            onClick={() => {
                                setReg(!reg);
                                setOtpSent(false);
                                setOtp("");
                                setErr("");
                                setMsg("");
                            }}
                        >
                            {reg ? "Already have an account? Sign In" : "Need an account? Register Now"}
                        </button>
                    </div>
                </div>
            </div>
        </main>
    );
}

function Tour({ admin, end }) {
    const [n, set] = useState(0);
    const steps = admin
        ? [
            [
                "1. Connect Google Drive",
                "Connect your official Google account to immediately load all your Drive files and folders into Qx-Drive.",
            ],
            [
                "2. Make Available to Everyone",
                "Click 'Make All Available to Everyone' with one click, or choose specific files to share with your employees.",
            ],
            [
                "3. Team Collaboration",
                "Your team members can sign in with their own email and password to instantly access all shared material.",
            ],
        ]
        : [
            [
                "Welcome to Qx-Drive",
                "Browse all company resources, training videos, and course materials your manager has made available to you.",
            ],
            [
                "In-Portal File Viewer",
                "Open documents, stream video recordings, and preview PDFs directly in your browser without leaving the page.",
            ],
            [
                "Personal Sticky Notes",
                "Use the Sticky Note widget in the top right to jot down quick notes and reminders that auto-save.",
            ],
        ];

    return (
        <div className="modal-overlay">
            <section className="modal-content" style={{ maxWidth: 520 }} role="dialog" aria-modal="true">
                <small style={{ color: "var(--primary)", fontWeight: 700, letterSpacing: "0.08em" }}>
                    WELCOME TOUR · STEP {n + 1} OF 3
                </small>
                <h2>{steps[n][0]}</h2>
                <p style={{ fontSize: "1rem", lineHeight: 1.6 }}>{steps[n][1]}</p>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "1.25rem" }}>
                    <button className="btn-secondary" onClick={end}>Skip tour</button>
                    <button className="primary" onClick={() => (n === 2 ? end() : set(n + 1))}>
                        {n === 2 ? "Get Started" : "Next Step →"}
                    </button>
                </div>
            </section>
        </div>
    );
}

function QuickLookModal({ item, onClose }) {
    if (!item) return null;
    const k = kind(item);
    const downloadUrl = `${origin}/office/resources/${item.id}/content`;
    const openUrl = `#/item/${item.id}`;
    const [bytes, setBytes] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    const isInteractive = k === "Spreadsheet" || k === "PDF" || k === "Text";
    const isDocOrPdf = k === "PDF" || item.mime === "application/pdf" || (item.mime && item.mime.startsWith("application/vnd.google-apps.document"));
    const isVideo = k === "Recording" || k === "Video";
    const isAudio = k === "Audio";
    const isImage = k === "Image" || ["image/png", "image/jpeg", "image/webp", "image/gif", "image/svg+xml"].includes(item.mime);

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError(null);
        setBytes(null);

        if (isInteractive) {
            const endpoint = isDocOrPdf ? `/office/resources/${item.id}/pdf` : `/office/resources/${item.id}/content`;
            request(endpoint, { raw: true })
                .then(async (res) => {
                    if (!res.ok) throw new Error("Could not load preview");
                    const data = new Uint8Array(await res.arrayBuffer());
                    if (active) {
                        setBytes(data);
                        setLoading(false);
                    }
                })
                .catch((err) => {
                    if (active) {
                        console.error("QuickLook preview error:", err);
                        setError(err.message || "Failed to load interactive preview");
                        setLoading(false);
                    }
                });
        } else {
            setLoading(false);
        }

        return () => {
            active = false;
        };
    }, [item.id, k, isDocOrPdf, isInteractive]);

    return (
        <div className="modal-overlay quicklook-overlay" onClick={onClose}>
            <div
                className="modal-content quicklook-modal"
                style={isInteractive ? { maxWidth: "1150px", width: "95vw", height: "88vh" } : undefined}
                onClick={(e) => e.stopPropagation()}
            >
                <div className="quicklook-header">
                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", minWidth: 0 }}>
                        <FileIcon item={item} size={28} />
                        <div style={{ minWidth: 0 }}>
                            <h2 style={{ fontSize: "1.05rem", margin: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                {item.name}
                            </h2>
                            <small style={{ color: "var(--fg-muted)" }}>
                                {k} · {formatSize(item.size)} {item.company ? "· Available to All Employees" : "· Assigned"}
                            </small>
                        </div>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                        <a className="primary button btn-sm" href={openUrl} onClick={onClose}>
                            Open Full Viewer ↗
                        </a>
                        <a className="btn-secondary btn-sm" href={downloadUrl} download>
                            <Icons.Download size={14} /> Download
                        </a>
                        <button className="modal-close-btn" onClick={onClose} aria-label="Close Quick Look">
                            <Icons.X size={18} />
                        </button>
                    </div>
                </div>

                <div
                    className={"quicklook-stage" + (isInteractive ? " quicklook-stage-interactive" : "")}
                    style={isInteractive ? { padding: 0, background: "#ffffff", alignItems: "stretch", justifyContent: "stretch", overflow: "hidden" } : undefined}
                >
                    {loading ? (
                        <div style={{ display: "grid", placeItems: "center", height: "100%", width: "100%", minHeight: 380, color: "var(--fg-muted)" }}>
                            <div style={{ textAlign: "center" }}>
                                <Icons.Sync size={32} spinning />
                                <p style={{ marginTop: "1rem", fontWeight: 600, color: "var(--fg)" }}>Loading {k.toLowerCase()} data...</p>
                            </div>
                        </div>
                    ) : error ? (
                        <div className="quicklook-fallback">
                            <FileIcon item={item} size={64} />
                            <h3>Preview Failed</h3>
                            <p>{error}</p>
                            <div style={{ display: "flex", gap: "0.75rem", justifyContent: "center" }}>
                                <a className="primary button" href={openUrl} onClick={onClose}>
                                    Open in Full Viewer ↗
                                </a>
                                <a className="btn-secondary" href={downloadUrl} download>
                                    <Icons.Download size={14} /> Download
                                </a>
                            </div>
                        </div>
                    ) : k === "Spreadsheet" && bytes ? (
                        <SpreadsheetViewer bytes={bytes} filename={item.name} />
                    ) : isDocOrPdf && bytes ? (
                        <Pdf bytes={bytes} />
                    ) : k === "Text" && bytes ? (
                        <TextViewer text={new TextDecoder().decode(bytes.slice(0, 500000))} filename={item.name} />
                    ) : isImage ? (
                        <div className="quicklook-thumb-wrap">
                            <img
                                src={downloadUrl}
                                alt={item.name}
                                className="quicklook-img"
                                onError={(e) => {
                                    e.currentTarget.style.display = "none";
                                }}
                            />
                        </div>
                    ) : isVideo ? (
                        <div className="quicklook-media-wrap" style={{ width: "100%", textAlign: "center", padding: "1rem" }}>
                            <video
                                src={`${origin}/office/resources/${item.id}/media`}
                                controls
                                autoPlay
                                style={{ width: "100%", maxHeight: "65vh", borderRadius: "8px" }}
                            />
                        </div>
                    ) : isAudio ? (
                        <div className="quicklook-media-wrap" style={{ textAlign: "center", padding: "2rem" }}>
                            <FileIcon item={item} size={64} />
                            <h3 style={{ margin: "1rem 0", color: "#fff" }}>{item.name}</h3>
                            <audio
                                src={`${origin}/office/resources/${item.id}/media`}
                                controls
                                autoPlay
                                style={{ width: "100%", maxWidth: "480px" }}
                            />
                        </div>
                    ) : (
                        <div className="quicklook-fallback">
                            <FileIcon item={item} size={64} />
                            <h3>{item.name}</h3>
                            <p>Direct preview is not supported for this file format. You can download or view details in full viewer.</p>
                            <div style={{ display: "flex", gap: "0.75rem", justifyContent: "center" }}>
                                <a className="primary button" href={openUrl} onClick={onClose}>
                                    Open in Full Viewer ↗
                                </a>
                                <a className="btn-secondary" href={downloadUrl} download>
                                    <Icons.Download size={14} /> Download
                                </a>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

function get3DCoverArt(item) {
    const k = kind(item);
    if (k === "Folder") return folderCoverArt;
    if (k === "PDF") return pdfCoverArt;
    if (k === "Recording" || k === "Audio" || k === "Video") return videoCoverArt;
    if (k === "Spreadsheet") return sheetCoverArt;
    if (k === "Document" || k === "Presentation") return docCoverArt;
    return docCoverArt;
}

function DocumentCardCover({ item, onQuickLook }) {
    const k = kind(item);
    const coverArt = get3DCoverArt(item);
    const isNew = !item.lastViewed;
    const targetUrl = "#/" + (item.folder ? "folder" : "item") + "/" + item.id;

    const renderCategoryIcon = () => {
        if (k === "Folder") return <Icons.Folder size={13} />;
        if (k === "PDF") return <Icons.FilePdf size={13} />;
        if (k === "Recording" || k === "Video") return <Icons.FileVideo size={13} />;
        if (k === "Audio") return <Icons.FileAudio size={13} />;
        if (k === "Spreadsheet") return <Icons.FileSpreadsheet size={13} />;
        if (k === "Image") return <Icons.FileImage size={13} />;
        return <Icons.File size={13} />;
    };

    return (
        <a href={targetUrl} className={"cover-3d cover-3d-link c-" + k.toLowerCase()} title={`Open ${item.name}`}>
            <img
                className="cover-3d-bg"
                src={coverArt}
                alt={item.name}
                loading="lazy"
            />
            <div className="cover-glass-overlay" />

            {/* Top glassmorphic pill and status matching Pic 1 reference */}
            <div className="cover-top-header">
                <div className="card-top-pill">
                    {renderCategoryIcon()}
                    <span>{k}</span>
                </div>
                {isNew ? (
                    <div className="card-top-status status-new">
                        <span className="dot-new pulse-dot" />
                        <span>New</span>
                    </div>
                ) : (
                    <div className="card-top-status status-viewed">
                        <Icons.Check size={11} />
                        <span>Viewed</span>
                    </div>
                )}
            </div>

            {/* Quick Look button for files */}
            {!item.folder && (
                <button
                    type="button"
                    className="card-quicklook-glass-btn"
                    title="Quick Look Preview"
                    onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        onQuickLook(item);
                    }}
                >
                    <Icons.Eye size={12} /> Quick Look
                </button>
            )}
        </a>
    );
}

function CompanyLibrary({ items, id, admin }) {
    const [query, setQ] = useState("");
    const [selectedType, setType] = useState("All");
    const [shareMsg, setShareMsg] = useState("");
    const [viewMode, setViewMode] = useState(() => localStorage.getItem("Qx_lib_view") || "grid");
    const [sortBy, setSortBy] = useState("recent");
    const [quickLookItem, setQuickLookItem] = useState(null);

    const folder = items.find((x) => x.id === Number(id));
    const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    const folderKeys = new Set(items.filter((x) => x.folder).map((x) => JSON.stringify(x.key)));

    const subset = items.filter((x) =>
        folder
            ? eq(x.parentKey, folder.key)
            : query || selectedType !== "All" || !folderKeys.has(JSON.stringify(x.parentKey))
    );

    const filtered = subset.filter((x) => {
        const matchesQuery = x.name.toLowerCase().includes(query.toLowerCase());
        const matchesType = selectedType === "All" || kind(x) === selectedType;
        return matchesQuery && matchesType;
    });

    const sorted = [...filtered].sort((a, b) => {
        if (a.folder !== b.folder && sortBy !== "size") return a.folder ? -1 : 1;
        if (sortBy === "name_asc") return a.name.localeCompare(b.name);
        if (sortBy === "name_desc") return b.name.localeCompare(a.name);
        if (sortBy === "size") return (b.size || 0) - (a.size || 0);
        return (b.id || 0) - (a.id || 0);
    });

    const formatTypes = ["All", "Folder", "Recording", "Document", "PDF", "Image", "Spreadsheet", "Audio"];

    const switchView = (mode) => {
        setViewMode(mode);
        localStorage.setItem("Qx_lib_view", mode);
    };

    return (
        <div style={{ maxWidth: 1240 }}>
            {folder && (
                <div style={{ marginBottom: "1rem" }}>
                    <a className="button btn-sm" href="#/library">
                        <Icons.ArrowLeft size={14} /> Back to Root
                    </a>
                </div>
            )}

            <div className="library-head">
                <div>
                    <small style={{ color: "var(--primary)", fontWeight: 700, letterSpacing: "0.08em" }}>
                        {folder ? "FOLDER" : "COMPANY DRIVE"}
                    </small>
                    <h1>{folder ? folder.name : "Company Files"}</h1>
                    <p>
                        {folder
                            ? "Files and training resources inside this folder."
                            : "Browse all office materials, documents, and course recordings made available to you."}
                    </p>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
                    <div style={{ position: "relative", minWidth: 260 }}>
                        <input
                            type="search"
                            aria-label="Search resources"
                            placeholder="Search company files..."
                            value={query}
                            onChange={(e) => setQ(e.target.value)}
                            style={{ paddingLeft: "2.1rem" }}
                        />
                        <span style={{ position: "absolute", left: "0.75rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                            <Icons.Search size={15} />
                        </span>
                    </div>

                    {admin && (
                        <a className="primary button" href="#/files">
                            <Icons.DriveBrand size={16} /> Manage Drive & Files →
                        </a>
                    )}
                </div>
            </div>

            {folder && (
                <div className="controls" style={{ background: "var(--box)", padding: "0.75rem 1rem", borderRadius: "var(--radius)", border: "1px solid var(--border)", marginBottom: "1.25rem" }}>
                    <a className="primary button btn-sm" href={origin + "/office/resources/" + folder.id + "/content"}>
                        <Icons.Download size={14} /> Download Folder ZIP
                    </a>
                    <button
                        className="btn-secondary btn-sm"
                        onClick={async () => {
                            try {
                                await navigator.clipboard.writeText(location.href);
                                setShareMsg("Folder link copied.");
                                setTimeout(() => setShareMsg(""), 3000);
                            } catch {
                                setShareMsg("Copy address from browser bar.");
                            }
                        }}
                    >
                        <Icons.Share size={14} /> Copy Link
                    </button>
                    {shareMsg && <small style={{ color: "var(--success)", fontWeight: 600 }}>{shareMsg}</small>}
                </div>
            )}

            {/* Filter pills, View toggles & Sort bar */}
            <div className="library-toolbar">
                <div className="filters">
                    {formatTypes
                        .filter((t) => t === "All" || items.some((x) => kind(x) === t))
                        .map((t) => {
                            const count = t === "All" ? subset.length : subset.filter((x) => kind(x) === t).length;
                            return (
                                <button key={t} aria-pressed={t === selectedType} onClick={() => setType(t)}>
                                    {t} <span className="filter-count">({count})</span>
                                </button>
                            );
                        })}
                </div>

                <div className="library-actions-bar">
                    <div className="sort-wrapper">
                        <label htmlFor="sort-select">Sort:</label>
                        <select
                            id="sort-select"
                            value={sortBy}
                            onChange={(e) => setSortBy(e.target.value)}
                            className="select-sort"
                        >
                            <option value="recent">Recently Added</option>
                            <option value="name_asc">Name (A → Z)</option>
                            <option value="name_desc">Name (Z → A)</option>
                            <option value="size">File Size (Largest)</option>
                        </select>
                    </div>

                    <div className="view-mode-toggle" role="group" aria-label="View mode">
                        <button
                            type="button"
                            className={`toggle-btn ${viewMode === "grid" ? "active" : ""}`}
                            onClick={() => switchView("grid")}
                            title="Grid view"
                            aria-pressed={viewMode === "grid"}
                        >
                            <Icons.Grid size={15} />
                        </button>
                        <button
                            type="button"
                            className={`toggle-btn ${viewMode === "list" ? "active" : ""}`}
                            onClick={() => switchView("list")}
                            title="List view"
                            aria-pressed={viewMode === "list"}
                        >
                            <Icons.List size={15} />
                        </button>
                    </div>
                </div>
            </div>

            {/* Quick Look Modal */}
            {quickLookItem && (
                <QuickLookModal item={quickLookItem} onClose={() => setQuickLookItem(null)} />
            )}

            {/* Cards Grid */}
            {viewMode === "grid" && sorted.length > 0 && (
                <div className="grid">
                    {sorted.map((x) => {
                        const k = kind(x);
                        return (
                            <div className={"card " + (x.lastViewed ? "seen" : "")} key={x.id}>
                                <DocumentCardCover item={x} onQuickLook={setQuickLookItem} />
                                <div className="cardbody">
                                    <a href={"#/" + (x.folder ? "folder" : "item") + "/" + x.id} className="card-title-link">
                                        <h3 title={x.name}>{x.name}</h3>
                                    </a>

                                    <div className="card-meta-chips">
                                        <span className={`audience-chip ${x.company ? "all" : "assigned"}`}>
                                            {x.company ? <Icons.Globe size={11} /> : <Icons.People size={11} />}
                                            <span>{x.company ? "All Employees" : "Assigned"}</span>
                                        </span>
                                        <span className="card-size-label">
                                            {x.folder ? "Folder" : formatSize(x.size)}
                                        </span>
                                    </div>

                                    <div className="card-actions-row">
                                        {!x.folder && (
                                            <button
                                                type="button"
                                                className="btn-secondary btn-sm card-btn-preview"
                                                title="Quick Look Preview"
                                                onClick={() => setQuickLookItem(x)}
                                            >
                                                <Icons.Eye size={12} /> Preview
                                            </button>
                                        )}
                                        <a
                                            className="card-btn-open"
                                            href={"#/" + (x.folder ? "folder" : "item") + "/" + x.id}
                                        >
                                            Open ↗
                                        </a>
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}

            {/* List View */}
            {viewMode === "list" && sorted.length > 0 && (
                <div className="list-view-table">
                    <div className="list-view-head">
                        <span style={{ width: 44 }}></span>
                        <span style={{ flex: 1 }}>Name</span>
                        <span style={{ width: 110 }}>Format</span>
                        <span style={{ width: 90 }}>Size</span>
                        <span style={{ width: 120 }}>Availability</span>
                        <span style={{ width: 170, textAlign: "right" }}>Actions</span>
                    </div>
                    {sorted.map((x) => {
                        const k = kind(x);
                        return (
                            <div className="list-view-row" key={x.id}>
                                <div className="list-thumb-col">
                                    {x.thumbnail ? (
                                        <img
                                            src={x.thumbnail}
                                            alt=""
                                            className="list-mini-thumb"
                                            onError={(e) => {
                                                e.currentTarget.style.display = "none";
                                                if (e.currentTarget.nextElementSibling) e.currentTarget.nextElementSibling.style.display = "inline-flex";
                                            }}
                                        />
                                    ) : null}
                                    <span style={{ display: x.thumbnail ? "none" : "inline-flex" }}>
                                        <FileIcon item={x} size={22} />
                                    </span>
                                </div>
                                <div className="list-name-col">
                                    <a href={"#/" + (x.folder ? "folder" : "item") + "/" + x.id} className="list-link">
                                        {x.name}
                                    </a>
                                    {x.lastViewed && (
                                        <span className="badge-viewed">
                                            <Icons.Check size={11} /> Viewed
                                        </span>
                                    )}
                                </div>
                                <div className="list-col-format">
                                    <span className={"format-badge tag-" + k.toLowerCase()}>{k}</span>
                                </div>
                                <div className="list-col-size">
                                    {x.folder ? "—" : formatSize(x.size)}
                                </div>
                                <div className="list-col-audience">
                                    <span className="audience-tag">{x.company ? "All Employees" : "Assigned"}</span>
                                </div>
                                <div className="list-actions-col">
                                    {!x.folder && (
                                        <button
                                            type="button"
                                            className="btn-secondary btn-sm"
                                            title="Quick Look Preview"
                                            onClick={() => setQuickLookItem(x)}
                                        >
                                            <Icons.Eye size={12} /> Preview
                                        </button>
                                    )}
                                    <a
                                        className="primary button btn-sm"
                                        href={"#/" + (x.folder ? "folder" : "item") + "/" + x.id}
                                    >
                                        Open ↗
                                    </a>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}

            {/* Empty State */}
            {!sorted.length && (
                <div className="empty">
                    <div className="empty-icon-wrap">
                        {query ? <Icons.Search size={32} /> : <Icons.Sparkles size={32} />}
                    </div>
                    <h2>
                        {query
                            ? "No matching files or folders"
                            : admin
                                ? "No Files Made Available Yet"
                                : "No files available yet"}
                    </h2>
                    <p>
                        {query
                            ? "Try searching for a different keyword or format."
                            : admin
                                ? "Your Google Drive is connected, but files haven't been made available to employees yet. Go to Drive & Files and click 'Make All Available to Everyone'."
                                : "Your manager hasn't published any files or folders yet. Check back soon!"}
                    </p>
                    {admin && !query && (
                        <a className="primary button" href="#/files">
                            <Icons.Globe size={16} /> Open Drive & Files to Make Available →
                        </a>
                    )}
                </div>
            )}
        </div>
    );
}

let titleFlashTimer = null;

function notifyUser({ title, text, link }) {
    // 1. Standard browser system desktop notification (native system notification from browser)
    if ("Notification" in window) {
        if (Notification.permission === "granted") {
            try {
                const notif = new Notification(title, {
                    body: text,
                    icon: "/static/portal/favicon.png",
                    tag: "qx-office-bulletin",
                });
                notif.onclick = () => {
                    window.focus();
                    if (link) location.hash = link;
                    notif.close();
                };
            } catch (err) {
                console.warn("Browser notification error:", err);
            }
        } else if (Notification.permission === "default") {
            Notification.requestPermission();
        }
    }

    // 2. Document title indicator for background tabs
    if (document.hidden) {
        if (titleFlashTimer) clearInterval(titleFlashTimer);
        const originalTitle = "Qx-Drive · Qualitrix Office Portal";
        let count = 0;
        titleFlashTimer = setInterval(() => {
            document.title = count % 2 === 0 ? "🔔 Updates Available - Qx-Drive" : originalTitle;
            count++;
            if (count > 6 || !document.hidden) {
                clearInterval(titleFlashTimer);
                titleFlashTimer = null;
                document.title = originalTitle;
            }
        }, 1000);
    }
}

function App() {
    const [session, setSession] = useState(null),
        [items, setItems] = useState([]),
        [desk, setDesk] = useState({ notes: [], tasks: [] }),
        [activity, setActivity] = useState({ notices: [], tickets: [] }),
        [directory, setDir] = useState({ accounts: [], users: [], reviews: [] }),
        [route, setRoute] = useState(readRoute),
        [error, setError] = useState(""),
        [tour, setTour] = useState(false),
        [showSticky, setShowSticky] = useState(false),
        [theme, setTheme] = useState(localStorage.getItem("office-theme") || "light"),
        [toast, setToast] = useState(null),
        [showNotices, setShowNotices] = useState(false),
        [loaded, setLoaded] = useState(false);

    const [page = "library", id] = route,
        admin = session?.role === "admin",
        back = useRef("#/library"),
        prevNoticeIdsRef = useRef(null),
        noticesRef = useRef(null);

    async function act(fn) {
        try {
            setError("");
            await fn();
        } catch (e) {
            setError(e.message);
        }
    }

    async function ready() {
        const s = await request("/office/session");
        setSession(s);
        if (!location.hash && s.role !== "guest") {
            location.hash = s.role === "admin" ? "/files" : "/library";
        }
        // Tour only shows automatically on first registration/login when guide is false:
        setTour(s.role !== "guest" && !s.guide);
        return s;
    }

    async function refresh() {
        const [lib, tools, updates, people] = await Promise.all([
            request("/office/library").catch(() => ({ items: [] })),
            request("/api/desk").catch(() => ({ tasks: [], notes: [] })),
            request("/office/activity").catch(() => ({ notices: [] })),
            admin ? request("/office/directory").catch(() => null) : null,
        ]);

        // Official notifications for recipient:
        // Only trigger alerts for bulletins explicitly created for this user (never for sender/admin)
        if (prevNoticeIdsRef.current !== null) {
            const newNotices = (updates.notices || []).filter(
                (n) => !n.seen && !prevNoticeIdsRef.current.has(n.id)
            );
            if (newNotices.length > 0) {
                const notifData = newNotices.length === 1
                    ? {
                        title: "Qx-Drive Notification",
                        text: newNotices[0].text,
                        link: newNotices[0].resource_id ? `#/item/${newNotices[0].resource_id}` : null,
                    }
                    : {
                        title: "Qx-Drive Updates",
                        text: `${newNotices.length} new updates in your company workspace.`,
                        link: null,
                    };
                notifyUser(notifData);
                setToast({
                    id: Date.now(),
                    ...notifData,
                });
            }
        }
        prevNoticeIdsRef.current = new Set((updates.notices || []).map((n) => n.id));

        setItems(lib.items);
        setDesk(tools);
        setActivity(updates);
        if (people) setDir(people);
        setLoaded(true);
    }

    useEffect(() => {
        if (!toast) return;
        const timer = setTimeout(() => setToast(null), 6000);
        return () => clearTimeout(timer);
    }, [toast]);

    useEffect(() => {
        if (!showNotices) return;
        function handleClickOutside(e) {
            if (noticesRef.current && !noticesRef.current.contains(e.target)) {
                setShowNotices(false);
            }
        }
        document.addEventListener("mousedown", handleClickOutside);
        document.addEventListener("touchstart", handleClickOutside);
        return () => {
            document.removeEventListener("mousedown", handleClickOutside);
            document.removeEventListener("touchstart", handleClickOutside);
        };
    }, [showNotices]);

    useEffect(() => {
        act(ready);
        const fn = () => setRoute(readRoute());
        window.addEventListener("hashchange", fn);
        return () => window.removeEventListener("hashchange", fn);
    }, []);

    useEffect(() => {
        document.documentElement.dataset.theme = theme;
        localStorage.setItem("office-theme", theme);
    }, [theme]);

    useEffect(() => {
        if (session && session.role !== "guest") {
            // Request standard browser desktop notification permission
            if ("Notification" in window && Notification.permission === "default") {
                Notification.requestPermission();
            }
            refresh().catch(() => { });

            // Real-time WebSocket connection (replaces 2.5s HTTP polling)
            let socket = null;
            let reconnectTimer = null;
            let closedByUser = false;

            let wsRefreshDebounce = null;
            function debouncedRefresh() {
                if (wsRefreshDebounce) clearTimeout(wsRefreshDebounce);
                wsRefreshDebounce = setTimeout(() => {
                    refresh().catch(() => { });
                }, 350);
            }

            function connectWebSocket() {
                if (closedByUser) return;
                const proto = location.protocol === "https:" ? "wss:" : "ws:";
                const wsUrl = `${proto}//${location.host}/ws/office`;

                try {
                    socket = new WebSocket(wsUrl);
                } catch (e) {
                    console.warn("[Qx-Drive WS] WebSocket creation error:", e);
                    return;
                }

                socket.onopen = () => {
                    console.log("[Qx-Drive WS] Connected to realtime update stream");
                };

                socket.onmessage = (event) => {
                    try {
                        const data = JSON.parse(event.data);
                        console.log("[Qx-Drive WS] Realtime event:", data);
                        if (
                            data.type === "refresh" ||
                            data.event === "library_updated" ||
                            data.event === "tickets_updated" ||
                            data.event === "notice_created" ||
                            data.event === "roles_updated"
                        ) {
                            debouncedRefresh();
                        }
                    } catch (err) {
                        console.debug("[Qx-Drive WS] Non-JSON payload:", event.data);
                    }
                };

                socket.onerror = (err) => {
                    console.warn("[Qx-Drive WS] Connection error:", err);
                };

                socket.onclose = () => {
                    if (closedByUser) return;
                    console.log("[Qx-Drive WS] Disconnected. Reconnecting in 3s...");
                    reconnectTimer = setTimeout(connectWebSocket, 3000);
                };
            }

            connectWebSocket();

            // Passive window focus listener (syncs if user returns from another tab)
            const handleFocus = () => refresh().catch(() => { });
            window.addEventListener("focus", handleFocus);

            return () => {
                closedByUser = true;
                if (wsRefreshDebounce) clearTimeout(wsRefreshDebounce);
                if (reconnectTimer) clearTimeout(reconnectTimer);
                if (socket) socket.close();
                window.removeEventListener("focus", handleFocus);
            };
        }
    }, [session?.role, session?.email]);

    useEffect(() => {
        if (!id || !session || session.role === "guest") return;
        if (page === "folder") {
            send("/office/resources/" + id + "/view")
                .then(refresh)
                .catch((e) => setError(e.message));
        }
    }, [page, id, session?.email]);

    const current = items.find((x) => x.id === Number(id));
    const section = page || (admin ? "files" : "library");
    if (["library", "folder"].includes(section)) {
        back.current = location.hash || "#/library";
    }

    const endTour = () =>
        act(async () => {
            await send("/api/guide");
            setTour(false);
        });

    const msg = error && (
        <div role="alert" className="alert">
            <span>{error}</span>
            <button aria-label="Dismiss error" onClick={() => setError("")}>×</button>
        </div>
    );

    if (!session) {
        return (
            <div style={{ display: "grid", placeItems: "center", minHeight: "100vh" }}>
                <div style={{ textAlign: "center" }}>
                    <Icons.Logo size={48} />
                    <p style={{ marginTop: "1rem" }}>Connecting to Qx-Drive Office...</p>
                </div>
            </div>
        );
    }

    if (page === "superadmin" || route[0] === "superadmin") {
        if (session.is_superadmin) {
            return (
                <SuperadminDashboard
                    session={session}
                    act={act}
                    refresh={refresh}
                    onExit={() => {
                        location.hash = "#/library";
                        setRoute(["library"]);
                    }}
                />
            );
        }
        return (
            <SuperadminGate
                ready={ready}
                act={act}
                onExit={() => {
                    location.hash = "#/library";
                    setRoute(["library"]);
                }}
            />
        );
    }

    if (session.role === "guest") {
        return (
            <>
                {msg}
                <Login ready={ready} act={act} onStartTour={() => setTour(true)} />
            </>
        );
    }

    const userInitial = (session.email || "U")[0].toUpperCase();
    const unreadCount = (activity.notices || []).filter((n) => !n.seen).length;
    const pendingTickets = (activity.tickets || []).filter((t) => !t.closed).length;

    const markNoticesRead = async () => {
        await send("/office/read");
        setActivity((prev) => ({
            ...prev,
            notices: (prev.notices || []).map((n) => ({ ...n, seen: true })),
        }));
    };

    return (
        <>
            {msg}
            {tour && <Tour admin={admin} end={endTour} />}

            {/* Live Real-time Toast Banner */}
            {toast && (
                <div
                    className="live-toast-banner"
                    onClick={() => {
                        if (toast.link) location.hash = toast.link;
                        setToast(null);
                    }}
                >
                    <div className="live-toast-icon">🔔</div>
                    <div className="live-toast-body">
                        <b>{toast.title}</b>
                        <p>{toast.text}</p>
                    </div>
                    <button
                        className="live-toast-close"
                        onClick={(e) => {
                            e.stopPropagation();
                            setToast(null);
                        }}
                    >
                        ×
                    </button>
                </div>
            )}

            {/* Floating Sticky Note Widget matching user reference */}
            <StickyNoteWidget
                notes={desk.notes}
                onRefresh={refresh}
                isOpen={showSticky}
                onClose={() => setShowSticky(false)}
            />

            {page === "item" && current ? (
                <Viewer key={id} item={current} back={back.current} refresh={refresh} act={act} />
            ) : (
                <div className="layout">
                    {/* Modern Clean Sidebar */}
                    <aside>
                        <Brand />

                        <div className="nav-section-title">Navigation</div>
                        {session.is_superadmin && (
                            <a
                                className={section === "superadmin" ? "active" : ""}
                                href="#/superadmin"
                                style={{ color: "var(--primary)", fontWeight: 700 }}
                            >
                                <span style={{ fontSize: "16px", display: "inline-block", verticalAlign: "middle" }}>🛡️</span>
                                <span>Superadmin Portal</span>
                            </a>
                        )}
                        {admin ? (
                            <>
                                <a className={section === "files" || section === "sources" || section === "tools" ? "active" : ""} href="#/files">
                                    <Icons.DriveBrand size={18} />
                                    <span>Drive & Files</span>
                                </a>
                                <a className={section === "library" ? "active" : ""} href="#/library">
                                    <Icons.Library size={18} />
                                    <span>Company View</span>
                                </a>
                                <a className={section === "tickets" || section === "support" ? "active" : ""} href="#/tickets">
                                    <Icons.Review size={18} />
                                    <span>Review Inbox & Tickets</span>
                                    {pendingTickets > 0 && (
                                        <span className="nav-badge">{pendingTickets}</span>
                                    )}
                                </a>
                                <a className={section === "team" || section === "people" ? "active" : ""} href="#/team">
                                    <Icons.People size={18} />
                                    <span>Team Directory</span>
                                </a>
                            </>
                        ) : (
                            <>
                                <a className={section === "library" ? "active" : ""} href="#/library">
                                    <Icons.FolderOpen size={18} />
                                    <span>Company Files</span>
                                </a>
                                <a className={section === "tickets" || section === "support" ? "active" : ""} href="#/tickets">
                                    <Icons.Support size={18} />
                                    <span>Submit Data & Tickets</span>
                                    {pendingTickets > 0 && (
                                        <span className="nav-badge" style={{ background: "var(--primary)" }}>{pendingTickets}</span>
                                    )}
                                </a>
                            </>
                        )}

                        {/* Footer User Profile (Tour button permanently removed!) */}
                        <div className="asidefoot">
                            <div className="user-badge">
                                <div className="user-avatar">{userInitial}</div>
                                <div className="user-details">
                                    <span className="user-email" title={session.email}>{session.email}</span>
                                    <span className="user-role">{admin ? "Administrator" : "Employee"}</span>
                                </div>
                            </div>

                            <button
                                onClick={() => setShowSticky(!showSticky)}
                                title="Toggle Sticky Note Widget"
                                style={{ justifyContent: "flex-start", background: showSticky ? "var(--primary-light)" : undefined, color: showSticky ? "var(--primary)" : undefined }}
                            >
                                <Icons.Notes size={16} />
                                <span>{showSticky ? "Hide Sticky Note" : "Sticky Note"}</span>
                            </button>

                            <button
                                onClick={() => setTheme(theme === "light" ? "dark" : "light")}
                                title="Toggle Theme"
                                style={{ justifyContent: "flex-start" }}
                            >
                                {theme === "light" ? <Icons.Moon size={16} /> : <Icons.Sun size={16} />}
                                <span>{theme === "light" ? "Dark Theme" : "Light Theme"}</span>
                            </button>

                            <button
                                onClick={() =>
                                    act(async () => {
                                        await send("/office/auth/logout");
                                        setItems([]);
                                        setDir({ accounts: [], users: [], reviews: [] });
                                        setDesk({ tasks: [], notes: [] });
                                        setActivity({ tickets: [], notices: [] });
                                        setLoaded(false);
                                        history.replaceState(null, "", location.pathname);
                                        setRoute(readRoute());
                                        await ready();
                                    })
                                }
                                style={{ justifyContent: "flex-start", color: "var(--danger)" }}
                            >
                                <Icons.LogOut size={16} />
                                <span>Sign Out</span>
                            </button>
                        </div>
                    </aside>

                    {/* Main Workspace */}
                    <div className="workspace">
                        <header className="top">
                            <div className="top-breadcrumb">
                                <span>Qx-Drive</span>
                                <Icons.ChevronRight size={14} style={{ color: "var(--fg-subtle)" }} />
                                <b>
                                    {section === "superadmin"
                                        ? "Superadmin Control Center"
                                        : admin
                                            ? section === "team"
                                                ? "Team Directory"
                                                : section === "tickets" || section === "support"
                                                    ? "Review Inbox & Tickets"
                                                    : section === "library"
                                                        ? "Company View"
                                                        : "Drive & Files"
                                            : section === "tickets" || section === "support"
                                                ? "Submit Data & Tickets"
                                                : "Company Files"}
                                </b>
                            </div>

                            <div className="top-actions">
                                <div style={{ position: "relative" }} ref={noticesRef}>
                                    <button
                                        className="btn-secondary btn-sm"
                                        onClick={() => setShowNotices(!showNotices)}
                                        title="Notifications"
                                        style={{ position: "relative", padding: "0.4rem 0.65rem" }}
                                    >
                                        <Icons.Bell size={16} />
                                        {unreadCount > 0 && (
                                            <span className="notification-badge">
                                                {unreadCount > 9 ? "9+" : unreadCount}
                                            </span>
                                        )}
                                    </button>

                                    {showNotices && (
                                        <div className="notices-dropdown">
                                            <div className="notices-header">
                                                <b>Notifications ({activity.notices?.length || 0})</b>
                                                {unreadCount > 0 && (
                                                    <button
                                                        type="button"
                                                        className="btn-secondary btn-sm"
                                                        onClick={markNoticesRead}
                                                        style={{ fontSize: "0.75rem", padding: "0.2rem 0.5rem" }}
                                                    >
                                                        Mark all read
                                                    </button>
                                                )}
                                            </div>
                                            <div className="notices-list">
                                                {(activity.notices || []).length === 0 ? (
                                                    <p style={{ padding: "1.5rem", textAlign: "center", color: "var(--fg-subtle)", fontSize: "0.85rem", margin: 0 }}>
                                                        No notifications yet
                                                    </p>
                                                ) : (
                                                    activity.notices.slice(0, 15).map((n) => (
                                                        <div
                                                            key={n.id}
                                                            className={`notice-item ${n.seen ? "seen" : "unseen"}`}
                                                            onClick={() => {
                                                                if (n.resource_id) location.hash = `#/item/${n.resource_id}`;
                                                                setShowNotices(false);
                                                            }}
                                                        >
                                                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                                                                <span style={{ fontSize: "0.85rem", fontWeight: n.seen ? 400 : 600 }}>{n.text}</span>
                                                                <small style={{ color: "var(--fg-subtle)", fontSize: "0.72rem" }}>
                                                                    {new Date(n.created).toLocaleDateString([], { month: "short", day: "numeric" })}
                                                                </small>
                                                            </div>
                                                        </div>
                                                    ))
                                                )}
                                            </div>
                                        </div>
                                    )}
                                </div>

                                <button
                                    className="btn-secondary btn-sm"
                                    onClick={() => setShowSticky(!showSticky)}
                                    title="Open Sticky Note"
                                >
                                    <Icons.Notes size={15} />
                                    <span>Sticky Note</span>
                                </button>

                                <button
                                    className="btn-secondary btn-sm"
                                    onClick={() => setTheme(theme === "light" ? "dark" : "light")}
                                    title="Switch color theme"
                                >
                                    {theme === "light" ? <Icons.Moon size={15} /> : <Icons.Sun size={15} />}
                                </button>
                            </div>
                        </header>

                        {/* Top Greeting Message for All Users */}
                        <div className="workspace-hero-banner">
                            <div style={{ display: "flex", alignItems: "center", gap: "0.85rem" }}>
                                <div className="hero-avatar">
                                    {userInitial}
                                </div>
                                <div>
                                    <h2 className="hero-greeting">
                                        Hi {session.first_name || (session.name ? session.name.split(" ")[0] : session.email?.split("@")[0])}!
                                    </h2>
                                    <p className="hero-subtext">
                                        Qx-Drive for Qualitrix — Your centralized, secure corporate workspace and office library.
                                    </p>
                                </div>
                            </div>
                        </div>

                        <main className="content">
                            {section === "superadmin" ? (
                                session.is_superadmin ? (
                                    <SuperadminDashboard session={session} act={act} refresh={refresh} />
                                ) : (
                                    <SuperadminGate ready={ready} act={act} />
                                )
                            ) : (section === "files" || section === "sources" || section === "tools" || page === "tools") && admin ? (
                                <Sources directory={directory} act={act} refresh={refresh} />
                            ) : (section === "team" || section === "people") && admin ? (
                                <People directory={directory} act={act} session={session} refresh={refresh} />
                            ) : section === "tickets" || section === "support" ? (
                                <Support
                                    activity={activity}
                                    admin={admin}
                                    act={act}
                                    refresh={refresh}
                                    directory={directory}
                                />
                            ) : (
                                <CompanyLibrary items={items} id={id} admin={admin} />
                            )}
                        </main>
                    </div>
                </div>
            )}
        </>
    );
}

class ErrorBoundary extends React.Component {
    constructor(props) {
        super(props);
        this.state = { hasError: false, error: null };
    }
    static getDerivedStateFromError(error) {
        return { hasError: true, error };
    }
    componentDidCatch(error, errorInfo) {
        console.error("ErrorBoundary caught:", error, errorInfo);
    }
    render() {
        if (this.state.hasError) {
            return (
                <div style={{ padding: "3rem", textAlign: "center", maxWidth: 540, margin: "4rem auto", background: "#111827", color: "#f9fafb", border: "1px solid #374151", borderRadius: "12px", boxShadow: "0 20px 25px -5px rgba(0,0,0,0.5)" }}>
                    <div style={{ fontSize: "2.5rem", marginBottom: "1rem" }}>⚠️</div>
                    <h2 style={{ color: "#fff", margin: "0 0 0.5rem" }}>Something went wrong</h2>
                    <p style={{ color: "#9ca3af", margin: "0.5rem 0 1.5rem", fontSize: "0.95rem" }}>{this.state.error?.message || "An unexpected error occurred while rendering the page."}</p>
                    <button
                        className="primary button"
                        style={{ background: "#4f46e5", color: "#fff", border: "none", padding: "0.75rem 1.5rem", borderRadius: "8px", fontWeight: 700, cursor: "pointer" }}
                        onClick={() => { window.location.hash = "#/library"; window.location.reload(); }}
                    >
                        Reload Application
                    </button>
                </div>
            );
        }
        return this.props.children;
    }
}

createRoot(document.getElementById("root")).render(
    <ErrorBoundary>
        <App />
    </ErrorBoundary>
);

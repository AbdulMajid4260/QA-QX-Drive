import React, { useState, useEffect } from "react";
import { request, send, origin, formatSize } from "./api";
import { Icons, FileIcon } from "./Icons";

export function Personal({
    page,
    desk,
    act,
    refresh,
    admin,
    directory,
    items,
}) {
    const [text, setText] = useState(""),
        [due, setDue] = useState(""),
        [users, setUsers] = useState([]),
        [assigneeSearch, setAssigneeSearch] = useState(""),
        [edit, setEdit] = useState(null),
        [material, setMaterial] = useState("");
    const note = page === "notes",
        assign = page === "assign";

    const filteredAssignees = (directory.users || []).filter((u) =>
        u.email.toLowerCase().includes(assigneeSearch.toLowerCase())
    );

    async function submit() {
        const data = note
            ? { text }
            : { title: text, due: due ? new Date(due).toISOString() : "" };
        if (edit) data.version = edit.version;
        await send(
            assign
                ? "/office/assign"
                : "/api/" +
                      (note ? "notes" : "tasks") +
                      (edit ? "/" + edit.id : ""),
            assign
                ? {
                      ...data,
                      users,
                      ...(material ? { material: Number(material) } : {}),
                  }
                : data
        );
        setText("");
        setDue("");
        setEdit(null);
        await refresh();
    }

    return (
        <div style={{ maxWidth: 860 }}>
            <div style={{ marginBottom: "1.5rem" }}>
                <small style={{ color: "var(--primary)", fontWeight: 700, letterSpacing: "0.08em" }}>
                    {assign ? "ADMINISTRATION" : "PERSONAL PRODUCTIVITY"}
                </small>
                <h1>
                    {note ? "Sticky Notes" : assign ? "Assign Team Tasks" : "My Planner"}
                </h1>
                <p>
                    {note
                        ? "A private scratchpad for your quick thoughts and reference notes."
                        : assign
                          ? "Assign a task or training activity to selected team members, optionally linking course material."
                          : "Track your personal to-do list and check off activities as you finish."}
                </p>
            </div>

            <form
                className="panel"
                onSubmit={(e) => {
                    e.preventDefault();
                    act(submit);
                }}
            >
                <label>
                    {note ? "Note Content" : "Task Title"}
                    <textarea
                        required
                        maxLength={note ? 5000 : 240}
                        placeholder={note ? "Write your note here..." : "What needs to be done?"}
                        value={text}
                        onChange={(e) => setText(e.target.value)}
                    />
                </label>

                {!note && (
                    <label>
                        Due Date and Time (Optional)
                        <input
                            type="datetime-local"
                            value={due}
                            onChange={(e) => setDue(e.target.value)}
                            style={{ maxWidth: 300 }}
                        />
                    </label>
                )}

                {assign && (
                    <label>
                        Linked Course Material (Optional)
                        <select
                            value={material}
                            onChange={(e) => setMaterial(e.target.value)}
                        >
                            <option value="">No linked material</option>
                            {items.map((x) => (
                                <option key={x.id} value={x.id}>
                                    {x.name} ({x.folder ? "Folder" : "Resource"})
                                </option>
                            ))}
                        </select>
                    </label>
                )}

                {assign && admin && (
                    <div style={{ margin: "1rem 0" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
                            <label style={{ margin: 0 }}>Select Assignees ({users.length} selected)</label>
                            <div style={{ display: "flex", gap: "0.5rem" }}>
                                <button
                                    type="button"
                                    className="btn-secondary btn-sm"
                                    style={{ padding: "0.2rem 0.6rem", fontSize: "0.78rem" }}
                                    onClick={() => {
                                        const ids = filteredAssignees.map((u) => u.id);
                                        setUsers(Array.from(new Set([...users, ...ids])));
                                    }}
                                >
                                    Select All Filtered
                                </button>
                                <button
                                    type="button"
                                    className="btn-secondary btn-sm"
                                    style={{ padding: "0.2rem 0.6rem", fontSize: "0.78rem" }}
                                    onClick={() => {
                                        const ids = new Set(filteredAssignees.map((u) => u.id));
                                        setUsers(users.filter((id) => !ids.has(id)));
                                    }}
                                >
                                    Clear
                                </button>
                            </div>
                        </div>

                        <div style={{ position: "relative", marginBottom: "0.5rem" }}>
                            <input
                                type="search"
                                placeholder="Search employees by email..."
                                value={assigneeSearch}
                                onChange={(e) => setAssigneeSearch(e.target.value)}
                                style={{ padding: "0.4rem 0.75rem 0.4rem 2rem", fontSize: "0.82rem" }}
                            />
                            <span style={{ position: "absolute", left: "0.65rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                                <Icons.Search size={13} />
                            </span>
                        </div>

                        <div className="user-checklist" style={{ maxHeight: 180 }}>
                            {filteredAssignees.length === 0 && (
                                <small style={{ padding: "0.5rem", display: "block" }}>
                                    {directory.users.length === 0 ? "No registered employees yet." : "No employees match your search."}
                                </small>
                            )}
                            {filteredAssignees.map((u) => (
                                <label key={u.id}>
                                    <input
                                        type="checkbox"
                                        checked={users.includes(u.id)}
                                        onChange={(e) =>
                                            setUsers(
                                                e.target.checked
                                                    ? [...users, u.id]
                                                    : users.filter((i) => i !== u.id)
                                            )
                                        }
                                    />
                                    <span>{u.email}</span>
                                </label>
                            ))}
                        </div>
                    </div>
                )}

                <button className="primary" style={{ marginTop: "0.5rem" }}>
                    {assign ? (
                        <>
                            <Icons.Assign size={16} /> Assign Task
                        </>
                    ) : edit ? (
                        "Save Changes"
                    ) : note ? (
                        <>
                            <Icons.Notes size={16} /> Save Note
                        </>
                    ) : (
                        <>
                            <Icons.Tasks size={16} /> Add Task
                        </>
                    )}
                </button>
            </form>

            {assign && directory.assigned?.length > 0 && (
                <div style={{ marginTop: "2rem" }}>
                    <h3>Assigned Tasks Log</h3>
                    {directory.assigned.map((t, i) => (
                        <div className="row" key={i}>
                            <div>
                                <b>{t.title}</b>
                                <small style={{ display: "block" }}>Assigned to {t.user__email}</small>
                            </div>
                            <span className={`badge ${t.completed ? "badge-published-all" : "badge-unpublished"}`}>
                                {t.completed ? "Completed" : "In Progress"}
                            </span>
                        </div>
                    ))}
                </div>
            )}

            {!assign && (
                <div style={{ display: "grid", gap: "0.6rem" }}>
                    {(note ? desk.notes : desk.tasks).map((n) => (
                        <article className="row" key={n.id}>
                            {!note && (
                                <input
                                    type="checkbox"
                                    aria-label={"Complete " + n.title}
                                    checked={n.completed}
                                    onChange={() =>
                                        act(async () => {
                                            await send("/api/tasks/" + n.id, {
                                                action: "toggle",
                                                version: n.version,
                                            });
                                            await refresh();
                                        })
                                    }
                                />
                            )}
                            <div style={{ flex: 1, minWidth: 0 }}>
                                <b style={{ textDecoration: !note && n.completed ? "line-through" : "none", color: !note && n.completed ? "var(--fg-muted)" : "var(--fg)" }}>
                                    {n.text || n.title}
                                </b>
                                {n.due && (
                                    <small style={{ display: "block" }}>
                                        Due: {new Date(n.due).toLocaleString()}
                                    </small>
                                )}
                            </div>
                            {n.material_id && items.some((x) => x.id === n.material_id) && (
                                <a
                                    className="btn-secondary btn-sm"
                                    href={
                                        "#/" +
                                        (items.find((x) => x.id === n.material_id).folder ? "folder" : "item") +
                                        "/" +
                                        n.material_id
                                    }
                                >
                                    Course Material ↗
                                </a>
                            )}
                            {note && (
                                <button
                                    className="btn-secondary btn-sm"
                                    onClick={() => {
                                        setText(n.text);
                                        setEdit(n);
                                    }}
                                >
                                    Edit
                                </button>
                            )}
                            {!n.assigned_by_id && (
                                <button
                                    className="btn-secondary btn-sm"
                                    style={{ color: "var(--danger)" }}
                                    onClick={() =>
                                        act(async () => {
                                            await send(
                                                "/api/" + (note ? "notes" : "tasks") + "/" + n.id,
                                                { action: "delete", version: n.version }
                                            );
                                            await refresh();
                                        })
                                    }
                                >
                                    <Icons.Trash size={14} />
                                </button>
                            )}
                        </article>
                    ))}

                    {!(note ? desk.notes : desk.tasks).length && (
                        <div className="empty">
                            <div className="empty-icon-wrap">
                                {note ? <Icons.Notes size={30} /> : <Icons.Tasks size={30} />}
                            </div>
                            <h2>{note ? "No Sticky Notes" : "No Tasks Planned"}</h2>
                            <p>{note ? "Keep quick personal reminders or meeting takeaways." : "Add to-dos and check them off when finished."}</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}

export function Support({ activity, admin, act, refresh, directory = { users: [] } }) {
    // Employee ticket creation state
    const [category, setCategory] = useState("data"); // "data" | "issue"
    const [title, setTitle] = useState("");
    const [description, setDescription] = useState("");
    const [selectedFile, setSelectedFile] = useState(null);
    const [submitting, setSubmitting] = useState(false);
    const [notice, setNotice] = useState("");

    // Admin review filter & search
    const [adminFilter, setAdminFilter] = useState("pending"); // "pending" | "data" | "issue" | "all"
    const [searchQuery, setSearchQuery] = useState("");

    // Admin action state
    const [replies, setReplies] = useState({});
    const [targetTicket, setTargetTicket] = useState(null); // ticket being shared to particular users
    const [selectedUsers, setSelectedUsers] = useState([]);
    const [userSearch, setUserSearch] = useState("");

    const allTickets = activity?.tickets || [];
    const pendingCount = allTickets.filter((t) => !t.closed).length;
    const dataCount = allTickets.filter((t) => t.category === "data").length;
    const issueCount = allTickets.filter((t) => t.category === "issue").length;

    // Filter tickets based on admin filter and search query
    const displayedTickets = allTickets.filter((t) => {
        if (admin) {
            if (adminFilter === "pending" && t.closed) return false;
            if (adminFilter === "data" && t.category !== "data") return false;
            if (adminFilter === "issue" && t.category !== "issue") return false;
        }
        if (searchQuery.trim()) {
            const q = searchQuery.toLowerCase();
            const matchUser = (t.user__email || "").toLowerCase().includes(q);
            const matchTitle = (t.title || "").toLowerCase().includes(q);
            const matchDesc = (t.question || "").toLowerCase().includes(q);
            const matchFile = (t.attachment_name || "").toLowerCase().includes(q);
            return matchUser || matchTitle || matchDesc || matchFile;
        }
        return true;
    });

    // Employee submit ticket
    async function handleSubmit(e) {
        e.preventDefault();
        if (category === "data" && !selectedFile) {
            alert("Please select a data file to submit for administrator review.");
            return;
        }
        setSubmitting(true);
        setNotice("");
        try {
            const formData = new FormData();
            formData.append("category", category);
            formData.append("title", title || (selectedFile ? selectedFile.name : (description.slice(0, 40) || "Ticket")));
            formData.append("question", description);
            if (selectedFile) {
                formData.append("file", selectedFile);
            }
            await request("/office/tickets", { form: formData });
            setTitle("");
            setDescription("");
            setSelectedFile(null);
            setNotice(
                category === "data"
                    ? "Data contribution submitted! Your administrator will review it to publish or store it in Drive."
                    : "Issue ticket raised successfully! Your administrator has been notified and will investigate."
            );
            await refresh();
        } catch (err) {
            alert(err.message || "Failed to submit ticket.");
        } finally {
            setSubmitting(false);
        }
    }

    // Admin perform action
    async function executeAction(ticketId, action, recipients = [], customReply = "") {
        act(async () => {
            const reply = customReply !== undefined ? customReply : (replies[ticketId] || "");
            await send(`/office/tickets/${ticketId}/action`, {
                action,
                recipients,
                reply,
            });
            setTargetTicket(null);
            setSelectedUsers([]);
            setReplies((prev) => {
                const next = { ...prev };
                delete next[ticketId];
                return next;
            });
            await refresh();
        });
    }

    // Modal user selection helpers
    const allUsers = directory?.users || [];
    const filteredUsers = allUsers.filter((u) =>
        u.email.toLowerCase().includes(userSearch.toLowerCase())
    );

    const toggleUser = (userId) => {
        setSelectedUsers((prev) =>
            prev.includes(userId) ? prev.filter((id) => id !== userId) : [...prev, userId]
        );
    };

    const getStatusInfo = (t) => {
        const st = t.status || (t.closed ? "resolved" : "pending");
        switch (st) {
            case "published_all":
                return { label: "Published Company-Wide", cls: "badge-status-published" };
            case "published_users":
                return { label: "Shared with Selected Team", cls: "badge-status-shared" };
            case "saved_drive":
                return { label: "Stored in Google Drive", cls: "badge-status-drive" };
            case "draft":
                return { label: "Saved as Draft", cls: "badge-status-draft" };
            case "resolved":
                return { label: "Issue Resolved", cls: "badge-status-resolved" };
            case "rejected":
                return { label: "Declined", cls: "badge-status-rejected" };
            case "pending":
            default:
                return { label: "Pending Review", cls: "badge-status-pending" };
        }
    };

    return (
        <div style={{ maxWidth: 960, margin: "0 auto" }}>
            {/* Header */}
            <div style={{ marginBottom: "1.5rem" }}>
                <small style={{ color: "var(--primary)", fontWeight: 700, letterSpacing: "0.08em" }}>
                    {admin ? "ADMINISTRATIVE WORKFLOW" : "COLLABORATION & SUPPORT"}
                </small>
                <h1 style={{ margin: "0.25rem 0 0.5rem" }}>
                    {admin ? "Ticket & Data Review Inbox" : "Submit Data & Support Tickets"}
                </h1>
                <p style={{ color: "var(--fg-muted)", fontSize: "0.95rem" }}>
                    {admin
                        ? "Review employee-contributed data files and reported issues. Publish to everyone, assign to specific users, store into Google Drive, or save as draft."
                        : "Have valuable office data to share or encountering a technical issue? Submit a ticket below for immediate manager review."}
                </p>
            </div>

            {notice && (
                <div className="ticket-success-banner">
                    <span>✓</span>
                    <div style={{ flex: 1 }}>{notice}</div>
                    <button type="button" onClick={() => setNotice("")} className="banner-close">×</button>
                </div>
            )}

            {/* Employee: Ticket Submission Form */}
            {!admin && (
                <div className="panel ticket-form-card" style={{ marginBottom: "2rem" }}>
                    <div className="ticket-type-tabs">
                        <button
                            type="button"
                            className={`ticket-type-btn ${category === "data" ? "active" : ""}`}
                            onClick={() => setCategory("data")}
                        >
                            <Icons.Upload size={16} />
                            <span>Contribute Data / Share File</span>
                        </button>
                        <button
                            type="button"
                            className={`ticket-type-btn ${category === "issue" ? "active" : ""}`}
                            onClick={() => setCategory("issue")}
                        >
                            <Icons.Support size={16} />
                            <span>Report an Issue / Bug</span>
                        </button>
                    </div>

                    <form onSubmit={handleSubmit} style={{ marginTop: "1.25rem" }}>
                        <div style={{ display: "grid", gap: "1rem" }}>
                            <label>
                                <span style={{ fontWeight: 600, fontSize: "0.9rem" }}>
                                    {category === "data" ? "Document / Resource Title" : "Issue Summary"}
                                </span>
                                <input
                                    type="text"
                                    required
                                    placeholder={
                                        category === "data"
                                            ? "e.g. Q4 Sales Forecast, Onboarding Checklist, Team Syllabus..."
                                            : "e.g. Cannot open spreadsheet preview, login error on Firefox..."
                                    }
                                    value={title}
                                    onChange={(e) => setTitle(e.target.value)}
                                    maxLength={255}
                                />
                            </label>

                            <label>
                                <span style={{ fontWeight: 600, fontSize: "0.9rem" }}>
                                    {category === "data"
                                        ? "Description & Instructions for Admin"
                                        : "Detailed Description of the Issue"}
                                </span>
                                <textarea
                                    required
                                    rows={3}
                                    placeholder={
                                        category === "data"
                                            ? "Provide context about this file: why should it be added, target audience, or relevant notes..."
                                            : "Explain what happened, steps to reproduce, or what you expected to see..."
                                    }
                                    value={description}
                                    onChange={(e) => setDescription(e.target.value)}
                                    maxLength={4000}
                                />
                            </label>

                            {/* File Upload Dropzone */}
                            <div>
                                <span style={{ fontWeight: 600, fontSize: "0.9rem", display: "block", marginBottom: "0.35rem" }}>
                                    {category === "data" ? "Attach Data File (Required)" : "Attach Screenshot or Log (Optional)"}
                                </span>
                                <div className="ticket-dropzone">
                                    <input
                                        type="file"
                                        id="ticket-file-input"
                                        style={{ display: "none" }}
                                        onChange={(e) => {
                                            if (e.target.files && e.target.files[0]) {
                                                setSelectedFile(e.target.files[0]);
                                            }
                                        }}
                                    />
                                    {selectedFile ? (
                                        <div className="selected-file-row">
                                            <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                                                <Icons.File size={24} color="var(--primary)" />
                                                <div>
                                                    <b style={{ fontSize: "0.9rem" }}>{selectedFile.name}</b>
                                                    <span style={{ fontSize: "0.75rem", color: "var(--fg-subtle)", display: "block" }}>
                                                        {formatSize(selectedFile.size)}
                                                    </span>
                                                </div>
                                            </div>
                                            <button
                                                type="button"
                                                className="btn-secondary btn-sm"
                                                onClick={() => setSelectedFile(null)}
                                                style={{ color: "var(--danger)" }}
                                            >
                                                <Icons.X size={14} /> Remove
                                            </button>
                                        </div>
                                    ) : (
                                        <label htmlFor="ticket-file-input" className="dropzone-label">
                                            <Icons.Upload size={28} color="var(--primary)" />
                                            <div>
                                                <b>Click to browse file</b> or drag and drop
                                                <small style={{ display: "block", color: "var(--fg-subtle)", marginTop: "2px" }}>
                                                    PDF, Excel, Word, CSV, ZIP, Images (up to 64MB)
                                                </small>
                                            </div>
                                        </label>
                                    )}
                                </div>
                            </div>

                            <div style={{ display: "flex", justifyContent: "flex-end", marginTop: "0.5rem" }}>
                                <button type="submit" className="primary" disabled={submitting}>
                                    {submitting ? (
                                        <>Submitting Ticket...</>
                                    ) : category === "data" ? (
                                        <>
                                            <Icons.Upload size={16} /> Submit Data to Admin
                                        </>
                                    ) : (
                                        <>
                                            <Icons.Support size={16} /> Submit Issue Ticket
                                        </>
                                    )}
                                </button>
                            </div>
                        </div>
                    </form>
                </div>
            )}

            {/* Admin: Filter Tabs & Search Bar */}
            {admin && (
                <div style={{ marginBottom: "1.25rem", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem" }}>
                        <div className="ticket-filter-tabs">
                            <button
                                type="button"
                                className={`filter-tab ${adminFilter === "pending" ? "active" : ""}`}
                                onClick={() => setAdminFilter("pending")}
                            >
                                Pending Review ({pendingCount})
                            </button>
                            <button
                                type="button"
                                className={`filter-tab ${adminFilter === "data" ? "active" : ""}`}
                                onClick={() => setAdminFilter("data")}
                            >
                                Data Contributions ({dataCount})
                            </button>
                            <button
                                type="button"
                                className={`filter-tab ${adminFilter === "issue" ? "active" : ""}`}
                                onClick={() => setAdminFilter("issue")}
                            >
                                Issue Reports ({issueCount})
                            </button>
                            <button
                                type="button"
                                className={`filter-tab ${adminFilter === "all" ? "active" : ""}`}
                                onClick={() => setAdminFilter("all")}
                            >
                                All Tickets ({allTickets.length})
                            </button>
                        </div>

                        <div style={{ position: "relative", minWidth: 260 }}>
                            <input
                                type="search"
                                placeholder="Search tickets, files, or users..."
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                                style={{ paddingLeft: "2rem" }}
                            />
                            <span style={{ position: "absolute", left: "0.7rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                                <Icons.Search size={14} />
                            </span>
                        </div>
                    </div>
                </div>
            )}

            {/* Ticket List Heading */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", margin: "1rem 0 0.75rem" }}>
                <h3 style={{ margin: 0, fontSize: "1.1rem" }}>
                    {admin ? `Tickets (${displayedTickets.length})` : `My Tickets (${displayedTickets.length})`}
                </h3>
            </div>

            {/* Tickets Cards List */}
            <div style={{ display: "grid", gap: "1rem" }}>
                {displayedTickets.map((t) => {
                    const st = getStatusInfo(t);
                    const isData = t.category === "data";
                    const hasAttachment = Boolean(t.attachment_name);
                    const downloadUrl = `${origin}/office/tickets/${t.id}/attachment`;

                    return (
                        <article className="panel ticket-card" key={t.id}>
                            {/* Card Top: Submitter & Status */}
                            <div className="ticket-card-header">
                                <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
                                    <span className={`ticket-category-tag ${isData ? "tag-data" : "tag-issue"}`}>
                                        {isData ? "📁 Data Contribution" : "🐛 Issue Report"}
                                    </span>
                                    <span style={{ fontSize: "0.82rem", color: "var(--fg-muted)" }}>
                                        #{t.id} · From <b>{t.user__email}</b> · {new Date(t.created).toLocaleDateString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                                    </span>
                                </div>
                                <span className={`badge ${st.cls}`}>{st.label}</span>
                            </div>

                            {/* Title & Message */}
                            <h3 style={{ fontSize: "1.15rem", margin: "0.5rem 0 0.35rem", color: "var(--fg)" }}>
                                {t.title || (isData ? "Data Contribution" : "Support Request")}
                            </h3>
                            <p style={{ margin: "0.25rem 0 0.75rem", color: "var(--fg-muted)", whiteSpace: "pre-wrap", lineHeight: 1.5 }}>
                                {t.question}
                            </p>

                            {/* Attached File Display */}
                            {hasAttachment && (
                                <div className="ticket-attachment-box">
                                    <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                                        <Icons.File size={22} color="var(--primary)" />
                                        <div>
                                            <b style={{ fontSize: "0.9rem", color: "var(--fg)" }}>{t.attachment_name}</b>
                                            <span style={{ fontSize: "0.76rem", color: "var(--fg-subtle)", display: "block" }}>
                                                {formatSize(t.attachment_size)}
                                            </span>
                                        </div>
                                    </div>
                                    <a
                                        href={downloadUrl}
                                        download={t.attachment_name}
                                        className="btn-secondary btn-sm"
                                        style={{ textDecoration: "none" }}
                                    >
                                        <Icons.Download size={14} /> Download Attachment
                                    </a>
                                </div>
                            )}

                            {/* Manager Response Banner if present */}
                            {t.reply && (
                                <div className="ticket-reply-callout">
                                    <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", marginBottom: "0.2rem" }}>
                                        <Icons.CheckCircle size={14} color="var(--primary)" />
                                        <small style={{ color: "var(--primary)", fontWeight: 700, letterSpacing: "0.05em" }}>
                                            MANAGER RESOLUTION / NOTE
                                        </small>
                                    </div>
                                    <p style={{ margin: 0, color: "var(--fg)", fontSize: "0.9rem" }}>{t.reply}</p>
                                </div>
                            )}

                            {/* Admin Action Bar (only if admin & ticket is pending/not closed) */}
                            {admin && !t.closed && (
                                <div className="ticket-admin-actions">
                                    <div style={{ marginBottom: "0.6rem" }}>
                                        <input
                                            type="text"
                                            placeholder="Optional note / reply to employee..."
                                            value={replies[t.id] || ""}
                                            onChange={(e) =>
                                                setReplies((prev) => ({ ...prev, [t.id]: e.target.value }))
                                            }
                                            style={{ fontSize: "0.85rem", padding: "0.45rem 0.75rem" }}
                                        />
                                    </div>

                                    {isData ? (
                                        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
                                            <button
                                                type="button"
                                                className="btn-primary-action"
                                                onClick={() => executeAction(t.id, "publish_all")}
                                                title="Upload to Google Drive and publish to all employees"
                                            >
                                                <Icons.Globe size={14} /> Publish for Everyone
                                            </button>

                                            <button
                                                type="button"
                                                className="btn-custom-action"
                                                onClick={() => {
                                                    setTargetTicket(t);
                                                    setSelectedUsers([]);
                                                    setUserSearch("");
                                                }}
                                                title="Upload to Google Drive and share only with selected employees"
                                            >
                                                <Icons.People size={14} /> Publish for Particular Users...
                                            </button>

                                            <button
                                                type="button"
                                                className="btn-drive-action"
                                                onClick={() => executeAction(t.id, "save_drive")}
                                                title="Save file directly into Admin Google Drive without publishing to library"
                                            >
                                                <Icons.DriveBrand size={14} /> Save to Google Drive
                                            </button>

                                            <button
                                                type="button"
                                                className="btn-draft-action"
                                                onClick={() => executeAction(t.id, "draft")}
                                                title="Store this file as a draft for future review"
                                            >
                                                <Icons.FileText size={14} /> Store as Draft
                                            </button>

                                            <button
                                                type="button"
                                                className="btn-reject-action"
                                                onClick={() => executeAction(t.id, "reject")}
                                                title="Decline this data submission"
                                            >
                                                <Icons.X size={14} /> Decline
                                            </button>
                                        </div>
                                    ) : (
                                        <div style={{ display: "flex", gap: "0.5rem" }}>
                                            <button
                                                type="button"
                                                className="btn-primary-action"
                                                onClick={() => executeAction(t.id, "resolve")}
                                                title="Mark issue as resolved and send response to employee"
                                            >
                                                <Icons.Check size={14} /> Mark Resolved & Reply
                                            </button>
                                            <button
                                                type="button"
                                                className="btn-reject-action"
                                                onClick={() => executeAction(t.id, "reject")}
                                                title="Close ticket without resolution"
                                            >
                                                <Icons.X size={14} /> Decline / Close
                                            </button>
                                        </div>
                                    )}
                                </div>
                            )}
                        </article>
                    );
                })}

                {!displayedTickets.length && (
                    <div className="empty" style={{ padding: "3rem 1.5rem" }}>
                        <div className="empty-icon-wrap">
                            <Icons.Support size={32} />
                        </div>
                        <h2>No Tickets Found</h2>
                        <p style={{ maxWidth: 420, margin: "0.5rem auto 0" }}>
                            {admin
                                ? searchQuery
                                    ? "No tickets matched your search criteria."
                                    : "All tickets in this category have been processed. Great job!"
                                : "You haven't submitted any data files or support requests yet. Use the form above to get started."}
                        </p>
                    </div>
                )}
            </div>

            {/* Modal: Publish for Particular Users */}
            {targetTicket && (
                <div className="modal-backdrop" onClick={() => setTargetTicket(null)}>
                    <div className="modal-dialog" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 560 }}>
                        <div className="modal-header">
                            <div>
                                <h3 style={{ margin: 0, fontSize: "1.15rem" }}>Share with Particular Users</h3>
                                <small style={{ color: "var(--fg-muted)" }}>
                                    Select which employees will be granted access to "{targetTicket.attachment_name || targetTicket.title}"
                                </small>
                            </div>
                            <button
                                type="button"
                                className="modal-close-btn"
                                onClick={() => setTargetTicket(null)}
                            >
                                ×
                            </button>
                        </div>

                        <div className="modal-body">
                            {/* User Search & Bulk select */}
                            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem" }}>
                                <div style={{ position: "relative", flex: 1 }}>
                                    <input
                                        type="search"
                                        placeholder="Search employees by email..."
                                        value={userSearch}
                                        onChange={(e) => setUserSearch(e.target.value)}
                                        style={{ paddingLeft: "2rem", width: "100%" }}
                                    />
                                    <span style={{ position: "absolute", left: "0.7rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                                        <Icons.Search size={14} />
                                    </span>
                                </div>
                                <button
                                    type="button"
                                    className="btn-secondary btn-sm"
                                    onClick={() => setSelectedUsers(filteredUsers.map((u) => u.id))}
                                >
                                    Select All
                                </button>
                                <button
                                    type="button"
                                    className="btn-secondary btn-sm"
                                    onClick={() => setSelectedUsers([])}
                                >
                                    Clear
                                </button>
                            </div>

                            {/* Users list */}
                            <div className="user-picker-list">
                                {filteredUsers.map((u) => {
                                    const checked = selectedUsers.includes(u.id);
                                    return (
                                        <label
                                            key={u.id}
                                            className={`user-picker-row ${checked ? "selected" : ""}`}
                                            onClick={() => toggleUser(u.id)}
                                        >
                                            <input
                                                type="checkbox"
                                                checked={checked}
                                                onChange={() => {}}
                                                style={{ pointerEvents: "none" }}
                                            />
                                            <div className="user-avatar" style={{ width: 28, height: 28, fontSize: "0.8rem" }}>
                                                {(u.email || "E")[0].toUpperCase()}
                                            </div>
                                            <div style={{ flex: 1 }}>
                                                <b style={{ fontSize: "0.88rem" }}>{u.email}</b>
                                                <span style={{ fontSize: "0.72rem", color: "var(--fg-subtle)", display: "block" }}>
                                                    ID #{u.id} {u.is_staff ? "· Admin" : "· Employee"}
                                                </span>
                                            </div>
                                        </label>
                                    );
                                })}

                                {!filteredUsers.length && (
                                    <div style={{ textAlign: "center", padding: "1.5rem", color: "var(--fg-muted)" }}>
                                        No employees matched your search.
                                    </div>
                                )}
                            </div>
                        </div>

                        <div className="modal-footer" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                            <span style={{ fontSize: "0.85rem", color: "var(--fg-muted)" }}>
                                {selectedUsers.length} employee{selectedUsers.length === 1 ? "" : "s"} selected
                            </span>
                            <div style={{ display: "flex", gap: "0.5rem" }}>
                                <button
                                    type="button"
                                    className="btn-secondary"
                                    onClick={() => setTargetTicket(null)}
                                >
                                    Cancel
                                </button>
                                <button
                                    type="button"
                                    className="primary"
                                    disabled={!selectedUsers.length}
                                    onClick={() =>
                                        executeAction(
                                            targetTicket.id,
                                            "publish_users",
                                            selectedUsers,
                                            replies[targetTicket.id] || "Approved and shared with selected users."
                                        )
                                    }
                                >
                                    <Icons.Check size={14} /> Confirm & Publish ({selectedUsers.length})
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

export function People({ directory, act, refresh, session }) {
    const [newAdminEmail, setNewAdminEmail] = useState("");
    const [searchQuery, setSearchQuery] = useState("");
    const [admins, setAdmins] = useState(directory.admins || []);

    useEffect(() => {
        if (directory.admins) setAdmins(directory.admins);
    }, [directory.admins]);

    const activeCount = directory.users.filter(
        (u) => Date.now() - new Date(u.workspace_profile__last_seen).getTime() < 300000
    ).length;

    const handleToggleAdmin = async (email, action) => {
        await act(async () => {
            const res = await send("/office/admins", { email, action });
            if (res.admins) setAdmins(res.admins);
            if (refresh) await refresh();
        });
    };

    const handleAddAdmin = async (e) => {
        e.preventDefault();
        if (!newAdminEmail.trim()) return;
        await handleToggleAdmin(newAdminEmail.trim().toLowerCase(), "add");
        setNewAdminEmail("");
    };

    const filteredUsers = directory.users.filter((u) =>
        u.email.toLowerCase().includes(searchQuery.toLowerCase())
    );

    return (
        <div style={{ maxWidth: 960 }}>
            <div style={{ marginBottom: "1.5rem" }}>
                <small style={{ color: "var(--primary)", fontWeight: 700, letterSpacing: "0.08em" }}>ADMINISTRATION</small>
                <h1>Team & Administrators</h1>
                <p>
                    {directory.users.length} registered accounts · {admins.length} administrators · {activeCount} active now
                </p>
            </div>

            {/* Administrators Management Card */}
            <div className="panel" style={{ marginBottom: "1.75rem" }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", marginBottom: "0.75rem" }}>
                    <div>
                        <h3 style={{ margin: 0 }}>Administrator Accounts</h3>
                        <small>Admins have full access to Google Drive sources, company publishing, and team settings.</small>
                    </div>
                </div>

                <form onSubmit={handleAddAdmin} style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", margin: "0.75rem 0 1rem" }}>
                    <input
                        type="email"
                        required
                        placeholder="Add new admin email (e.g. learning.dept@company.com)..."
                        value={newAdminEmail}
                        onChange={(e) => setNewAdminEmail(e.target.value)}
                        style={{ flex: 1, minWidth: 260 }}
                    />
                    <button className="primary">
                        <Icons.UserPlus size={16} /> Add as Admin
                    </button>
                </form>

                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginTop: "0.5rem" }}>
                    {admins.map((admEmail) => (
                        <div
                            key={admEmail}
                            style={{
                                display: "inline-flex",
                                alignItems: "center",
                                gap: "0.5rem",
                                background: "var(--primary-light)",
                                border: "1px solid var(--primary-border)",
                                padding: "0.35rem 0.75rem",
                                borderRadius: "99px",
                                fontSize: "0.85rem",
                                color: "var(--primary)",
                                fontWeight: 600,
                            }}
                        >
                            <Icons.Globe size={13} />
                            <span>{admEmail}</span>
                            {admins.length > 1 && (
                                <button
                                    type="button"
                                    onClick={() => {
                                        if (confirm(`Remove administrator privileges for ${admEmail}?`)) {
                                            handleToggleAdmin(admEmail, "remove");
                                        }
                                    }}
                                    style={{
                                        border: "none",
                                        background: "transparent",
                                        color: "var(--danger)",
                                        padding: 0,
                                        marginLeft: 4,
                                        cursor: "pointer",
                                    }}
                                    title="Remove Admin"
                                >
                                    <Icons.X size={13} />
                                </button>
                            )}
                        </div>
                    ))}
                </div>
            </div>

            {/* Team Directory with Search */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", marginBottom: "0.85rem" }}>
                <h3 style={{ margin: 0 }}>All Team Members ({directory.users.length})</h3>
                <div style={{ position: "relative", minWidth: 260 }}>
                    <input
                        type="search"
                        placeholder="Search team by email..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        style={{ paddingLeft: "2rem" }}
                    />
                    <span style={{ position: "absolute", left: "0.7rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                        <Icons.Search size={14} />
                    </span>
                </div>
            </div>

            <div className="items-table">
                {filteredUsers.map((u) => {
                    const isOnline = Date.now() - new Date(u.workspace_profile__last_seen).getTime() < 300000;
                    const isAdm = admins.includes(u.email.toLowerCase()) || u.is_staff;
                    return (
                        <div className="item-row" key={u.id} style={{ gridTemplateColumns: "1fr auto auto" }}>
                            <div className="item-main">
                                <div className="user-avatar" style={{ width: 36, height: 36, fontSize: "0.95rem" }}>
                                    {(u.email || "E")[0].toUpperCase()}
                                </div>
                                <div>
                                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                        <b style={{ fontSize: "0.92rem" }}>{u.email}</b>
                                        <span style={{ fontSize: "0.72rem", color: "var(--fg-subtle)", fontFamily: "monospace", background: "var(--bg-subtle)", padding: "1px 5px", borderRadius: "4px", border: "1px solid var(--border)" }}>
                                            ID #{u.id}
                                        </span>
                                        {isAdm ? (
                                            <span className="badge badge-published-selected" style={{ fontSize: "0.68rem" }}>Admin</span>
                                        ) : (
                                            <span className="badge badge-unpublished" style={{ fontSize: "0.68rem" }}>Employee</span>
                                        )}
                                    </div>
                                    <small>User ID: #{u.id} · Joined on {new Date(u.date_joined).toLocaleDateString()}</small>
                                </div>
                            </div>

                            <div>
                                <span className={`badge ${isOnline ? "badge-published-all" : "badge-unpublished"}`}>
                                    {isOnline ? "Active Now" : "Offline"}
                                </span>
                            </div>

                            <div style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
                                {isAdm ? (
                                    admins.length > 1 && (
                                        <button
                                            className="btn-secondary btn-sm"
                                            style={{ color: "var(--danger)" }}
                                            onClick={() => handleToggleAdmin(u.email, "remove")}
                                            title="Demote to standard employee"
                                        >
                                            Demote to Employee
                                        </button>
                                    )
                                ) : (
                                    <button
                                        className="btn-secondary btn-sm"
                                        onClick={() => handleToggleAdmin(u.email, "add")}
                                        title="Make this user an administrator"
                                    >
                                        <Icons.UserPlus size={13} /> Make Admin
                                    </button>
                                )}
                                {session?.is_superadmin && (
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
                                        onClick={async () => {
                                            if (window.confirm(`Are you sure you want to permanently remove employee "${u.email}"?\n\n• Their account and active sessions will be deleted immediately.\n• To regain access, this user will need to register again.`)) {
                                                await act(async () => {
                                                    await send("/office/superadmin/role", {
                                                        user_id: u.id,
                                                        action: "remove_employee",
                                                    });
                                                    if (refresh) await refresh();
                                                });
                                            }
                                        }}
                                        title="Permanently remove employee (they must register again)"
                                    >
                                        <Icons.Trash size={12} /> Remove Employee
                                    </button>
                                )}
                            </div>
                        </div>
                    );
                })}

                {!filteredUsers.length && (
                    <div className="empty" style={{ margin: "1rem" }}>
                        <h2>No Users Found</h2>
                        <p>{searchQuery ? "No team members matched your search query." : "No team members registered yet."}</p>
                    </div>
                )}
            </div>
        </div>
    );
}

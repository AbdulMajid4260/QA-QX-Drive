import React, { useEffect, useState, useRef } from "react";
import { request, send, origin, csrf } from "./api";
import { Icons, FileIcon } from "./Icons";

export function AudienceModal({ item, users, value, change, onSave, onClose }) {
    const isFolder = item?.folder;
    const [userSearch, setUserSearch] = useState("");

    const filteredUsers = users.filter((u) =>
        u.email.toLowerCase().includes(userSearch.toLowerCase())
    );

    const handleSelectAllFiltered = () => {
        const filteredIds = filteredUsers.map((u) => u.id);
        const combined = Array.from(new Set([...value.users, ...filteredIds]));
        change({ ...value, users: combined });
    };

    const handleClearFiltered = () => {
        const filteredIds = new Set(filteredUsers.map((u) => u.id));
        change({ ...value, users: value.users.filter((id) => !filteredIds.has(id)) });
    };

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 580 }}>
                <div className="modal-header">
                    <div>
                        <h2>Publish to Office Library</h2>
                        <small>Choose audience and visibility</small>
                    </div>
                    <button className="modal-close-btn" onClick={onClose} aria-label="Close">
                        <Icons.X size={20} />
                    </button>
                </div>

                <div className="item-main" style={{ background: "var(--bg-subtle)", padding: "0.75rem 1rem", borderRadius: "var(--radius)" }}>
                    <FileIcon item={item} size={24} />
                    <div style={{ minWidth: 0 }}>
                        <b style={{ display: "block", fontSize: "0.95rem" }} className="item-name-text">{item?.name}</b>
                        <small>{isFolder ? "Folder · Publishing applies to all contents" : (item?.mime || "File")}</small>
                    </div>
                </div>

                <div className="audience-options">
                    <label className={`audience-card ${value.audience === "company" ? "selected" : ""}`}>
                        <input
                            type="radio"
                            name="audience"
                            value="company"
                            checked={value.audience === "company"}
                            onChange={() => change({ ...value, audience: "company" })}
                        />
                        <div className="audience-card-text">
                            <b><Icons.Globe size={15} style={{ marginRight: 6 }} /> All Employees (Company-wide)</b>
                            <p>Every registered user sees this resource in their library by default as soon as they log in.</p>
                        </div>
                    </label>

                    <label className={`audience-card ${value.audience === "selected" ? "selected" : ""}`}>
                        <input
                            type="radio"
                            name="audience"
                            value="selected"
                            checked={value.audience === "selected"}
                            onChange={() => change({ ...value, audience: "selected" })}
                        />
                        <div className="audience-card-text">
                            <b><Icons.People size={15} style={{ marginRight: 6 }} /> Specific Employees Only ({value.users.length} selected)</b>
                            <p>Restrict access to chosen team members.</p>
                        </div>
                    </label>

                    {value.audience === "selected" && (
                        <div style={{ background: "var(--bg-subtle)", padding: "0.75rem", borderRadius: "var(--radius)", border: "1px solid var(--border)" }}>
                            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
                                <div style={{ position: "relative", flex: 1, minWidth: 180 }}>
                                    <input
                                        type="search"
                                        placeholder="Search employees by email..."
                                        value={userSearch}
                                        onChange={(e) => setUserSearch(e.target.value)}
                                        style={{ paddingLeft: "2rem", padding: "0.45rem 0.75rem 0.45rem 2rem", fontSize: "0.84rem" }}
                                    />
                                    <span style={{ position: "absolute", left: "0.65rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                                        <Icons.Search size={13} />
                                    </span>
                                </div>
                                <button type="button" className="btn-secondary btn-sm" onClick={handleSelectAllFiltered}>
                                    Select All ({filteredUsers.length})
                                </button>
                                <button type="button" className="btn-secondary btn-sm" onClick={handleClearFiltered}>
                                    Clear
                                </button>
                            </div>

                            <div className="user-checklist" style={{ maxHeight: 200, margin: 0 }}>
                                {filteredUsers.length === 0 && (
                                    <small style={{ padding: "0.5rem", textAlign: "center", display: "block" }}>
                                        {users.length === 0 ? "No registered employees found. Ask employees to register." : "No employees match your search."}
                                    </small>
                                )}
                                {filteredUsers.map((u) => {
                                    const isChecked = value.users.includes(u.id);
                                    return (
                                        <label key={u.id} style={{ background: isChecked ? "var(--primary-light)" : "transparent" }}>
                                            <input
                                                type="checkbox"
                                                checked={isChecked}
                                                onChange={(e) =>
                                                    change({
                                                        ...value,
                                                        users: e.target.checked
                                                            ? [...value.users, u.id]
                                                            : value.users.filter((i) => i !== u.id),
                                                    })
                                                }
                                            />
                                            <span style={{ fontWeight: isChecked ? 650 : 500 }}>{u.email}</span>
                                        </label>
                                    );
                                })}
                            </div>
                        </div>
                    )}


                </div>

                <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
                    <button className="btn-secondary" onClick={onClose}>Cancel</button>
                    <button className="primary" onClick={onSave}>
                        <Icons.Check size={16} /> Save & Apply Access
                    </button>
                </div>
            </div>
        </div>
    );
}

const checkToolsMode = () => {
    try {
        const full = (window.location.href || "").toLowerCase();
        const hash = (window.location.hash || "").toLowerCase();
        const path = (window.location.pathname || "").toLowerCase();
        const search = (window.location.search || "").toLowerCase();
        return (
            hash.includes("tools") ||
            path.includes("tools") ||
            search.includes("tools") ||
            full.includes("/tools")
        );
    } catch (e) {
        return false;
    }
};

export function Sources({ directory, act, refresh }) {
    const [hasTools, setHasTools] = useState(checkToolsMode);
    const [account, setAccount] = useState(directory.accounts[0]?.id || ""),
        [parent, setParent] = useState(""),
        [page, setPage] = useState(1),
        [view, setView] = useState("files"),
        [searchQuery, setSearchQuery] = useState(""),
        [data, setData] = useState({ items: [], breadcrumbs: [] }),
        [selectedGids, setSelectedGids] = useState(new Set()),
        [activeItem, setActiveItem] = useState(null),
        [publishModalItem, setPublishModalItem] = useState(null),
        [aud, setAud] = useState({ audience: "company", users: [] }),
        [name, setName] = useState(""),
        [email, setEmail] = useState(""),
        [link, setLink] = useState(""),
        [isSyncing, setIsSyncing] = useState(false),
        [newFolderName, setNewFolderName] = useState(""),
        [showNewFolder, setShowNewFolder] = useState(false),
        [successMessage, setSuccessMessage] = useState(""),
        [nonce, bump] = useState(0);

    useEffect(() => {
        const onUrlChange = () => setHasTools(checkToolsMode());
        window.addEventListener("hashchange", onUrlChange);
        window.addEventListener("popstate", onUrlChange);
        return () => {
            window.removeEventListener("hashchange", onUrlChange);
            window.removeEventListener("popstate", onUrlChange);
        };
    }, []);

    useEffect(() => {
        if (!account && directory.accounts[0]) setAccount(directory.accounts[0].id);
    }, [directory.accounts]);

    useEffect(() => {
        if (!account) return;
        const controller = new AbortController();
        const params = new URLSearchParams({ parent, page, view });
        if (searchQuery) params.set("q", searchQuery);
        request("/api/files?" + params.toString(), {
            account,
            signal: controller.signal,
        })
            .then((res) => {
                setData(res);
                setSelectedGids(new Set());
            })
            .catch((e) => {
                if (!controller.signal.aborted) act(() => Promise.reject(e));
            });
        return () => controller.abort();
    }, [account, parent, page, view, searchQuery, nonce]);

    const autoSyncTriggered = useRef(false);
    useEffect(() => {
        if (account && data && data.items && data.items.length === 0 && !autoSyncTriggered.current && !isSyncing) {
            autoSyncTriggered.current = true;
            handleSync();
        }
    }, [account, data?.items?.length, isSyncing]);

    const req = (url, d) => request(url, { account, data: d });
    const update = async () => {
        bump((n) => n + 1);
        await refresh();
    };

    const notify = (msg) => {
        setSuccessMessage(msg);
        setTimeout(() => setSuccessMessage(""), 4000);
    };

    const openPublish = (x) => {
        setPublishModalItem(x);
        setAud({
            audience: x.published ? (x.company ? "company" : "selected") : "company",
            users: [],
        });
    };

    const openManage = (x) => {
        setActiveItem(x);
        setLink("");
        setEmail("");
        setName(x.name);
    };

    const action = async (verb, extra = {}) => {
        const result = await req(
            "/api/items/" + encodeURIComponent(activeItem.id) + "/" + verb,
            { version: activeItem.version, ...extra }
        );
        if (result.url) setLink(result.url);
        else {
            setActiveItem(null);
            await update();
        }
    };

    const go = (p) => {
        setParent(p);
        setPage(1);
        setActiveItem(null);
        setPublishModalItem(null);
    };

    const handleSync = async () => {
        setIsSyncing(true);
        try {
            await req("/api/sync", { force: true });
            await update();
            notify("Google Drive synced successfully.");
        } catch (e) {
            act(() => Promise.reject(e));
        } finally {
            setIsSyncing(false);
        }
    };

    // Make 1 specific item available to company or private
    const toggleQuickPublish = async (x) => {
        await act(async () => {
            const nextAudience = x.published ? "private" : "company";
            await send("/office/publish", {
                gid: x.id,
                account,
                audience: nextAudience,
                users: [],
            });
            await update();
            notify(nextAudience === "company" ? `"${x.name}" is now available to every user.` : `"${x.name}" is now private.`);
        });
    };

    // Make ALL files & folders available to all employees
    const handleMakeAllAvailable = async () => {
        if (!confirm("Make ALL files and folders from this Google Drive available to every user by default?")) return;
        await act(async () => {
            await send("/office/publish", {
                account,
                all: true,
                audience: "company",
            });
            await update();
            notify("All Drive folders and files are now available to every user!");
        });
    };

    // Make ALL files private
    const handleMakeAllPrivate = async () => {
        if (!confirm("Make ALL files from this Google Drive private (hide from employees)?")) return;
        await act(async () => {
            await send("/office/publish", {
                account,
                all: true,
                audience: "private",
            });
            await update();
            notify("All files have been set to private.");
        });
    };

    // Batch publish selected GIDs
    const handleBatchPublish = async (audienceChoice = "company") => {
        const gids = Array.from(selectedGids);
        if (!gids.length) return;
        await act(async () => {
            await send("/office/publish", {
                account,
                gids,
                audience: audienceChoice,
                users: [],
            });
            await update();
            setSelectedGids(new Set());
            notify(audienceChoice === "company" ? `${gids.length} items made available to all users!` : `${gids.length} items set to private.`);
        });
    };

    const handlePublishSubmit = async () => {
        if (!publishModalItem) return;
        await act(async () => {
            await send("/office/publish", {
                gid: publishModalItem.id,
                account,
                ...aud,
            });
            await update();
            setPublishModalItem(null);
            notify(`Access updated for "${publishModalItem.name}".`);
        });
    };

    // Selection helpers
    const toggleSelectAll = () => {
        if (selectedGids.size === data.items.length) {
            setSelectedGids(new Set());
        } else {
            setSelectedGids(new Set(data.items.map((x) => x.id)));
        }
    };

    const toggleSelectOne = (gid) => {
        const next = new Set(selectedGids);
        if (next.has(gid)) next.delete(gid);
        else next.add(gid);
        setSelectedGids(next);
    };

    async function upload(files) {
        const folders = new Map([["", parent]]);
        for (const f of files) {
            const path = f.webkitRelativePath?.split("/").slice(0, -1) || [];
            let prefix = "", dest = parent;
            for (const part of path) {
                prefix += "/" + part;
                if (!folders.has(prefix))
                    folders.set(
                        prefix,
                        (await req("/api/folders", {
                            name: part,
                            parent: dest,
                            key: crypto.randomUUID(),
                        })).id
                    );
                dest = folders.get(prefix);
            }
            const form = new FormData();
            form.append("file", f);
            form.append("parent", dest);
            form.append("key", crypto.randomUUID());
            await request("/api/upload", { account, form });
        }
        await update();
        notify("Files uploaded successfully.");
    }

    const allSelected = data.items.length > 0 && selectedGids.size === data.items.length;

    return (
        <div style={{ maxWidth: 1200 }}>
            {/* Success Toast */}
            {successMessage && (
                <div role="status" className="alert" style={{ background: "var(--success-light)", color: "var(--success)", borderColor: "var(--success-border)" }}>
                    <Icons.CheckCircle size={16} />
                    <span>{successMessage}</span>
                    <button onClick={() => setSuccessMessage("")}>×</button>
                </div>
            )}

            {/* Header & Quick Action */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem", marginBottom: "1.25rem" }}>
                <div>
                    <h1>Drive & Company Files</h1>
                    <p>Manage Google Drive files and choose what is available to every employee by default.</p>
                </div>

                {account && (
                    <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
                        <button className="primary" onClick={handleMakeAllAvailable} title="Make all folders and files visible to every employee by default">
                            <Icons.Globe size={16} /> Make All Available to Everyone
                        </button>
                        <button className="btn-secondary" onClick={handleMakeAllPrivate} title="Make all folders and files private (hide from employees)">
                            <Icons.Lock size={15} /> Make All Private
                        </button>
                    </div>
                )}
            </div>

            {/* Account Toolbar */}
            <div className="source-header-card">
                <div className="source-toolbar">
                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
                        <div className="drive-account-select">
                            <Icons.DriveBrand size={22} />
                            {directory.accounts.length > 0 ? (
                                <select
                                    aria-label="Current Drive"
                                    value={account}
                                    onChange={(e) => {
                                        setAccount(Number(e.target.value));
                                        go("");
                                    }}
                                >
                                    {directory.accounts.map((a) => (
                                        <option key={a.id} value={a.id}>
                                            {a.email}
                                        </option>
                                    ))}
                                </select>
                            ) : (
                                <span style={{ fontSize: "0.88rem", fontWeight: 600 }}>No Drive Connected</span>
                            )}
                        </div>

                        {account && (
                            <button
                                className="btn-secondary btn-sm"
                                onClick={handleSync}
                                disabled={isSyncing}
                                title="Index newest changes from Google Drive"
                            >
                                <Icons.Sync size={15} spinning={isSyncing} />
                                {isSyncing ? "Syncing..." : "Sync Drive"}
                            </button>
                        )}
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
                        <form method="post" action={origin + "/auth/connect"}>
                            <input type="hidden" name="csrfmiddlewaretoken" value={csrf()} />
                            <button className="primary btn-sm">
                                <Icons.DriveBrand size={16} /> Connect Google Drive
                            </button>
                        </form>

                        {account && (
                            <button
                                className="btn-secondary btn-sm"
                                style={{ color: "var(--danger)" }}
                                onClick={() =>
                                    act(async () => {
                                        if (confirm("Disconnect this Drive and remove its library entries?")) {
                                            await req("/api/disconnect", { confirm: "DISCONNECT" });
                                            setAccount("");
                                            go("");
                                            await refresh();
                                        }
                                    })
                                }
                            >
                                Disconnect
                            </button>
                        )}
                    </div>
                </div>

                {account && (
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", paddingTop: "0.75rem", borderTop: "1px solid var(--border-subtle)" }}>
                        <div className="view-tabs">
                            <button
                                className={`view-tab ${view === "files" ? "active" : ""}`}
                                onClick={() => { setView("files"); go(""); }}
                            >
                                <Icons.Folder size={15} style={{ marginRight: 5 }} /> My Files
                            </button>
                            <button
                                className={`view-tab ${view === "shared" ? "active" : ""}`}
                                onClick={() => { setView("shared"); go(""); }}
                            >
                                <Icons.Share size={15} style={{ marginRight: 5 }} /> Shared with me
                            </button>
                            <button
                                className={`view-tab ${view === "bin" ? "active" : ""}`}
                                onClick={() => { setView("bin"); go(""); }}
                            >
                                <Icons.Trash size={15} style={{ marginRight: 5 }} /> Recycle Bin
                            </button>
                        </div>

                        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flex: "1", maxWidth: 360, minWidth: 200 }}>
                            <div style={{ position: "relative", width: "100%" }}>
                                <input
                                    type="search"
                                    placeholder="Filter items in Drive..."
                                    value={searchQuery}
                                    onChange={(e) => { setSearchQuery(e.target.value); setPage(1); }}
                                    style={{ paddingLeft: "2.1rem" }}
                                />
                                <span style={{ position: "absolute", left: "0.75rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                                    <Icons.Search size={15} />
                                </span>
                            </div>
                        </div>
                    </div>
                )}
            </div>

            {account && (
                <>
                    {/* Folder Navigation & Actions Bar */}
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", marginBottom: "0.85rem" }}>
                        <div className="breadcrumbs-bar" style={{ margin: 0, flex: 1 }}>
                            <button className="breadcrumb-btn" onClick={() => go("")}>
                                <Icons.DriveBrand size={16} /> Drive Root
                            </button>
                            {data.breadcrumbs.map((b) => (
                                <React.Fragment key={b.id}>
                                    <Icons.ChevronRight size={14} style={{ color: "var(--fg-subtle)" }} />
                                    <button className="breadcrumb-btn" onClick={() => go(b.id)}>
                                        <Icons.Folder size={14} /> {b.name}
                                    </button>
                                </React.Fragment>
                            ))}
                        </div>

                        {view === "files" && (
                            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                <button className="btn-secondary btn-sm" onClick={() => setShowNewFolder(!showNewFolder)}>
                                    <Icons.FolderPlus size={15} /> New Folder
                                </button>
                                {["files", "folder"].map((t) => (
                                    <label className="btn-secondary btn-sm" key={t} style={{ cursor: "pointer", margin: 0 }}>
                                        <Icons.Upload size={14} /> Upload {t}
                                        <input
                                            hidden
                                            type="file"
                                            multiple
                                            {...(t === "folder" ? { webkitdirectory: "" } : {})}
                                            onChange={(e) => {
                                                const files = [...e.target.files];
                                                e.target.value = "";
                                                act(() => upload(files));
                                            }}
                                        />
                                    </label>
                                ))}
                            </div>
                        )}
                    </div>

                    {/* New Folder Form */}
                    {showNewFolder && (
                        <form
                            onSubmit={(e) => {
                                e.preventDefault();
                                if (!newFolderName.trim()) return;
                                act(async () => {
                                    await req("/api/folders", {
                                        parent,
                                        name: newFolderName.trim(),
                                        key: crypto.randomUUID(),
                                    });
                                    setNewFolderName("");
                                    setShowNewFolder(false);
                                    await update();
                                    notify("Folder created.");
                                });
                            }}
                            className="panel"
                            style={{ display: "flex", alignItems: "center", gap: "0.75rem", padding: "0.85rem 1.25rem", margin: "0 0 1rem" }}
                        >
                            <Icons.FolderPlus size={20} style={{ color: "var(--primary)" }} />
                            <input
                                required
                                autoFocus
                                placeholder="Enter new folder name..."
                                value={newFolderName}
                                onChange={(e) => setNewFolderName(e.target.value)}
                                style={{ flex: 1 }}
                            />
                            <button className="primary btn-sm">Create Folder</button>
                            <button type="button" className="btn-secondary btn-sm" onClick={() => setShowNewFolder(false)}>Cancel</button>
                        </form>
                    )}

                    {/* Multi-Selection Floating Action Bar */}
                    {selectedGids.size > 0 && (
                        <div className="batch-action-bar">
                            <span style={{ fontWeight: 650, color: "var(--primary)" }}>
                                {selectedGids.size} item{selectedGids.size > 1 ? "s" : ""} selected
                            </span>
                            <div style={{ display: "flex", gap: "0.6rem" }}>
                                <button className="primary btn-sm" onClick={() => handleBatchPublish("company")}>
                                    <Icons.Globe size={14} /> Make Selected Available to Everyone
                                </button>
                                <button className="btn-secondary btn-sm" onClick={() => handleBatchPublish("private")}>
                                    <Icons.Lock size={14} /> Make Selected Private
                                </button>
                                <button className="btn-secondary btn-sm" onClick={() => setSelectedGids(new Set())}>
                                    Deselect All
                                </button>
                            </div>
                        </div>
                    )}

                    {/* Items List Table */}
                    <div className="items-table">
                        <div style={{ display: "grid", gridTemplateColumns: "36px minmax(240px, 1fr) auto auto", padding: "0.6rem 1.25rem", background: "var(--bg-subtle)", borderBottom: "1px solid var(--border)", fontSize: "0.76rem", fontWeight: 700, color: "var(--fg-muted)", textTransform: "uppercase", letterSpacing: "0.06em", alignItems: "center" }}>
                            <input
                                type="checkbox"
                                checked={allSelected}
                                onChange={toggleSelectAll}
                                title="Select All Items on Page"
                                aria-label="Select All"
                            />
                            <span>Name</span>
                            <span style={{ minWidth: 170 }}>Availability</span>
                            <span>Actions</span>
                        </div>

                        {data.items.map((x) => {
                            const isSelected = selectedGids.has(x.id);
                            return (
                                <div className={`item-row ${x.viewed ? "visited-source" : ""}`} key={x.id} style={{ gridTemplateColumns: "36px minmax(240px, 1fr) auto auto", background: isSelected ? "var(--primary-light)" : undefined }}>
                                    <input
                                        type="checkbox"
                                        checked={isSelected}
                                        onChange={() => toggleSelectOne(x.id)}
                                        aria-label={`Select ${x.name}`}
                                    />

                                    <div className="item-main">
                                        {x.thumbnail ? (
                                            <div className="source-mini-cover">
                                                <img
                                                    src={x.thumbnail}
                                                    alt=""
                                                    className="source-mini-img"
                                                    onError={(e) => {
                                                        e.currentTarget.style.display = "none";
                                                        if (e.currentTarget.nextElementSibling) e.currentTarget.nextElementSibling.style.display = "inline-flex";
                                                    }}
                                                />
                                                <span style={{ display: "none" }}>
                                                    <FileIcon item={x} size={22} />
                                                </span>
                                            </div>
                                        ) : (
                                            <FileIcon item={x} size={22} />
                                        )}
                                        <button
                                            className="item-clickable"
                                            title={x.folder ? "Open Folder" : "Preview Resource"}
                                            onClick={() =>
                                                act(async () => {
                                                    if (x.trash || !x.available) {
                                                        if (x.folder) go(x.id);
                                                        else openManage(x);
                                                        return;
                                                    }
                                                    const r = await send("/office/source-reader", { account, gid: x.id });
                                                    if (x.folder) go(x.id);
                                                    else {
                                                        await refresh();
                                                        location.hash = "/item/" + r.id;
                                                    }
                                                })
                                            }
                                        >
                                            <span className="item-name-text">{x.name}</span>
                                            {x.folder && <span style={{ fontSize: "0.75rem", color: "var(--fg-subtle)" }}>↵</span>}
                                        </button>
                                    </div>

                                    <div style={{ minWidth: 170 }}>
                                        {x.published ? (
                                            x.company ? (
                                                <span className="badge badge-published-all" title="Available to every user by default">
                                                    <Icons.Globe size={13} /> Available to Everyone
                                                </span>
                                            ) : (
                                                <span className="badge badge-published-selected" title={`Available to ${x.recipients?.length || 0} selected employees`}>
                                                    <Icons.People size={13} /> Selected ({x.recipients?.length || 0})
                                                </span>
                                            )
                                        ) : (
                                            <span className="badge badge-unpublished" title="Private to manager only">
                                                <Icons.Lock size={13} /> Private (Hidden)
                                            </span>
                                        )}
                                    </div>

                                    <div className="item-actions">
                                        {!x.trash && (
                                            <button
                                                className={x.published ? "btn-secondary btn-sm" : "primary btn-sm"}
                                                onClick={() => toggleQuickPublish(x)}
                                                title={x.published ? "Click to make private" : "Click to make available to all users"}
                                            >
                                                {x.published ? (
                                                    <>
                                                        <Icons.Lock size={13} /> Make Private
                                                    </>
                                                ) : (
                                                    <>
                                                        <Icons.Globe size={13} /> Make Available
                                                    </>
                                                )}
                                            </button>
                                        )}

                                        {hasTools && (
                                            <button
                                                className="btn-secondary btn-sm"
                                                onClick={() => openPublish(x)}
                                                title="Custom audience settings"
                                            >
                                                Audience
                                            </button>
                                        )}

                                        <button
                                            className="btn-secondary btn-sm"
                                            onClick={() =>
                                                act(async () => {
                                                    if (x.folder) go(x.id);
                                                    else {
                                                        const r = await send("/office/source-reader", { account, gid: x.id });
                                                        await refresh();
                                                        location.hash = "/item/" + r.id;
                                                    }
                                                })
                                            }
                                            title="Preview or open resource"
                                        >
                                            <Icons.Eye size={14} />
                                        </button>

                                        <button
                                            className="btn-secondary btn-sm"
                                            onClick={() => openManage(x)}
                                            title="File actions (rename, download, trash)"
                                        >
                                            More
                                        </button>
                                    </div>
                                </div>
                            );
                        })}

                        {!data.items.length && (
                            <div className="empty" style={{ margin: "1rem" }}>
                                <div className="empty-icon-wrap">
                                    <Icons.FolderOpen size={30} />
                                </div>
                                <h2>No Items Found in this Folder</h2>
                                <p>This folder is currently empty in Google Drive, or initial indexing is still running in the background.</p>
                                <button className="btn-secondary btn-sm" onClick={handleSync}>
                                    <Icons.Sync size={14} /> Sync Now
                                </button>
                            </div>
                        )}
                    </div>

                    {/* Pagination */}
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: "1rem", padding: "0 0.5rem" }}>
                        <small>Showing page {page} of {Math.max(1, Math.ceil((data.total || 1) / 50))} ({data.total || 0} items)</small>
                        <div style={{ display: "flex", gap: "0.5rem" }}>
                            <button
                                className="btn-secondary btn-sm"
                                disabled={page < 2}
                                onClick={() => setPage(page - 1)}
                            >
                                <Icons.ChevronLeft size={14} /> Previous
                            </button>
                            <button
                                className="btn-secondary btn-sm"
                                disabled={page * 50 >= data.total}
                                onClick={() => setPage(page + 1)}
                            >
                                Next <Icons.ChevronRight size={14} />
                            </button>
                        </div>
                    </div>
                </>
            )}

            {!account && (
                <div className="empty" style={{ marginTop: "2rem" }}>
                    <div className="empty-icon-wrap" style={{ width: 72, height: 72 }}>
                        <Icons.DriveBrand size={40} />
                    </div>
                    <h2>No Google Drive Connected</h2>
                    <p>Connect your official Google account to browse source files, course recordings, and publish them to your company workspace.</p>
                    <form method="post" action={origin + "/auth/connect"}>
                        <input type="hidden" name="csrfmiddlewaretoken" value={csrf()} />
                        <button className="primary">
                            <Icons.DriveBrand size={18} /> Connect Google Drive Now
                        </button>
                    </form>
                </div>
            )}

            {/* Custom Audience Modal */}
            {publishModalItem && (
                <AudienceModal
                    item={publishModalItem}
                    users={directory.users}
                    value={aud}
                    change={setAud}
                    onSave={handlePublishSubmit}
                    onClose={() => setPublishModalItem(null)}
                />
            )}

            {/* File Settings Modal */}
            {activeItem && (
                <div className="modal-overlay" onClick={() => setActiveItem(null)}>
                    <div className="modal-content" onClick={(e) => e.stopPropagation()}>
                        <div className="modal-header">
                            <div>
                                <h2>File Settings & Actions</h2>
                                <small className="item-name-text" style={{ maxWidth: 400, display: "block" }}>{activeItem.name}</small>
                            </div>
                            <button className="modal-close-btn" onClick={() => setActiveItem(null)}>
                                <Icons.X size={20} />
                            </button>
                        </div>

                        {!activeItem.trash && (
                            <>
                                <div style={{ display: "grid", gap: "0.5rem" }}>
                                    <label>Rename Resource</label>
                                    <div style={{ display: "flex", gap: "0.5rem" }}>
                                        <input
                                            value={name}
                                            onChange={(e) => setName(e.target.value)}
                                            placeholder="Enter new name"
                                        />
                                        <button className="btn-secondary" onClick={() => act(() => action("rename", { name }))}>
                                            Rename
                                        </button>
                                    </div>
                                </div>

                                <div style={{ display: "grid", gap: "0.5rem" }}>
                                    <label>Direct Google Drive Access</label>
                                    <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                                        <button className="btn-secondary" onClick={() => act(() => action("link"))}>
                                            <Icons.ExternalLink size={15} /> Get Google Link
                                        </button>
                                        {link && (
                                            <a className="button" href={link} target="_blank" rel="noreferrer">
                                                Open in Google Drive ↗
                                            </a>
                                        )}
                                    </div>
                                </div>
                            </>
                        )}

                        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem", borderTop: "1px solid var(--border)", paddingTop: "1rem" }}>
                            <button
                                className="btn-secondary"
                                onClick={() =>
                                    act(async () => {
                                        const resp = await request(
                                            "/api/items/" + encodeURIComponent(activeItem.id) + "/download",
                                            { account, raw: true }
                                        );
                                        const url = URL.createObjectURL(await resp.blob());
                                        const a = document.createElement("a");
                                        a.href = url;
                                        a.download = activeItem.name + (activeItem.folder ? ".zip" : "");
                                        a.click();
                                        setTimeout(() => URL.revokeObjectURL(url), 60000);
                                    })
                                }
                            >
                                <Icons.Download size={15} /> Download
                            </button>

                            <button
                                className={activeItem.trash ? "btn-secondary" : "btn-danger"}
                                onClick={() => act(() => action(activeItem.trash ? "restore" : "trash"))}
                            >
                                <Icons.Trash size={15} /> {activeItem.trash ? "Restore Item" : "Move to Recycle Bin"}
                            </button>

                            {activeItem.trash && (
                                <button
                                    className="btn-danger"
                                    onClick={() =>
                                        act(() =>
                                            action("purge", {
                                                confirm: prompt("Type the exact name to permanently delete this item:"),
                                            })
                                        )
                                    }
                                >
                                    Permanently Delete
                                </button>
                            )}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

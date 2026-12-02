import React, { useEffect, useState, useRef } from "react";
import { request, send, origin, linkTo, kind } from "./api";
import { Icons, FileIcon } from "./Icons";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import * as XLSX from "xlsx";

// -------------------------------------------------------------
// SPREADSHEET VIEWER (Excel .xlsx, .xls, .csv, Google Sheets)
// -------------------------------------------------------------
export function SpreadsheetViewer({ bytes, filename }) {
    const [workbook, setWorkbook] = useState(null);
    const [sheets, setSheets] = useState([]);
    const [currentSheet, setCurrentSheet] = useState("");
    const [tableData, setTableData] = useState([]);
    const [search, setSearch] = useState("");
    const [sortCol, setSortCol] = useState(null);
    const [sortAsc, setSortAsc] = useState(true);
    const [fontSize, setFontSize] = useState(13); // px
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        if (!bytes || bytes.length === 0) return;
        try {
            setLoading(true);
            const wb = XLSX.read(bytes, { type: "array" });
            setWorkbook(wb);
            setSheets(wb.SheetNames || []);
            const firstSheet = wb.SheetNames[0] || "";
            setCurrentSheet(firstSheet);
            if (firstSheet && wb.Sheets[firstSheet]) {
                const raw = XLSX.utils.sheet_to_json(wb.Sheets[firstSheet], { header: 1, defval: "" });
                setTableData(raw);
            }
            setLoading(false);
        } catch (err) {
            console.error("Error reading spreadsheet", err);
            setError(err.message || "Could not parse spreadsheet.");
            setLoading(false);
        }
    }, [bytes]);

    const handleSheetChange = (name) => {
        setCurrentSheet(name);
        setSortCol(null);
        if (workbook && workbook.Sheets[name]) {
            const raw = XLSX.utils.sheet_to_json(workbook.Sheets[name], { header: 1, defval: "" });
            setTableData(raw);
        }
    };

    const handleExportCSV = () => {
        if (!workbook || !currentSheet) return;
        const ws = workbook.Sheets[currentSheet];
        const csv = XLSX.utils.sheet_to_csv(ws);
        const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${filename || "sheet"}_${currentSheet}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    };

    if (loading) {
        return (
            <div style={{ display: "grid", placeItems: "center", height: "100%", width: "100%", color: "var(--fg-muted)" }}>
                <div style={{ textAlign: "center" }}>
                    <Icons.Sync size={32} spinning />
                    <p style={{ marginTop: "1rem", fontWeight: 600 }}>Loading spreadsheet data...</p>
                </div>
            </div>
        );
    }

    if (error) {
        return (
            <div style={{ display: "grid", placeItems: "center", height: "100%", padding: "2rem" }}>
                <div className="empty" style={{ maxWidth: 460 }}>
                    <div className="empty-icon-wrap"><Icons.FileSpreadsheet size={32} /></div>
                    <h2>Spreadsheet Preview</h2>
                    <p>{error}</p>
                </div>
            </div>
        );
    }

    const headers = tableData.length > 0 ? tableData[0] : [];
    let rows = tableData.slice(1);

    // Filter rows by search
    if (search.trim()) {
        const q = search.toLowerCase();
        rows = rows.filter((row) =>
            row.some((cell) => String(cell).toLowerCase().includes(q))
        );
    }

    // Sort rows if column selected
    if (sortCol !== null) {
        rows = [...rows].sort((a, b) => {
            const valA = a[sortCol] ?? "";
            const valB = b[sortCol] ?? "";
            const numA = Number(valA);
            const numB = Number(valB);
            if (!isNaN(numA) && !isNaN(numB) && valA !== "" && valB !== "") {
                return sortAsc ? numA - numB : numB - numA;
            }
            return sortAsc
                ? String(valA).localeCompare(String(valB))
                : String(valB).localeCompare(String(valA));
        });
    }

    const renderCell = (val) => {
        const s = String(val ?? "");
        if (/^https?:\/\//i.test(s.trim())) {
            return (
                <a
                    href={s.trim()}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: "#2563eb", textDecoration: "underline", wordBreak: "break-all" }}
                    onClick={(e) => e.stopPropagation()}
                >
                    {s}
                </a>
            );
        }
        return s;
    };

    return (
        <div style={{ display: "flex", flexDirection: "column", height: "100%", width: "100%", overflow: "hidden", background: "#fff" }}>
            {/* Spreadsheet Integrated Toolbar */}
            <div style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "0.5rem 1rem",
                background: "#f8fafc",
                borderBottom: "1px solid #e2e8f0",
                gap: "0.75rem",
                flexWrap: "wrap",
                flexShrink: 0
            }}>
                {/* Sheets Switcher */}
                <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", overflowX: "auto", maxWidth: "60%" }}>
                    <span style={{ fontSize: "0.75rem", fontWeight: 750, color: "#047857", textTransform: "uppercase", marginRight: 4, letterSpacing: "0.05em" }}>
                        Sheets:
                    </span>
                    {sheets.map((s) => (
                        <button
                            key={s}
                            type="button"
                            className={`btn-sm ${s === currentSheet ? "primary" : "btn-secondary"}`}
                            style={{
                                padding: "0.25rem 0.75rem",
                                borderRadius: "6px",
                                fontWeight: s === currentSheet ? 700 : 500,
                                fontSize: "0.82rem",
                                whiteSpace: "nowrap"
                            }}
                            onClick={() => handleSheetChange(s)}
                        >
                            {s}
                        </button>
                    ))}
                </div>

                {/* Filter and Table Tools */}
                <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                    <div style={{ position: "relative" }}>
                        <input
                            type="search"
                            placeholder="Filter table rows..."
                            value={search}
                            onChange={(e) => setSearch(e.target.value)}
                            style={{
                                padding: "0.3rem 0.75rem 0.3rem 1.85rem",
                                fontSize: "0.8rem",
                                borderRadius: "6px",
                                width: 180,
                                height: 30
                            }}
                        />
                        <span style={{ position: "absolute", left: "0.6rem", top: "50%", transform: "translateY(-50%)", color: "var(--fg-subtle)", pointerEvents: "none" }}>
                            <Icons.Search size={12} />
                        </span>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", background: "#fff", border: "1px solid #cbd5e1", borderRadius: 6, overflow: "hidden" }}>
                        <button
                            type="button"
                            title="Decrease text size"
                            onClick={() => setFontSize((f) => Math.max(10, f - 1))}
                            style={{ border: "none", background: "none", padding: "0.25rem 0.5rem", cursor: "pointer", fontSize: "0.78rem", fontWeight: 700 }}
                        >
                            A−
                        </button>
                        <span style={{ fontSize: "0.75rem", padding: "0 0.3rem", color: "#64748b" }}>{fontSize}px</span>
                        <button
                            type="button"
                            title="Increase text size"
                            onClick={() => setFontSize((f) => Math.min(20, f + 1))}
                            style={{ border: "none", background: "none", padding: "0.25rem 0.5rem", cursor: "pointer", fontSize: "0.78rem", fontWeight: 700 }}
                        >
                            A+
                        </button>
                    </div>

                    <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={handleExportCSV}
                        title="Export this sheet as CSV"
                        style={{ height: 30, fontSize: "0.78rem" }}
                    >
                        Export CSV
                    </button>

                    <small style={{ color: "#64748b", fontSize: "0.78rem", whiteSpace: "nowrap" }}>
                        {rows.length} rows · {headers.length} cols
                    </small>
                </div>
            </div>

            {/* Pure Edge-to-Edge Spreadsheet Table */}
            <div style={{ flex: 1, overflow: "auto", width: "100%" }}>
                <table style={{
                    width: "100%",
                    borderCollapse: "collapse",
                    fontSize: `${fontSize}px`,
                    fontFamily: "system-ui, -apple-system, sans-serif"
                }}>
                    <thead>
                        <tr style={{ background: "#f1f5f9", position: "sticky", top: 0, zIndex: 3, borderBottom: "2px solid #cbd5e1" }}>
                            <th style={{
                                width: 45,
                                padding: "0.45rem",
                                textAlign: "center",
                                color: "#64748b",
                                fontSize: "0.72rem",
                                borderRight: "1px solid #cbd5e1",
                                background: "#e2e8f0",
                                userSelect: "none"
                            }}>
                                #
                            </th>
                            {headers.map((col, idx) => (
                                <th
                                    key={idx}
                                    onClick={() => {
                                        if (sortCol === idx) setSortAsc(!sortAsc);
                                        else { setSortCol(idx); setSortAsc(true); }
                                    }}
                                    style={{
                                        padding: "0.5rem 0.85rem",
                                        textAlign: "left",
                                        fontWeight: 700,
                                        borderRight: "1px solid #cbd5e1",
                                        whiteSpace: "nowrap",
                                        color: "#0f172a",
                                        cursor: "pointer",
                                        userSelect: "none"
                                    }}
                                    title="Click to sort by this column"
                                >
                                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem" }}>
                                        <span>{String(col !== "" && col !== undefined ? col : `Col ${idx + 1}`)}</span>
                                        {sortCol === idx && (
                                            <span style={{ fontSize: "0.75rem", color: "#047857" }}>
                                                {sortAsc ? "▲" : "▼"}
                                            </span>
                                        )}
                                    </div>
                                </th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((row, rIdx) => (
                            <tr
                                key={rIdx}
                                style={{
                                    borderBottom: "1px solid #e2e8f0",
                                    background: rIdx % 2 === 0 ? "#ffffff" : "#f8fafc"
                                }}
                            >
                                <td style={{
                                    padding: "0.35rem 0.45rem",
                                    textAlign: "center",
                                    color: "#94a3b8",
                                    fontSize: "0.72rem",
                                    borderRight: "1px solid #e2e8f0",
                                    background: "#f8fafc",
                                    userSelect: "none"
                                }}>
                                    {rIdx + 1}
                                </td>
                                {headers.map((_, cIdx) => (
                                    <td
                                        key={cIdx}
                                        style={{
                                            padding: "0.4rem 0.85rem",
                                            borderRight: "1px solid #e2e8f0",
                                            whiteSpace: "nowrap",
                                            maxWidth: 400,
                                            overflow: "hidden",
                                            textOverflow: "ellipsis",
                                            color: "#1e293b"
                                        }}
                                        title={String(row[cIdx] ?? "")}
                                    >
                                        {renderCell(row[cIdx])}
                                    </td>
                                ))}
                            </tr>
                        ))}
                        {rows.length === 0 && (
                            <tr>
                                <td colSpan={headers.length + 1} style={{ textAlign: "center", padding: "3rem", color: "#94a3b8" }}>
                                    {search ? "No rows match your search filter." : "This spreadsheet sheet is empty."}
                                </td>
                            </tr>
                        )}
                    </tbody>
                </table>
            </div>
        </div>
    );
}

// -------------------------------------------------------------
// CRYSTAL-CLEAR FULL-BLEED PDF READER WITH THUMBNAILS & ZOOM
// -------------------------------------------------------------
export function Pdf({ bytes }) {
    const [doc, setDoc] = useState(null),
        [page, setPage] = useState(1),
        [zoom, setZoom] = useState(1.0),
        [fitWidth, setFitWidth] = useState(true),
        [rotation, setRotation] = useState(0),
        [showThumbnails, setShowThumbnails] = useState(false),
        [pageInput, setPageInput] = useState("1"),
        [error, setError] = useState("");
    const canvas = useRef(null);
    const containerRef = useRef(null);

    useEffect(() => {
        let disposed = false,
            task;
        import("pdfjs-dist")
            .then((pdf) => {
                if (disposed) return;
                pdf.GlobalWorkerOptions.workerSrc = workerUrl;
                task = pdf.getDocument({
                    data: bytes.slice(),
                    isEvalSupported: false,
                    useWasm: false,
                    disableFontFace: true,
                });
                return task.promise.then((d) => {
                    if (!disposed) {
                        setDoc(d);
                        setPageInput("1");
                    }
                });
            })
            .catch((e) => {
                if (!disposed) setError(e.message);
            });
        return () => {
            disposed = true;
            task?.destroy();
        };
    }, [bytes]);

    useEffect(() => {
        setPageInput(String(page));
    }, [page]);

    useEffect(() => {
        if (!doc) return;
        let disposed = false,
            job;
        doc.getPage(page)
            .then((p) => {
                if (disposed || !canvas.current) return;
                const unscaled = p.getViewport({ scale: 1, rotation });
                const containerWidth = containerRef.current ? containerRef.current.clientWidth - 48 : 900;

                // When fitWidth is active, size comfortably to container width
                const baseScale = fitWidth
                    ? Math.max(0.85, (containerWidth) / unscaled.width)
                    : 1.4;
                const scale = baseScale * zoom;

                const dpr = window.devicePixelRatio || 1;
                const viewport = p.getViewport({ scale, rotation });

                canvas.current.width = Math.floor(viewport.width * dpr);
                canvas.current.height = Math.floor(viewport.height * dpr);
                canvas.current.style.width = Math.floor(viewport.width) + "px";
                canvas.current.style.height = Math.floor(viewport.height) + "px";

                const ctx = canvas.current.getContext("2d");
                ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

                job = p.render({
                    canvasContext: ctx,
                    viewport,
                });
                return job.promise;
            })
            .catch((e) => {
                if (!disposed) setError(e.message);
            });
        return () => {
            disposed = true;
            job?.cancel();
        };
    }, [doc, page, zoom, fitWidth, rotation]);

    return (
        <div style={{ display: "flex", flexDirection: "column", height: "100%", width: "100%", overflow: "hidden", background: "#1e293b" }}>
            {/* PDF Floating Reader Toolbar */}
            <div style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "0.5rem 1rem",
                background: "rgba(15, 23, 42, 0.92)",
                backdropFilter: "blur(8px)",
                borderBottom: "1px solid rgba(255, 255, 255, 0.12)",
                color: "#ffffff",
                flexWrap: "wrap",
                gap: "0.6rem",
                flexShrink: 0,
                zIndex: 5
            }}>
                {/* Page Navigation */}
                <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
                    <button
                        className="btn-secondary btn-sm"
                        disabled={page <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                        title="Previous Page (Left Arrow)"
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        <Icons.ChevronLeft size={14} /> Prev
                    </button>

                    <div style={{ display: "flex", alignItems: "center", gap: "0.3rem", fontSize: "0.85rem" }}>
                        <input
                            type="text"
                            value={pageInput}
                            onChange={(e) => setPageInput(e.target.value)}
                            onKeyDown={(e) => {
                                if (e.key === "Enter") {
                                    const n = parseInt(pageInput, 10);
                                    if (doc && n >= 1 && n <= doc.numPages) setPage(n);
                                }
                            }}
                            style={{
                                width: 44,
                                height: 26,
                                textAlign: "center",
                                fontSize: "0.85rem",
                                padding: 0,
                                background: "rgba(255,255,255,0.12)",
                                color: "#fff",
                                border: "1px solid rgba(255,255,255,0.25)",
                                borderRadius: 4
                            }}
                        />
                        <span style={{ color: "#94a3b8" }}>/ {doc ? doc.numPages : 1}</span>
                    </div>

                    <button
                        className="btn-secondary btn-sm"
                        disabled={!doc || page >= doc.numPages}
                        onClick={() => setPage((p) => Math.min(doc.numPages, p + 1))}
                        title="Next Page (Right Arrow)"
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        Next <Icons.ChevronRight size={14} />
                    </button>
                </div>

                {/* Zoom & View Controls */}
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    <button
                        className="btn-secondary btn-sm"
                        onClick={() => { setFitWidth(false); setZoom((z) => Math.max(0.5, Number((z - 0.2).toFixed(2)))); }}
                        title="Zoom Out"
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        − Zoom
                    </button>
                    <span style={{ fontSize: "0.82rem", fontWeight: 700, minWidth: 46, textAlign: "center", color: "#38bdf8" }}>
                        {fitWidth ? "Fit" : `${Math.round(zoom * 100)}%`}
                    </span>
                    <button
                        className="btn-secondary btn-sm"
                        onClick={() => { setFitWidth(false); setZoom((z) => Math.min(3.5, Number((z + 0.2).toFixed(2)))); }}
                        title="Zoom In"
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        + Zoom
                    </button>

                    <button
                        className={`btn-sm ${fitWidth ? "primary" : "btn-secondary"}`}
                        onClick={() => setFitWidth(!fitWidth)}
                        title="Fit Document to Screen Width"
                        style={!fitWidth ? { color: "#fff", borderColor: "rgba(255,255,255,0.2)" } : {}}
                    >
                        Fit Width
                    </button>

                    <button
                        className="btn-secondary btn-sm"
                        onClick={() => setRotation((r) => (r + 90) % 360)}
                        title="Rotate 90 degrees"
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        <Icons.Rotate size={14} />
                    </button>

                    <button
                        className="btn-secondary btn-sm"
                        onClick={() => setShowThumbnails(!showThumbnails)}
                        title="Toggle Page Navigation Drawer"
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        Pages
                    </button>
                </div>
            </div>

            {/* Stage Body */}
            <div style={{ display: "flex", flex: 1, overflow: "hidden", position: "relative" }}>
                {/* Optional Thumbnails Drawer */}
                {showThumbnails && doc && (
                    <div style={{
                        width: 140,
                        background: "#0f172a",
                        borderRight: "1px solid rgba(255,255,255,0.1)",
                        overflowY: "auto",
                        padding: "0.75rem 0.5rem",
                        display: "flex",
                        flexDirection: "column",
                        gap: "0.5rem",
                        flexShrink: 0
                    }}>
                        {Array.from({ length: doc.numPages }, (_, i) => i + 1).map((pNum) => (
                            <button
                                key={pNum}
                                type="button"
                                onClick={() => setPage(pNum)}
                                style={{
                                    padding: "0.45rem",
                                    borderRadius: 6,
                                    border: pNum === page ? "2px solid #38bdf8" : "1px solid rgba(255,255,255,0.15)",
                                    background: pNum === page ? "rgba(56, 189, 248, 0.2)" : "rgba(255,255,255,0.05)",
                                    color: "#fff",
                                    cursor: "pointer",
                                    textAlign: "center",
                                    fontSize: "0.82rem",
                                    fontWeight: pNum === page ? 700 : 500
                                }}
                            >
                                Page {pNum}
                            </button>
                        ))}
                    </div>
                )}

                {/* PDF Canvas Viewport with Smooth Scroll */}
                <div
                    ref={containerRef}
                    style={{
                        flex: 1,
                        overflowY: "auto",
                        overflowX: "auto",
                        display: "flex",
                        justifyContent: "center",
                        alignItems: "flex-start",
                        padding: "2rem 1rem",
                        background: "#334155"
                    }}
                >
                    {error && (
                        <div style={{ background: "rgba(239, 68, 68, 0.15)", color: "#f87171", padding: "1rem", borderRadius: 8 }}>
                            {error}
                        </div>
                    )}
                    <canvas
                        ref={canvas}
                        style={{
                            display: "block",
                            margin: "0 auto",
                            borderRadius: 4,
                            boxShadow: "0 10px 40px rgba(0, 0, 0, 0.4)",
                            background: "#ffffff"
                        }}
                    />
                </div>
            </div>
        </div>
    );
}

// -------------------------------------------------------------
// TEXT & CODE VIEWER (Plain text, JSON, logs, markdown)
// -------------------------------------------------------------
export function TextViewer({ text, filename }) {
    const [wrap, setWrap] = useState(true);
    const [copied, setCopied] = useState(false);
    const lines = text ? text.split("\n") : [];

    const handleCopy = async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 3000);
    };

    return (
        <div style={{ display: "flex", flexDirection: "column", height: "100%", width: "100%", overflow: "hidden", background: "#0f172a", color: "#f1f5f9" }}>
            <div style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "0.45rem 1rem",
                background: "#1e293b",
                borderBottom: "1px solid rgba(255,255,255,0.1)",
                fontSize: "0.82rem"
            }}>
                <div style={{ display: "flex", gap: "1rem", color: "#94a3b8" }}>
                    <span>{lines.length} lines</span>
                    <span>{text.length} characters</span>
                </div>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                    <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={() => setWrap(!wrap)}
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        {wrap ? "Disable Wrap" : "Enable Wrap"}
                    </button>
                    <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={handleCopy}
                        style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
                    >
                        {copied ? "✓ Copied" : "Copy All"}
                    </button>
                </div>
            </div>

            <div style={{ flex: 1, overflow: "auto", display: "flex", fontFamily: "Consolas, Monaco, monospace", fontSize: "0.88rem", lineHeight: 1.6 }}>
                <div style={{ padding: "1rem 0.5rem", userSelect: "none", color: "#64748b", textAlign: "right", minWidth: 45, borderRight: "1px solid rgba(255,255,255,0.1)", background: "#090d16" }}>
                    {lines.map((_, i) => (
                        <div key={i}>{i + 1}</div>
                    ))}
                </div>
                <div style={{ padding: "1rem 1.25rem", whiteSpace: wrap ? "pre-wrap" : "pre", wordBreak: wrap ? "break-word" : "normal", flex: 1, overflowX: wrap ? "hidden" : "auto" }}>
                    {text}
                </div>
            </div>
        </div>
    );
}

// -------------------------------------------------------------
// IMAGE VIEWER
// -------------------------------------------------------------
export function ImageViewer({ url, filename }) {
    const [zoom, setZoom] = useState(1);
    const [rotation, setRotation] = useState(0);

    return (
        <div style={{ display: "flex", flexDirection: "column", height: "100%", width: "100%", overflow: "hidden", background: "#090d16" }}>
            <div style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "flex-end",
                padding: "0.45rem 1rem",
                background: "rgba(15, 23, 42, 0.9)",
                gap: "0.5rem",
                borderBottom: "1px solid rgba(255,255,255,0.1)"
            }}>
                <button className="btn-secondary btn-sm" onClick={() => setZoom((z) => Math.max(0.4, z - 0.2))} style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}>
                    − Zoom
                </button>
                <span style={{ color: "#38bdf8", fontSize: "0.82rem", fontWeight: 700, minWidth: 45, textAlign: "center" }}>
                    {Math.round(zoom * 100)}%
                </span>
                <button className="btn-secondary btn-sm" onClick={() => setZoom((z) => Math.min(3, z + 0.2))} style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}>
                    + Zoom
                </button>
                <button className="btn-secondary btn-sm" onClick={() => setZoom(1)} style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}>
                    100%
                </button>
                <button className="btn-secondary btn-sm" onClick={() => setRotation((r) => (r + 90) % 360)} style={{ color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}>
                    <Icons.Rotate size={14} /> Rotate
                </button>
            </div>

            <div style={{ flex: 1, overflow: "auto", display: "grid", placeItems: "center", padding: "1.5rem" }}>
                <img
                    src={url}
                    alt={filename}
                    style={{
                        transform: `scale(${zoom}) rotate(${rotation}deg)`,
                        transition: "transform 0.15s ease",
                        maxWidth: "90%",
                        maxHeight: "85vh",
                        borderRadius: 6,
                        boxShadow: "0 10px 40px rgba(0, 0, 0, 0.6)"
                    }}
                />
            </div>
        </div>
    );
}

// -------------------------------------------------------------
// VIDEO VIEWER (Streaming with buffer indicator & responsive stage)
// -------------------------------------------------------------
export function VideoViewer({ url, filename, downloadUrl }) {
    const [buffering, setBuffering] = useState(true);
    const [error, setError] = useState(null);
    const videoRef = useRef(null);

    return (
        <div style={{ display: "flex", flexDirection: "column", height: "100%", width: "100%", overflow: "hidden", background: "#090d16", position: "relative" }}>
            <div style={{ flex: 1, display: "grid", placeItems: "center", padding: "1.5rem", position: "relative" }}>
                {buffering && !error && (
                    <div style={{
                        position: "absolute",
                        zIndex: 10,
                        background: "rgba(15, 23, 42, 0.85)",
                        backdropFilter: "blur(8px)",
                        padding: "0.85rem 1.5rem",
                        borderRadius: "12px",
                        border: "1px solid rgba(255, 255, 255, 0.15)",
                        color: "#fff",
                        display: "flex",
                        alignItems: "center",
                        gap: "0.75rem",
                        boxShadow: "0 10px 30px rgba(0, 0, 0, 0.5)"
                    }}>
                        <Icons.Sync size={18} spinning />
                        <span style={{ fontSize: "0.88rem", fontWeight: 600 }}>Streaming video from cloud...</span>
                    </div>
                )}

                {error ? (
                    <div className="quicklook-fallback" style={{ textAlign: "center", color: "#fff", maxWidth: 460 }}>
                        <Icons.FileVideo size={48} style={{ color: "#ef4444", marginBottom: "1rem" }} />
                        <h3 style={{ margin: "0 0 0.5rem" }}>Playback Notice</h3>
                        <p style={{ color: "#94a3b8", fontSize: "0.88rem", marginBottom: "1.25rem" }}>
                            {error}
                        </p>
                        {downloadUrl && (
                            <a className="primary button" href={downloadUrl} download>
                                <Icons.Download size={14} /> Download Video to Play Locally
                            </a>
                        )}
                    </div>
                ) : (
                    <video
                        ref={videoRef}
                        controls
                        autoPlay={false}
                        preload="auto"
                        src={url}
                        onWaiting={() => setBuffering(true)}
                        onPlaying={() => setBuffering(false)}
                        onCanPlay={() => setBuffering(false)}
                        onLoadedData={() => setBuffering(false)}
                        onLoadedMetadata={() => setBuffering(false)}
                        onError={(e) => {
                            console.error("Video playback error", e);
                            setBuffering(false);
                            setError("This video format or large stream could not be decoded by the browser. You can download it directly.");
                        }}
                        style={{
                            width: "100%",
                            maxWidth: "1150px",
                            maxHeight: "84vh",
                            borderRadius: "10px",
                            boxShadow: "0 15px 50px rgba(0, 0, 0, 0.7)",
                            outline: "none"
                        }}
                    />
                )}
            </div>
        </div>
    );
}

// -------------------------------------------------------------
// MAIN FORMAT-ADAPTIVE VIEWER COMPONENT
// -------------------------------------------------------------
export function Viewer({ item, back, refresh, act }) {
    const [view, setView] = useState({ type: "loading" }),
        [message, setMessage] = useState(""),
        [shareOpen, setShareOpen] = useState(false),
        [isFullscreen, setIsFullscreen] = useState(false);
    const viewerContainerRef = useRef(null);
    const path = "/office/resources/" + item.id;

    useEffect(() => {
        const abort = new AbortController();
        let url;
        send(path + "/view").catch(() => { });

        async function load() {
            const mime = item.mime || "";
            const itemName = item.name || "";

            // Audio & Video
            const isGoogleVid = mime === "application/vnd.google-apps.vid" || mime === "application/vnd.google-apps.video";
            const isStandardVideo =
                [
                    "video/mp4",
                    "video/webm",
                    "video/quicktime",
                    "video/x-msvideo",
                    "video/x-matroska",
                ].includes(mime) ||
                mime.startsWith("video/") ||
                /\.(mp4|webm|mov|mkv|avi|m4v|flv|wmv)$/i.test(itemName) ||
                /^(recording|video|zoom|meet)/i.test(itemName);

            if (isGoogleVid) {
                const embedUrl = item.gid
                    ? `https://drive.google.com/file/d/${item.gid}/preview`
                    : item.link || "";
                setView({
                    type: "embed-video",
                    url: embedUrl,
                    link: item.link || (item.gid ? `https://docs.google.com/videos/d/${item.gid}/edit` : ""),
                });
                return;
            }

            if (isStandardVideo) {
                setView({
                    type: "video",
                    url: origin + path + "/media",
                });
                return;
            }

            // Audio
            if (
                mime.startsWith("audio/") ||
                mime === "application/vnd.google-apps.audio" ||
                /\.(mp3|wav|ogg|m4a|aac|flac)$/i.test(itemName)
            ) {
                setView({
                    type: "audio",
                    url: origin + path + "/media",
                });
                return;
            }

            // Google Spreadsheet or Excel or CSV
            const isSpreadsheet =
                mime === "application/vnd.google-apps.spreadsheet" ||
                mime.includes("spreadsheet") ||
                mime.includes("excel") ||
                mime.includes("sheet") ||
                mime.includes("csv") ||
                /\.(xlsx|xls|csv|ods|tsv|xlsm|xlsb)$/i.test(itemName) ||
                [
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "application/vnd.ms-excel",
                    "text/csv",
                    "application/csv",
                    "application/vnd.oasis.opendocument.spreadsheet",
                ].includes(mime);

            // Google Docs, Presentations, Drawings, or regular PDFs
            const isGoogleDoc =
                mime === "application/vnd.google-apps.document" ||
                mime === "application/vnd.google-apps.presentation" ||
                mime === "application/vnd.google-apps.drawing";

            const isPdf = isGoogleDoc || mime === "application/pdf" || /\.pdf$/i.test(itemName);

            const isImage =
                [
                    "image/png",
                    "image/jpeg",
                    "image/webp",
                    "image/gif",
                    "image/avif",
                    "image/svg+xml",
                ].includes(mime) || /\.(png|jpe?g|webp|gif|avif|svg)$/i.test(itemName);

            const isText =
                mime.startsWith("text/") ||
                mime === "application/json" ||
                /\.(txt|json|md|py|js|html|css|yaml|yml|log)$/i.test(itemName);

            const type = isSpreadsheet
                ? "spreadsheet"
                : isPdf
                    ? "pdf"
                    : isImage
                        ? "image"
                        : isText
                            ? "text"
                            : "other";

            if (type === "other" || item.size > 80 * 1024 * 1024) {
                setView({ type: "other" });
                return;
            }

            // For Google Docs/Presentations, fetch PDF export.
            // For Spreadsheets, fetch content (Google Drive exports as .xlsx)!
            const endpoint = isGoogleDoc ? "/pdf" : "/content";
            const res = await request(path + endpoint, {
                raw: true,
                signal: abort.signal,
            });
            const bytes = new Uint8Array(await res.arrayBuffer());
            if (abort.signal.aborted) return;

            if (type === "image") {
                url = URL.createObjectURL(new Blob([bytes], { type: mime || "image/png" }));
            }

            setView({
                type,
                url,
                bytes: type === "pdf" || type === "spreadsheet" ? bytes : null,
                text:
                    type === "text"
                        ? new TextDecoder().decode(bytes.slice(0, 500000)) +
                        (bytes.length > 500000 ? "\n\n... [File preview truncated to 500 KB]" : "")
                        : "",
            });
        }

        load().catch((e) => {
            if (!abort.signal.aborted) setView({ type: "error", text: e.message });
        });

        return () => {
            abort.abort();
            if (url) URL.revokeObjectURL(url);
        };
    }, [item.id]);

    const shareUrl = linkTo(item.id);
    const shareTitle = item.name;

    const copyLink = async () => {
        try {
            await navigator.clipboard.writeText(shareUrl);
            setMessage("✓ Qx-Drive link copied to clipboard!");
            setTimeout(() => setMessage(""), 3500);
        } catch {
            setMessage("Copy link from address bar.");
        }
    };

    const shareWhatsApp = () => {
        const text = `Check out this file on Qx-Drive: ${shareTitle}\n${shareUrl}`;
        navigator.clipboard?.writeText(shareUrl).catch(() => { });
        window.open(`https://api.whatsapp.com/send?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
        setMessage("Opening WhatsApp (Link also copied to clipboard)!");
        setTimeout(() => setMessage(""), 3500);
    };

    const shareEmail = () => {
        const subject = `Qx-Drive: ${shareTitle}`;
        const body = `Hi,\n\nPlease find the shared file "${shareTitle}" on Qx-Drive here:\n${shareUrl}\n\nBest regards.`;
        navigator.clipboard?.writeText(shareUrl).catch(() => { });
        window.location.href = `mailto:?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
        setMessage("Email client opened (Link also copied to clipboard)!");
        setTimeout(() => setMessage(""), 3500);
    };

    const shareTeams = () => {
        navigator.clipboard?.writeText(shareUrl).catch(() => { });
        const teamsUrl = `https://teams.microsoft.com/share?href=${encodeURIComponent(shareUrl)}&msgText=${encodeURIComponent(`Check out this file on Qx-Drive: ${shareTitle}`)}`;
        window.open(teamsUrl, "_blank", "width=700,height=600,noopener,noreferrer");
        setMessage("Opening Microsoft Teams (Link also copied to clipboard)!");
        setTimeout(() => setMessage(""), 3500);
    };

    const toggleFullscreen = () => {
        if (!document.fullscreenElement) {
            viewerContainerRef.current?.requestFullscreen?.();
            setIsFullscreen(true);
        } else {
            document.exitFullscreen?.();
            setIsFullscreen(false);
        }
    };

    return (
        <main
            ref={viewerContainerRef}
            style={{
                display: "flex",
                flexDirection: "column",
                height: "100vh",
                width: "100vw",
                overflow: "hidden",
                background: "var(--bg, #f8fafc)"
            }}
        >
            {/* Top Unified Header */}
            <header style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "0.6rem 1.25rem",
                background: "var(--box, #ffffff)",
                borderBottom: "1px solid var(--border, #e2e8f0)",
                zIndex: 10,
                flexShrink: 0
            }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", minWidth: 0 }}>
                    <a className="button btn-sm" href={back} title="Back to Library">
                        <Icons.ArrowLeft size={15} /> Back
                    </a>

                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", minWidth: 0 }}>
                        <FileIcon item={item} size={20} />
                        <b style={{ fontSize: "0.98rem", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: "45vw" }}>
                            {item.name}
                        </b>
                        <span className="badge badge-published-selected" style={{ fontSize: "0.7rem", textTransform: "uppercase" }}>
                            {kind(item)}
                        </span>
                    </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    {/* Share Popover */}
                    <div style={{ position: "relative" }}>
                        <button
                            className="btn-secondary btn-sm"
                            onClick={() => setShareOpen(!shareOpen)}
                            title="Share options"
                        >
                            <Icons.Share size={14} /> Share
                        </button>

                        {shareOpen && (
                            <div
                                style={{
                                    position: "absolute",
                                    right: 0,
                                    top: "calc(100% + 6px)",
                                    background: "var(--box, #fff)",
                                    border: "1px solid var(--border, #e2e8f0)",
                                    borderRadius: "var(--radius, 8px)",
                                    boxShadow: "var(--shadow-lg, 0 10px 25px rgba(0,0,0,0.15))",
                                    padding: "0.5rem",
                                    zIndex: 50,
                                    minWidth: 180,
                                    display: "flex",
                                    flexDirection: "column",
                                    gap: "0.35rem"
                                }}
                                onClick={() => setShareOpen(false)}
                            >
                                <button className="btn-secondary btn-sm" style={{ justifyContent: "flex-start" }} onClick={copyLink}>
                                    <Icons.Share size={13} /> Copy Qx-Drive Link
                                </button>
                                <button className="btn-secondary btn-sm" style={{ justifyContent: "flex-start" }} onClick={shareWhatsApp}>
                                    Share on WhatsApp
                                </button>
                                <button className="btn-secondary btn-sm" style={{ justifyContent: "flex-start" }} onClick={shareEmail}>
                                    Share via Email
                                </button>
                                <button className="btn-secondary btn-sm" style={{ justifyContent: "flex-start" }} onClick={shareTeams}>
                                    Share on Teams
                                </button>
                            </div>
                        )}
                    </div>

                    {item.mime === "application/vnd.google-apps.vid" ? (
                        <a
                            className="primary button btn-sm"
                            href={item.link || (item.gid ? `https://docs.google.com/videos/d/${item.gid}/edit` : "#")}
                            target="_blank"
                            rel="noopener noreferrer"
                            title="Open in Google Vids"
                        >
                            <Icons.DriveBrand size={14} /> Open in Google Vids ↗
                        </a>
                    ) : (
                        <a className="primary button btn-sm" href={origin + path + "/content"} download title="Download resource">
                            <Icons.Download size={14} /> Download
                        </a>
                    )}

                    <button className="btn-secondary btn-sm" onClick={toggleFullscreen} title="Toggle Fullscreen">
                        {isFullscreen ? <Icons.Minimize size={14} /> : <Icons.Maximize size={14} />}
                    </button>
                </div>
            </header>

            {/* Notification Banner if active */}
            {message && (
                <div style={{
                    background: "var(--primary-light, #e0e7ff)",
                    color: "var(--primary, #4338ca)",
                    padding: "0.35rem 1rem",
                    fontSize: "0.84rem",
                    fontWeight: 600,
                    textAlign: "center",
                    borderBottom: "1px solid var(--primary-border, #c7d2fe)",
                    flexShrink: 0
                }}>
                    {message}
                </div>
            )}

            {/* Edge-to-Edge Adaptive Viewport Stage */}
            <section style={{ flex: 1, overflow: "hidden", display: "flex", flexDirection: "column", position: "relative" }}>
                {view.type === "loading" ? (
                    <div style={{ display: "grid", placeItems: "center", height: "100%", width: "100%", color: "var(--fg-muted)" }}>
                        <div style={{ textAlign: "center" }}>
                            <Icons.Sync size={36} spinning />
                            <p style={{ marginTop: "1rem", fontSize: "0.95rem", fontWeight: 600 }}>Opening resource from Qx-Drive...</p>
                        </div>
                    </div>
                ) : view.type === "spreadsheet" ? (
                    <SpreadsheetViewer bytes={view.bytes} filename={item.name} />
                ) : view.type === "pdf" ? (
                    <Pdf bytes={view.bytes} filename={item.name} />
                ) : view.type === "image" ? (
                    <ImageViewer url={view.url} filename={item.name} />
                ) : view.type === "text" ? (
                    <TextViewer text={view.text} filename={item.name} />
                ) : view.type === "video" ? (
                    <VideoViewer
                        url={view.url}
                        filename={item.name}
                        downloadUrl={`${origin}/office/resources/${item.id}/content`}
                    />
                ) : view.type === "embed-video" ? (
                    <div style={{ flex: 1, display: "flex", flexDirection: "column", background: "#090d16", position: "relative" }}>
                        <iframe
                            src={view.url}
                            style={{ flex: 1, width: "100%", height: "100%", border: "none" }}
                            allow="autoplay; fullscreen"
                            title={item.name}
                        />
                    </div>
                ) : view.type === "audio" ? (
                    <div style={{ flex: 1, display: "grid", placeItems: "center", background: "var(--bg-subtle)" }}>
                        <div style={{ background: "var(--box)", padding: "2.5rem", borderRadius: "var(--radius-lg)", boxShadow: "var(--shadow-lg)", textAlign: "center" }}>
                            <Icons.FileAudio size={48} style={{ color: "var(--primary)", marginBottom: "1rem" }} />
                            <h3 style={{ margin: "0 0 1rem" }}>{item.name}</h3>
                            <audio controls src={view.url} style={{ width: "min(400px, 80vw)" }} />
                        </div>
                    </div>
                ) : (
                    <div style={{ flex: 1, display: "grid", placeItems: "center", padding: "2rem" }}>
                        <div className="empty" style={{ maxWidth: 480 }}>
                            <div className="empty-icon-wrap"><Icons.File size={36} /></div>
                            <h2>Native Application Preview</h2>
                            <p>{view.text || "This file type can be opened in its native desktop app after downloading."}</p>
                            <a className="primary button" href={origin + path + "/content"} download>
                                <Icons.Download size={16} /> Download File
                            </a>
                        </div>
                    </div>
                )}
            </section>
        </main>
    );
}

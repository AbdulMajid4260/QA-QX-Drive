import React, { useState, useEffect, useRef } from "react";
import { send } from "./api";
import { Icons } from "./Icons";

export function StickyNoteWidget({ notes = [], onRefresh, isOpen, onClose }) {
    const activeNote = notes[0] || null;
    const [text, setText] = useState(activeNote?.text || "");
    const [saved, setSaved] = useState(true);
    const saveTimer = useRef(null);

    useEffect(() => {
        if (activeNote) {
            setText(activeNote.text);
        }
    }, [activeNote?.id, activeNote?.text]);

    const handleTextChange = (e) => {
        const val = e.target.value;
        setText(val);
        setSaved(false);
        if (saveTimer.current) clearTimeout(saveTimer.current);
        saveTimer.current = setTimeout(async () => {
            try {
                if (activeNote) {
                    await send("/api/notes/" + activeNote.id, { text: val, version: activeNote.version });
                } else if (val.trim()) {
                    await send("/api/notes", { text: val });
                }
                setSaved(true);
                if (onRefresh) onRefresh();
            } catch (err) {
                console.error("Failed to auto-save sticky note", err);
            }
        }, 800);
    };

    const handleNewNote = async () => {
        if (saveTimer.current) clearTimeout(saveTimer.current);
        if (text.trim() && !activeNote) {
            await send("/api/notes", { text });
        }
        setText("");
        setSaved(true);
        if (onRefresh) onRefresh();
    };

    if (!isOpen) return null;

    return (
        <div className="Qx-sticky-note-floating">
            <div className="Qx-sticky-note-header">
                <button
                    className="Qx-sticky-btn"
                    onClick={handleNewNote}
                    title="New note"
                    aria-label="New note"
                >
                    <Icons.Plus size={14} />
                </button>
                <span className="Qx-sticky-title">
                    Sticky Note {saved ? "" : "· Saving..."}
                </span>
                <button
                    className="Qx-sticky-btn"
                    onClick={onClose}
                    title="Close"
                    aria-label="Close"
                >
                    <Icons.X size={14} />
                </button>
            </div>
            <textarea
                className="Qx-sticky-textarea"
                placeholder="Write your note here... It auto-saves."
                value={text}
                onChange={handleTextChange}
                maxLength={5000}
                autoFocus
            />
        </div>
    );
}

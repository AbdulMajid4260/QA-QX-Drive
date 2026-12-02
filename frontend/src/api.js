export const origin = (import.meta.env.VITE_API_ORIGIN || "").replace(
  /\/$/,
  "",
);
let token;
export function csrf() {
  return token;
}
export async function request(path, { data, form, account, raw, signal } = {}) {
  const headers = {};
  const method = data !== undefined || form ? "POST" : "GET";
  if (method === "POST") headers["X-CSRFToken"] = token;
  if (account) headers["X-Qx-Drive"] = String(account);
  if (data !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(origin + path, {
    method,
    headers,
    credentials: "include",
    signal,
    body: form || JSON.stringify(data),
  });
  if (!res.ok) {
    const msg = await res.json().catch(() => ({}));
    throw new Error(
      msg.error || "Request failed (" + res.status + "). Please try again.",
    );
  }
  if (raw) return res;
  const result = await res.json();
  if (result.csrf) token = result.csrf;
  return result;
}
export const send = (path, data = {}) => request(path, { data });
export const linkTo = (id) =>
  location.origin + location.pathname + "#/item/" + id;
export const kind = (item) => {
  if (!item) return "Document";
  if (item.folder || item.mime === "application/vnd.google-apps.folder") return "Folder";

  const mime = (item.mime || "").toLowerCase();
  const name = (item.name || "").toLowerCase();

  // 1. Video / Recording
  if (
    mime.startsWith("video/") ||
    mime === "application/vnd.google-apps.vid" ||
    mime === "application/vnd.google-apps.video" ||
    mime === "application/x-matroska" ||
    mime === "video/quicktime" ||
    mime === "video/x-msvideo" ||
    /\.(mp4|mkv|mov|avi|webm|flv|wmv|m4v|3gp|ts|mts)$/i.test(name) ||
    /^(recording|video|zoom|meet)/i.test(name)
  ) {
    return "Recording";
  }

  // 2. Spreadsheet / Excel / CSV
  if (
    mime.includes("spreadsheet") ||
    mime.includes("excel") ||
    mime.includes("sheet") ||
    mime.includes("csv") ||
    mime === "application/vnd.ms-excel" ||
    mime === "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" ||
    mime === "application/vnd.oasis.opendocument.spreadsheet" ||
    mime === "text/csv" ||
    mime === "application/csv" ||
    /\.(xlsx|xls|csv|tsv|ods|xlsm|xlsb)$/i.test(name) ||
    /spreadsheet/i.test(name)
  ) {
    return "Spreadsheet";
  }

  // 3. Audio
  if (
    mime.startsWith("audio/") ||
    mime === "application/vnd.google-apps.audio" ||
    /\.(mp3|wav|ogg|m4a|aac|flac|wma)$/i.test(name)
  ) {
    return "Audio";
  }

  // 4. Image
  if (
    mime.startsWith("image/") ||
    mime === "application/vnd.google-apps.photo" ||
    mime === "application/vnd.google-apps.drawing" ||
    /\.(png|jpe?g|webp|gif|svg|bmp|ico|tiff|avif)$/i.test(name)
  ) {
    return "Image";
  }

  // 5. PDF
  if (
    mime.includes("pdf") ||
    /\.pdf$/i.test(name)
  ) {
    return "PDF";
  }

  // 6. Presentation / Slides
  if (
    mime.includes("presentation") ||
    mime.includes("powerpoint") ||
    /\.(pptx|ppt|key|odp)$/i.test(name)
  ) {
    return "Presentation";
  }

  // 7. General Document (Word, Google Docs, Text, etc.)
  return "Document";
};

export function formatSize(bytes) {
  if (!bytes || isNaN(bytes)) return "";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + " MB";
  return (bytes / (1024 * 1024 * 1024)).toFixed(1) + " GB";
}

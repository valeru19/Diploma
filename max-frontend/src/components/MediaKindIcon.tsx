/**
 * Иконка типа вложения (фото, видео, аудио, документ) — SVG вместо emoji.
 */

import type { MediaUploadKind } from "@/lib/mediaLimits";

type MediaKindIconProps = {
  /** max_upload_type с API или подпись «Фото» / «Видео» из mediaKindLabel. */
  kind: string;
  size?: number;
  className?: string;
};

function normalizeKind(kind: string): MediaUploadKind | "unknown" {
  switch (kind) {
    case "image":
    case "Фото":
      return "image";
    case "video":
    case "Видео":
      return "video";
    case "audio":
    case "Аудио":
      return "audio";
    case "file":
    case "Файл":
      return "file";
    default:
      return "unknown";
  }
}

function ImageIcon() {
  return (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" ry="2" />
      <circle cx="9" cy="11" r="2" />
      <path d="M21 17l-5-5-4 4-2-2-5 5" />
    </>
  );
}

function VideoIcon() {
  return (
    <>
      <rect x="3" y="6" width="18" height="12" rx="2" ry="2" />
      <path d="M11 10l5 3-5 3V10z" fill="currentColor" stroke="none" />
    </>
  );
}

function AudioIcon() {
  return (
    <>
      <path d="M11 6v11a3 3 0 1 0 2-2.83" />
      <path d="M11 6l5-2v8l-5-2" />
    </>
  );
}

function FileIcon() {
  return (
    <>
      <path d="M8 4h8l4 4v12a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" />
      <path d="M16 4v4h4" />
      <path d="M9 13h6M9 17h4" />
    </>
  );
}

function UnknownIcon() {
  return <path d="M8 6h8M8 12h8M8 18h5" />;
}

export function MediaKindIcon({ kind, size = 18, className }: MediaKindIconProps) {
  const normalized = normalizeKind(kind);

  return (
    <span className={className ? `media-kind-icon ${className}` : "media-kind-icon"} aria-hidden>
      <svg
        className="media-kind-icon__svg"
        viewBox="0 0 24 24"
        width={size}
        height={size}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {normalized === "image" && <ImageIcon />}
        {normalized === "video" && <VideoIcon />}
        {normalized === "audio" && <AudioIcon />}
        {normalized === "file" && <FileIcon />}
        {normalized === "unknown" && <UnknownIcon />}
      </svg>
    </span>
  );
}

import { useState } from "react";
import type { WeddingPhotoAsset } from "../constants/imagery";

interface EditorialPhotoProps {
  photo: WeddingPhotoAsset;
  className?: string;
  aspectClassName?: string;
  priority?: boolean;
  showCaption?: boolean;
  overlayClassName?: string;
}

export function EditorialPhoto({
  photo,
  className = "",
  aspectClassName = "aspect-[4/3]",
  priority = false,
  showCaption = false,
  overlayClassName,
}: EditorialPhotoProps) {
  const [failed, setFailed] = useState(false);

  return (
    <figure
      className={`relative overflow-hidden rounded-sm border border-[#DFD2BC] bg-gradient-to-br from-[#6B1F32] via-[#531726] to-[#36111B] ${aspectClassName} ${className}`}
    >
      {!failed ? (
        <img
          src={photo.url}
          alt={photo.alt}
          loading={priority ? "eager" : "lazy"}
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
          style={{ objectPosition: photo.objectPosition ?? "50% 50%" }}
          className="h-full w-full object-cover"
        />
      ) : (
        <div
          aria-label={photo.alt}
          className="flex h-full w-full flex-col items-center justify-center p-6 text-center text-[#F8F4EC]/90"
        >
          <span className="font-display text-lg italic text-[#D9C39E]">
            ShaadiSmart Atelier
          </span>
          <span className="mt-1 text-xs text-[#F8F4EC]/75">
            {photo.caption}
          </span>
        </div>
      )}

      {/* Subtle inner stationery hairline frame */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-2 border border-[#F8F4EC]/25"
      />

      {overlayClassName ? (
        <div
          aria-hidden="true"
          className={`pointer-events-none absolute inset-0 ${overlayClassName}`}
        />
      ) : null}

      {showCaption && (
        <figcaption className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#241614]/85 via-[#241614]/45 to-transparent px-4 pb-3 pt-8 text-[11px] tracking-wide text-[#F8F4EC]">
          {photo.caption}
        </figcaption>
      )}
    </figure>
  );
}

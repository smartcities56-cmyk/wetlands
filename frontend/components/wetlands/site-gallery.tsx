import { Camera } from "lucide-react";
import Image from "next/image";

import type { SiteImage } from "@/lib/data/site-images";

/** Frame shape for the lead photo: the file's own shape, kept between 3:2 and 12:5. */
function leadAspect(image: SiteImage) {
  if (!image.width || !image.height) return "16 / 9";
  const ratio = Math.min(Math.max(image.width / image.height, 1.5), 2.4);
  return String(ratio.toFixed(3));
}

function creditText(credit: string) {
  return credit.startsWith("Photo") ? credit : `Photo: ${credit}`;
}

/** Lead photograph of a site profile, shown above the site description. */
export function SiteHero({ image, eager = true }: { image: SiteImage; eager?: boolean }) {
  return (
    <figure className="overflow-hidden rounded-md border border-border bg-card shadow-sm">
      <div className="relative w-full bg-muted" style={{ aspectRatio: leadAspect(image) }}>
        <Image
          src={image.src}
          alt={image.alt}
          fill
          // Near the top of the page: load it straight away (priority is deprecated in Next 16).
          loading={eager ? "eager" : "lazy"}
          fetchPriority={eager ? "high" : "auto"}
          sizes="(min-width: 1280px) 52rem, (min-width: 1024px) 60vw, 100vw"
          className="object-cover"
        />
      </div>
      {image.credit ? (
        <figcaption className="flex items-center gap-2 border-t border-border px-4 py-2 text-xs text-muted-foreground">
          <Camera className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="truncate">{creditText(image.credit)}</span>
        </figcaption>
      ) : null}
    </figure>
  );
}

/** Further photographs of a site, as an even strip of thumbnails. */
export function SiteGallery({ images, siteName }: { images: SiteImage[]; siteName: string }) {
  if (images.length === 0) return null;
  return (
    <ul
      aria-label={`More photographs of ${siteName}`}
      className="grid grid-cols-2 gap-3 sm:grid-cols-3"
    >
      {images.map((image) => (
        <li key={image.src}>
          <figure className="group overflow-hidden rounded-md border border-border bg-card shadow-xs">
            <div className="relative aspect-3/2 overflow-hidden bg-muted">
              <Image
                src={image.src}
                alt={image.alt}
                fill
                sizes="(min-width: 640px) 17rem, 50vw"
                className="object-cover transition-transform duration-500 group-hover:scale-[1.03] motion-reduce:transition-none"
              />
            </div>
            {image.credit ? (
              <figcaption className="truncate px-2.5 py-1.5 text-[11px] text-muted-foreground">
                {creditText(image.credit)}
              </figcaption>
            ) : null}
          </figure>
        </li>
      ))}
    </ul>
  );
}

import fs from "node:fs";
import path from "node:path";

import { siteIntros } from "@/config/site-intros";
import { wetlandSlides } from "@/config/wetland-slides";

export type SiteImage = {
  src: string;
  alt: string;
  credit: string | null;
  /** Pixel size read from the file header; null when the format is not recognised. */
  width: number | null;
  height: number | null;
};

const IMAGE_EXT = /\.(jpe?g|png|webp|avif)$/i;
const PUBLIC_DIR = path.join(process.cwd(), "public");
const SITES_DIR = path.join(PUBLIC_DIR, "images", "sites");

function readCredits(dir: string): Record<string, string> {
  try {
    return JSON.parse(fs.readFileSync(path.join(dir, "credits.json"), "utf8"));
  } catch {
    return {};
  }
}

/** Width and height from a PNG or JPEG header, without decoding the image. */
function imageSize(file: string): { width: number; height: number } | null {
  let buf: Buffer;
  try {
    buf = fs.readFileSync(file);
  } catch {
    return null;
  }
  // PNG: IHDR holds width and height at bytes 16-23.
  if (buf.length > 24 && buf.readUInt32BE(0) === 0x89504e47) {
    return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
  }
  // JPEG: walk the segments to the first start-of-frame marker.
  if (buf.length > 4 && buf[0] === 0xff && buf[1] === 0xd8) {
    let i = 2;
    while (i + 9 < buf.length) {
      if (buf[i] !== 0xff) {
        i++;
        continue;
      }
      const marker = buf[i + 1];
      if (marker === 0xff) {
        i++;
        continue;
      }
      if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd9)) {
        i += 2;
        continue;
      }
      const isFrame =
        marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc;
      if (isFrame) {
        return { width: buf.readUInt16BE(i + 7), height: buf.readUInt16BE(i + 5) };
      }
      i += 2 + buf.readUInt16BE(i + 2);
    }
  }
  return null;
}

function withSize(src: string, alt: string, credit: string | null): SiteImage {
  const size = imageSize(path.join(PUBLIC_DIR, decodeURIComponent(src)));
  return { src, alt, credit, width: size?.width ?? null, height: size?.height ?? null };
}

/**
 * Photographs for one Ramsar Site: files in public/images/sites/<id>/ (see the
 * README there), followed by any homepage carousel image tied to the site.
 * Read at build time; pages are statically generated.
 */
export function getSiteImages(id: number, siteName: string): SiteImage[] {
  const dir = path.join(SITES_DIR, String(id));
  let files: string[] = [];
  try {
    files = fs
      .readdirSync(dir)
      .filter((f) => IMAGE_EXT.test(f))
      .sort();
  } catch {
    // No folder yet for this site.
  }
  const credits = readCredits(dir);
  const intro = siteIntros[id];
  const images: SiteImage[] = files.map((file, i) => {
    const src = `/images/sites/${id}/${encodeURIComponent(file)}`;
    // The climate-page introduction carries a written description of its photo.
    const fromIntro = intro?.image === `/images/sites/${id}/${file}` ? intro : undefined;
    const alt = fromIntro?.alt ?? `${siteName}, photograph ${i + 1}`;
    return withSize(src, alt, credits[file] ?? fromIntro?.credit ?? null);
  });

  for (const slide of wetlandSlides) {
    if (slide.ramsarId === id) {
      images.push(withSize(slide.image, slide.alt, slide.credit));
    }
  }
  return images;
}

import { connection } from "next/server";

import { getDownload } from "@/lib/data/downloads";

/** GET /datasets/download/<dataset>.<csv|json>: a published dataset as a file. */
export async function GET(_request: Request, ctx: RouteContext<"/datasets/download/[file]">) {
  // Read per request: datasets can be published at any time from the admin area.
  await connection();
  const { file } = await ctx.params;
  const dot = file.lastIndexOf(".");
  const download = dot > 0 ? await getDownload(file.slice(0, dot), file.slice(dot + 1)) : null;
  if (!download) {
    return new Response("Dataset not found.", { status: 404 });
  }
  return new Response(download.body, {
    headers: {
      "Content-Type": download.contentType,
      "Content-Disposition": `attachment; filename="${download.filename}"`,
      "Cache-Control": "no-store",
    },
  });
}

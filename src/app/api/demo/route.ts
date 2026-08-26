import { NextResponse } from "next/server";
import { readFile } from "node:fs/promises";
import path from "node:path";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const id = new URL(request.url).searchParams.get("id") || "demo";
  const root = process.cwd();
  const samples = path.join(root, "samples");

  if (id === "demo") {
    const meta = JSON.parse(await readFile(path.join(samples, "demo-hct.json"), "utf8"));
    const jpg = await readFile(path.join(samples, "demo-hct.jpg"));
    const tif = await readFile(path.join(samples, "demo-hct.tif"));
    const ref = await readFile(path.join(samples, "4596.txt"));
    return NextResponse.json({
      ...meta,
      kind: "synthetic",
      jpgBase64: jpg.toString("base64"),
      tifBase64: tif.toString("base64"),
      refText: ref.toString("latin1"),
      tifName: "demo-hct.tif",
      refName: "4596.txt",
    });
  }

  const howtek = path.join(samples, "howtek-4596");
  const index = JSON.parse(await readFile(path.join(howtek, "scans.json"), "utf8"));
  const entry = index[id];
  if (!entry) {
    return NextResponse.json({ error: `Unknown sample ${id}` }, { status: 404 });
  }
  const jpg = await readFile(path.join(howtek, `${id}.jpg`));
  const tif = await readFile(path.join(root, entry.file));
  const ref = await readFile(path.join(howtek, "4596.txt"));
  const payload: Record<string, unknown> = {
    kind: "howtek",
    serial: "4596",
    width: entry.width,
    height: entry.height,
    corners: entry.corners,
    scanner: entry.scanner,
    dateTime: entry.dateTime,
    bitDepth: entry.bitDepth,
    software: entry.software,
    legacyIcc: entry.legacyIcc,
    jpgBase64: jpg.toString("base64"),
    tifBase64: tif.toString("base64"),
    refText: ref.toString("latin1"),
    tifName: `${id}.tif`,
    refName: "4596.txt",
    note: "Howtek Colormax D 5404 drum scan via SilverFast. Handles sit on the cyan crop arrows / L-bracket vertices; nudge if needed before building.",
  };
  if (entry.legacyIcc) {
    const icc = await readFile(path.join(howtek, entry.legacyIcc));
    payload.legacyIccName = path.basename(entry.legacyIcc);
    payload.legacyIccBase64 = icc.toString("base64");
  }
  return NextResponse.json(payload);
}

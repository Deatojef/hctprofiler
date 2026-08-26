import { NextResponse } from "next/server";
import { readFile } from "node:fs/promises";
import path from "node:path";

export const dynamic = "force-dynamic";

export async function GET() {
  const samples = path.join(process.cwd(), "samples");
  const meta = JSON.parse(await readFile(path.join(samples, "demo-hct.json"), "utf8"));
  const jpg = await readFile(path.join(samples, "demo-hct.jpg"));
  const tif = await readFile(path.join(samples, "demo-hct.tif"));
  const ref = await readFile(path.join(samples, "4596.txt"));
  return NextResponse.json({
    ...meta,
    jpgBase64: jpg.toString("base64"),
    tifBase64: tif.toString("base64"),
    refText: ref.toString("latin1"),
    tifName: "demo-hct.tif",
    refName: "4596.txt",
  });
}

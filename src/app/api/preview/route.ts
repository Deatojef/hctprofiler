import { NextResponse } from "next/server";
import { spawn } from "node:child_process";
import { readFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { writeFile, mkdtemp } from "node:fs/promises";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const form = await request.formData();
  const scan = form.get("scan");
  if (!(scan instanceof File)) {
    return NextResponse.json({ error: "Missing scan" }, { status: 400 });
  }
  const workdir = await mkdtemp(path.join(os.tmpdir(), "hctprev-"));
  const input = path.join(workdir, "in.tif");
  const output = path.join(workdir, "preview.jpg");
  await writeFile(input, Buffer.from(await scan.arrayBuffer()));

  const script = `
from PIL import Image
im = Image.open(${JSON.stringify(input)})
im = im.convert("RGB")
ow, oh = im.size
disp = im.copy()
disp.thumbnail((1600, 1200))
disp.save(${JSON.stringify(output)}, "JPEG", quality=88)
print(ow, oh, disp.size[0], disp.size[1])
`;
  const result = await new Promise<{ code: number; stdout: string; stderr: string }>((resolve, reject) => {
    const child = spawn("python3", ["-c", script]);
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (c) => (stdout += c.toString()));
    child.stderr.on("data", (c) => (stderr += c.toString()));
    child.on("error", reject);
    child.on("close", (code) => resolve({ code: code ?? 1, stdout, stderr }));
  });
  if (result.code !== 0) {
    return NextResponse.json({ error: result.stderr || "Could not read that TIFF." }, { status: 400 });
  }
  const jpeg = await readFile(output);
  const [origWidth, origHeight, width, height] = result.stdout.trim().split(/\s+/).map(Number);
  return NextResponse.json({
    width,
    height,
    origWidth,
    origHeight,
    jpegBase64: jpeg.toString("base64"),
  });
}

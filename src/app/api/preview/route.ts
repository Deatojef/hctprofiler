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
import json, sys
sys.path.insert(0, ${JSON.stringify(path.join(process.cwd(), "engine"))})
from sample_scan import load_rgb_image
from find_corners import find_crop_corners
from PIL import Image
import numpy as np
rgb = load_rgb_image(${JSON.stringify(input)})
oh, ow = rgb.shape[:2]
disp = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
disp.thumbnail((1600, 1200))
disp.save(${JSON.stringify(output)}, "JPEG", quality=88)
corners = []
try:
    corners = find_crop_corners(rgb)
except Exception:
    pass
print(json.dumps({"ow": ow, "oh": oh, "w": disp.size[0], "h": disp.size[1], "corners": corners}))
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
  let parsed: { ow: number; oh: number; w: number; h: number; corners: number[][] };
  try {
    parsed = JSON.parse(result.stdout.trim());
  } catch {
    return NextResponse.json({ error: result.stderr || "Could not read that TIFF." }, { status: 400 });
  }
  return NextResponse.json({
    width: parsed.w,
    height: parsed.h,
    origWidth: parsed.ow,
    origHeight: parsed.oh,
    corners: parsed.corners,
    jpegBase64: jpeg.toString("base64"),
  });
}

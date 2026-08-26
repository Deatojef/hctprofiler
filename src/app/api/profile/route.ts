import { NextResponse } from "next/server";
import { spawn } from "node:child_process";
import { mkdtemp, readFile, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

export const runtime = "nodejs";
export const maxDuration = 120;
export const dynamic = "force-dynamic";

const ROOT = process.cwd();

function runPython(args: string[], cwd = ROOT): Promise<{ code: number; stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const child = spawn("python3", args, { cwd, env: process.env });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => resolve({ code: code ?? 1, stdout, stderr }));
  });
}

export async function POST(request: Request) {
  const form = await request.formData();
  const scan = form.get("scan");
  const ref = form.get("ref");
  const baseline = form.get("baseline");
  const corners = String(form.get("corners") || "");
  const description = String(form.get("description") || "");
  if (!(scan instanceof File) || !(ref instanceof File)) {
    return NextResponse.json({ ok: false, error: "Choose both a TIFF scan and the HCT reference file." }, { status: 400 });
  }

  const workdir = await mkdtemp(path.join(os.tmpdir(), "hctui-"));
  const scanPath = path.join(workdir, scan.name.replace(/[^\w.-]+/g, "_") || "scan.tif");
  const refPath = path.join(workdir, ref.name.replace(/[^\w.-]+/g, "_") || "reference.txt");
  const iccPath = path.join(workdir, "profile.icc");
  await writeFile(scanPath, Buffer.from(await scan.arrayBuffer()));
  await writeFile(refPath, Buffer.from(await ref.arrayBuffer()));
  const args = [
    path.join(ROOT, "engine", "hct_profile.py"),
    "profile",
    "--scan",
    scanPath,
    "--ref",
    refPath,
    "--corners",
    corners,
    "--out",
    iccPath,
    "--workdir",
    workdir,
    "--overlay",
    ...(description ? ["--description", description] : []),
  ];
  if (baseline instanceof File && baseline.size > 0) {
    const baselinePath = path.join(workdir, baseline.name.replace(/[^\w.-]+/g, "_") || "baseline.icc");
    await writeFile(baselinePath, Buffer.from(await baseline.arrayBuffer()));
    args.push("--baseline", baselinePath);
  }

  const result = await runPython(args);

  let payload: Record<string, unknown> = {};
  try {
    payload = JSON.parse(result.stdout);
  } catch {
    return NextResponse.json(
      { ok: false, error: result.stderr || result.stdout || "The profiler returned unreadable output." },
      { status: 500 },
    );
  }

  if (!payload.ok) {
    return NextResponse.json(payload, { status: 400 });
  }

  const icc = await readFile(String(payload.iccPath || iccPath));
  return NextResponse.json({
    ...payload,
    iccBase64: icc.toString("base64"),
    stderr: result.stderr.slice(-2000),
  });
}

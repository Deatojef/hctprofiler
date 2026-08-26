import { NextResponse } from "next/server";
import { spawn } from "node:child_process";
import { mkdtemp, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

export const runtime = "nodejs";

export async function POST(request: Request) {
  const form = await request.formData();
  const ref = form.get("ref");
  if (!(ref instanceof File)) {
    return NextResponse.json({ error: "Missing reference file" }, { status: 400 });
  }
  const workdir = await mkdtemp(path.join(os.tmpdir(), "hctref-"));
  const refPath = path.join(workdir, "ref.txt");
  await writeFile(refPath, Buffer.from(await ref.arrayBuffer()));
  const result = await new Promise<{ code: number; stdout: string; stderr: string }>((resolve, reject) => {
    const child = spawn("python3", [path.join(process.cwd(), "engine", "hct_profile.py"), "parse", refPath]);
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (c) => (stdout += c.toString()));
    child.stderr.on("data", (c) => (stderr += c.toString()));
    child.on("error", reject);
    child.on("close", (code) => resolve({ code: code ?? 1, stdout, stderr }));
  });
  try {
    return NextResponse.json(JSON.parse(result.stdout));
  } catch {
    return NextResponse.json({ error: result.stderr || "Could not parse that reference file." }, { status: 400 });
  }
}

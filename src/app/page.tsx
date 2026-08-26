"use client";

import { useCallback, useMemo, useRef, useState } from "react";

type Corner = { x: number; y: number };
type OverlayPatch = { id: string; polygon: number[][]; center: number[] };
type DeltaEFit = { peakDeltaE: number | null; avgDeltaE: number | null; rmsDeltaE?: number | null };
type ProfileResult = {
  ok: boolean;
  error?: string;
  metadata?: {
    serial: string | null;
    measureDate: string | null;
    mediaManufacturer: string | null;
    mediaCode: string | null;
    mediaType: string | null;
    mediaSize: string | null;
    patchCount: number;
  };
  quality?: {
    patchCount: number;
    clippedCount: number;
    clippedIds: string[];
    warnings: string[];
    rgbMin: number[];
    rgbMax: number[];
  };
  fit?: DeltaEFit;
  baseline?: {
    baselinePath?: string;
    newVsReference?: DeltaEFit;
    baselineVsReference?: DeltaEFit;
    newVsBaseline?: DeltaEFit;
  };
  description?: string;
  iccBase64?: string;
  overlay?: OverlayPatch[];
  colprofLog?: string;
  profcheckLog?: string;
};

const HOWTEK_SAMPLES = [
  { id: "HCT-08132016", label: "Howtek 2016", busy: "Loading Howtek 2016 scan…" },
  { id: "HCT_Target_07082015", label: "Howtek 2015", busy: "Loading Howtek 2015 scan…" },
  { id: "Hutchcolor073210", label: "Howtek 2010", busy: "Loading Howtek 2010 scan…" },
];

const LABELS = ["Top left", "Top right", "Bottom right", "Bottom left"];

function base64ToBlob(b64: string, type: string) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type });
}

export default function Home() {
  const [scanFile, setScanFile] = useState<File | null>(null);
  const [refFile, setRefFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<{
    url: string;
    width: number;
    height: number;
    origWidth: number;
    origHeight: number;
  } | null>(null);
  const [corners, setCorners] = useState<Corner[] | null>(null);
  const [activeCorner, setActiveCorner] = useState<number | null>(null);
  const [refMeta, setRefMeta] = useState<ProfileResult["metadata"] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ProfileResult | null>(null);
  const [description, setDescription] = useState("HCT scanner profile");
  const [baselineFile, setBaselineFile] = useState<File | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);

  const onScan = async (file: File) => {
    setScanFile(file);
    setResult(null);
    setError(null);
    setBaselineFile(null);
    setBusy("Reading TIFF…");
    try {
      const body = new FormData();
      body.set("scan", file);
      const res = await fetch("/api/preview", { method: "POST", body });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Could not preview TIFF");
      const url = URL.createObjectURL(base64ToBlob(data.jpegBase64, "image/jpeg"));
      setPreview({
        url,
        width: data.width,
        height: data.height,
        origWidth: data.origWidth,
        origHeight: data.origHeight,
      });
      if (Array.isArray(data.corners) && data.corners.length === 4) {
        setCorners(data.corners.map((pt: number[]) => ({ x: pt[0], y: pt[1] })));
      } else {
        setCorners(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview failed");
    } finally {
      setBusy(null);
    }
  };

  const onRef = async (file: File) => {
    setRefFile(file);
    setResult(null);
    const body = new FormData();
    body.set("ref", file);
    const res = await fetch("/api/reference", { method: "POST", body });
    const data = await res.json();
    if (!res.ok) {
      setError(data.error || "Could not parse the reference file");
      setRefMeta(null);
      return;
    }
    setRefMeta(data);
    if (data.serial) setDescription(`HCT ${data.serial} scanner profile`);
    setError(null);
  };

  const loadSample = async (id: string, label: string) => {
    setBusy(label);
    setError(null);
    try {
      const res = await fetch(`/api/demo?id=${encodeURIComponent(id)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Could not load sample");
      const tif = new File([base64ToBlob(data.tifBase64, "image/tiff")], data.tifName, { type: "image/tiff" });
      const ref = new File([new Blob([data.refText], { type: "text/plain" })], data.refName, { type: "text/plain" });
      setScanFile(tif);
      setRefFile(ref);
      if (data.legacyIccBase64) {
        setBaselineFile(
          new File([base64ToBlob(data.legacyIccBase64, "application/vnd.iccprofile")], data.legacyIccName || "legacy.icc", {
            type: "application/vnd.iccprofile",
          }),
        );
      } else {
        setBaselineFile(null);
      }
      setRefMeta({
        serial: data.serial || "4596",
        measureDate: data.dateTime || "18-Mar-09",
        mediaManufacturer: "FUJI",
        mediaCode: "RVP",
        mediaType: "TRANSMISSION",
        mediaSize: "4x5",
        patchCount: 528,
      });
      setDescription(
        data.kind === "howtek"
          ? `HCT 4596 Howtek Colormax ${data.dateTime || ""}`.trim()
          : `HCT ${data.serial} scanner profile`,
      );
      const url = URL.createObjectURL(base64ToBlob(data.jpgBase64, "image/jpeg"));
      setPreview({ url, width: data.width, height: data.height, origWidth: data.width, origHeight: data.height });
      setCorners(data.corners.map((pt: number[]) => ({ x: pt[0], y: pt[1] })));
      setResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the sample");
    } finally {
      setBusy(null);
    }
  };

  const loadDemo = () => loadSample("demo", "Loading synthetic HCT…");

  const clientToImage = (event: React.PointerEvent<HTMLDivElement>): Corner | null => {
    const img = imgRef.current;
    if (!img || !preview) return null;
    const rect = img.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * preview.width;
    const y = ((event.clientY - rect.top) / rect.height) * preview.height;
    const sx = preview.origWidth / preview.width;
    const sy = preview.origHeight / preview.height;
    return {
      x: Math.min(preview.origWidth, Math.max(0, x * sx)),
      y: Math.min(preview.origHeight, Math.max(0, y * sy)),
    };
  };

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const point = clientToImage(event);
    if (!point || !preview) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    if (!corners) {
      setCorners([point]);
      return;
    }
    if (corners.length < 4) {
      setCorners([...corners, point]);
      return;
    }
    let best = 0;
    let bestD = Infinity;
    corners.forEach((c, i) => {
      const d = (c.x - point.x) ** 2 + (c.y - point.y) ** 2;
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    });
    const next = corners.slice();
    next[best] = point;
    setCorners(next);
    setActiveCorner(best);
  };

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (activeCorner === null || !corners) return;
    const point = clientToImage(event);
    if (!point) return;
    const next = corners.slice();
    next[activeCorner] = point;
    setCorners(next);
  };

  const build = useCallback(async () => {
    if (!scanFile || !refFile || !corners || corners.length !== 4) {
      setError("Select the scan, the matching reference file, and mark all four crop corners.");
      return;
    }
    setBusy("Sampling patches and building ICC…");
    setError(null);
    setResult(null);
    const body = new FormData();
    body.set("scan", scanFile);
    body.set("ref", refFile);
    body.set("corners", corners.flatMap((c) => [c.x, c.y]).join(" "));
    body.set("description", description);
    if (baselineFile) body.set("baseline", baselineFile);
    try {
      const res = await fetch("/api/profile", { method: "POST", body });
      const data = (await res.json()) as ProfileResult;
      if (!res.ok || !data.ok) throw new Error(data.error || "Profile build failed");
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Profile build failed");
    } finally {
      setBusy(null);
    }
  }, [scanFile, refFile, corners, description, baselineFile]);

  const downloadIcc = () => {
    if (!result?.iccBase64) return;
    const blob = base64ToBlob(result.iccBase64, "application/vnd.iccprofile");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(result.metadata?.serial || "HCT").toString()}-scanner.icc`;
    a.click();
  };

  const overlayPath = useMemo(() => {
    if (!corners || corners.length !== 4) return "";
    return `M ${corners[0].x} ${corners[0].y} L ${corners[1].x} ${corners[1].y} L ${corners[2].x} ${corners[2].y} L ${corners[3].x} ${corners[3].y} Z`;
  }, [corners]);

  return (
    <div className="min-h-screen px-4 py-6 sm:px-8 sm:py-8">
      <header className="mx-auto flex max-w-6xl flex-col gap-3 border-b border-rule pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.22em] text-muted">HutchColor HCT · scanner input profile</p>
          <h1 className="font-[family-name:var(--font-display)] text-4xl text-ink sm:text-5xl">HCT Profiler</h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-6 text-muted">
            Scan the HCT as a raw RGB TIFF, load the numbered reference file that shipped with that target, mark the four
            crop ticks, and write an ICC profile for later film scans.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 self-start">
          <button
            type="button"
            onClick={loadDemo}
            className="rounded-full border border-rule bg-panel px-4 py-2 text-sm text-ink hover:border-accent"
          >
            Synthetic 4596
          </button>
          {HOWTEK_SAMPLES.map((sample) => (
            <button
              key={sample.id}
              type="button"
              onClick={() => loadSample(sample.id, sample.busy)}
              className="rounded-full border border-rule bg-panel px-4 py-2 text-sm text-ink hover:border-accent"
            >
              {sample.label}
            </button>
          ))}
        </div>
      </header>

      <main className="mx-auto mt-6 grid max-w-6xl gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(280px,0.8fr)]">
        <section className="rounded-2xl border border-rule bg-panel/80 p-4 shadow-[0_12px_40px_rgba(60,40,20,0.08)]">
          <div className="mb-3 flex flex-wrap gap-3 text-sm">
            <label className="cursor-pointer rounded-full border border-rule px-3 py-1.5 hover:border-accent">
              {scanFile ? scanFile.name : "Choose TIFF scan"}
              <input
                type="file"
                accept=".tif,.tiff,image/tiff"
                className="hidden"
                onChange={(e) => e.target.files?.[0] && onScan(e.target.files[0])}
              />
            </label>
            <label className="cursor-pointer rounded-full border border-rule px-3 py-1.5 hover:border-accent">
              {refFile ? refFile.name : "Choose HCT reference"}
              <input
                type="file"
                accept=".txt,.it8,.cie,text/plain"
                className="hidden"
                onChange={(e) => e.target.files?.[0] && onRef(e.target.files[0])}
              />
            </label>
          </div>

          <div
            className="relative overflow-hidden rounded-xl bg-[#1b1712] text-paper"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={() => setActiveCorner(null)}
          >
            {preview ? (
              <div className="relative">
                {/* Blob preview from local TIFF conversion; next/image cannot host this. */}
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  ref={imgRef}
                  src={preview.url}
                  alt="HCT scan"
                  className="block h-auto w-full select-none"
                  draggable={false}
                />
                <svg
                  className="pointer-events-none absolute inset-0 h-full w-full"
                  viewBox={`0 0 ${preview.origWidth} ${preview.origHeight}`}
                  preserveAspectRatio="none"
                >
                  {overlayPath && (
                    <path d={overlayPath} fill="rgba(196,163,90,0.10)" stroke="#c4a35a" strokeWidth="2" />
                  )}
                  {result?.overlay?.slice(0, 528).map((patch) => (
                    <polygon
                      key={patch.id}
                      points={patch.polygon.map((p) => p.join(",")).join(" ")}
                      fill="none"
                      stroke="rgba(255,255,255,0.28)"
                      strokeWidth="1"
                    />
                  ))}
                  {corners?.map((c, i) => (
                    <g key={i}>
                      <circle cx={c.x} cy={c.y} r="8" fill="#9a3b16" stroke="#fffaf2" strokeWidth="2" />
                      <text x={c.x + 12} y={c.y - 10} fill="#fffaf2" fontSize="22">
                        {i + 1}
                      </text>
                    </g>
                  ))}
                </svg>
              </div>
            ) : (
              <div className="flex h-72 flex-col items-center justify-center gap-2 px-6 text-center text-sm text-[#d7cfc2]">
                <p>No scan loaded.</p>
                <p>The target should be upright, text block lower left, roughly cropped with a little margin.</p>
              </div>
            )}
          </div>
          <p className="mt-3 text-sm text-muted">
            Click the four HCT crop marks in order: {LABELS.join(" → ")}
            {corners ? ` · ${corners.length}/4` : ""}. Use the cyan diagonal arrows that point at the
            L-bracket vertices (outer corners of the patch grid), then drag a handle to refine.
          </p>
        </section>

        <aside className="flex flex-col gap-4">
          <div className="rounded-2xl border border-rule bg-panel p-4">
            <h2 className="font-[family-name:var(--font-display)] text-xl">Reference</h2>
            {refMeta ? (
              <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
                <dt className="text-muted">Serial</dt>
                <dd>{refMeta.serial || "—"}</dd>
                <dt className="text-muted">Measured</dt>
                <dd>{refMeta.measureDate || "—"}</dd>
                <dt className="text-muted">Media</dt>
                <dd>
                  {[refMeta.mediaManufacturer, refMeta.mediaCode, refMeta.mediaType, refMeta.mediaSize]
                    .filter(Boolean)
                    .join(" · ") || "—"}
                </dd>
                <dt className="text-muted">Patches</dt>
                <dd>{refMeta.patchCount}</dd>
              </dl>
            ) : (
              <p className="mt-2 text-sm text-muted">
                Use the numbered file that matches the sticker on the HCT. 4596 is a Fuji Velvia 4×5 transmission target.
              </p>
            )}
            <label className="mt-4 block text-sm text-muted">
              Profile description
              <input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="mt-1 w-full rounded-lg border border-rule bg-paper px-3 py-2 text-ink"
              />
            </label>
            <label className="mt-3 block cursor-pointer text-sm text-muted">
              Legacy ICC to compare
              <span className="mt-1 flex w-full items-center justify-between rounded-lg border border-rule bg-paper px-3 py-2 text-ink">
                <span className="truncate">{baselineFile ? baselineFile.name : "Optional · Howtek samples include one"}</span>
                <input
                  type="file"
                  accept=".icc,.icm"
                  className="hidden"
                  onChange={(e) => setBaselineFile(e.target.files?.[0] || null)}
                />
              </span>
            </label>
            <button
              type="button"
              onClick={build}
              disabled={!!busy || !scanFile || !refFile || corners?.length !== 4}
              className="mt-4 w-full rounded-full bg-accent px-4 py-2.5 text-sm text-white disabled:opacity-60"
            >
              {busy || "Build ICC profile"}
            </button>
          </div>

          {error && (
            <div className="rounded-2xl border border-accent/40 bg-[#f8e9e1] p-4 text-sm text-accent">{error}</div>
          )}

          {result?.ok && (
            <div className="rounded-2xl border border-rule bg-panel p-4 text-sm">
              <h2 className="font-[family-name:var(--font-display)] text-xl">Profile</h2>
              <p className="mt-2 text-muted">{result.description}</p>
              <ul className="mt-3 space-y-1">
                <li>
                  Fit ΔE<sub>ab</sub> peak {result.fit?.peakDeltaE?.toFixed(2) ?? "—"} · avg{" "}
                  {result.fit?.avgDeltaE?.toFixed(2) ?? "—"}
                </li>
                <li>
                  Sampled {result.quality?.patchCount} patches
                  {result.quality?.clippedCount ? ` · ${result.quality.clippedCount} near clip` : ""}
                </li>
              </ul>
              {result.quality?.warnings?.map((warning) => (
                <p key={warning} className="mt-2 text-[#9a6b12]">
                  {warning}
                </p>
              ))}
              {result.baseline && (
                <div className="mt-3 space-y-1 border-t border-rule pt-3 text-muted">
                  <p className="text-ink">Legacy ICC sanity check (not a byte match)</p>
                  <p>
                    Old profile vs spectro · peak {result.baseline.baselineVsReference?.peakDeltaE?.toFixed(2) ?? "—"} · avg{" "}
                    {result.baseline.baselineVsReference?.avgDeltaE?.toFixed(2) ?? "—"}
                  </p>
                  <p>
                    New vs old profile · peak {result.baseline.newVsBaseline?.peakDeltaE?.toFixed(2) ?? "—"} · avg{" "}
                    {result.baseline.newVsBaseline?.avgDeltaE?.toFixed(2) ?? "—"}
                  </p>
                </div>
              )}
              <button
                type="button"
                onClick={downloadIcc}
                className="mt-4 w-full rounded-full border border-ink px-4 py-2 text-ink"
              >
                Download ICC
              </button>
              {result.profcheckLog && (
                <pre className="mt-3 max-h-32 overflow-auto whitespace-pre-wrap text-[11px] text-muted">
                  {result.profcheckLog}
                </pre>
              )}
            </div>
          )}

          <div className="rounded-2xl border border-rule bg-panel p-4 text-sm leading-6 text-muted">
            <h2 className="font-[family-name:var(--font-display)] text-lg text-ink">Scan setup</h2>
            <ul className="mt-2 list-disc space-y-1 pl-4">
              <li>Disable scanner color management, auto-exposure, and USM.</li>
              <li>16-bit RGB TIFF, at least ~750 px on the long side.</li>
              <li>No patch should sit on 0 or 255.</li>
              <li>Assign the finished profile in the scanning software for production film.</li>
            </ul>
          </div>
        </aside>
      </main>
    </div>
  );
}

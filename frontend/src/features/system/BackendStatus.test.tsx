import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BackendStatus } from "./BackendStatus";

function mockFetch(handlers: Record<string, () => Response | Promise<Response>>) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      const handler = handlers[url];
      if (!handler) throw new Error(`Unexpected request: ${url}`);
      return Promise.resolve(handler());
    }),
  );
}

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });

afterEach(() => vi.unstubAllGlobals());

describe("BackendStatus", () => {
  it("shows the backend as running and lists optional tools", async () => {
    mockFetch({
      "/api/health": () =>
        json({
          status: "ok",
          app: "Recall",
          version: "0.1.0",
          checks: { database: { ok: true }, data_dir: { ok: true } },
        }),
      "/api/system/status": () =>
        json({
          tools: {
            ffmpeg: { ok: true, detail: "ffmpeg 6.0" },
            yt_dlp: { ok: false, detail: "yt-dlp is not installed." },
            faster_whisper: { ok: false },
            ollama: { ok: false, detail: "Ollama is not running or not reachable." },
          },
        }),
    });
    render(<BackendStatus />);
    expect(await screen.findByText("running")).toBeInTheDocument();
    expect(await screen.findByText("Ollama is not running or not reachable.")).toBeInTheDocument();
    expect(screen.getByText("ffmpeg 6.0")).toBeInTheDocument();
  });

  it("shows a clear error when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    render(<BackendStatus />);
    await waitFor(() =>
      expect(screen.getAllByRole("alert")[0]).toHaveTextContent("Cannot reach the Recall backend"),
    );
  });
});

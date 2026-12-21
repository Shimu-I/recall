import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Dashboard } from "./Dashboard";
import { Library } from "./Library";
import { NoteEditor } from "./NoteEditor";
import { Queue } from "./Queue";
import { Settings } from "./Settings";

type Handler = (url: string, init?: RequestInit) => unknown;

/** Routes fetch calls by "METHOD /path" so each test only declares what it needs. */
function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; body: unknown }[] = [];
  const fn = vi.fn((input: string, init?: RequestInit) => {
    const url = String(input).replace(/^\/api/, "");
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, body: init?.body ? JSON.parse(init.body as string) : undefined });
    const handler = routes[key];
    if (!handler) return Promise.resolve(new Response(JSON.stringify({ error: { message: `unmocked ${key}` } }), { status: 500 }));
    return Promise.resolve(new Response(JSON.stringify(handler(url, init)), { status: 200 }));
  });
  vi.stubGlobal("fetch", fn);
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

const summary = (over: object) => ({
  id: 1, video_id: 1, video_title: "Intro to embeddings", channel: "Study Channel", thumbnail_url: null,
  video_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ", transcript_language: "en", exports: ["md"],
  generation_mode: "organized", detail_level: "balanced", model_name: "m", verification_status: "verified",
  created_at: "2026-12-19T10:00:00Z", updated_at: "2026-12-19T10:00:00Z", ...over,
});

const note = (over: object = {}) => ({
  id: 9, video_title: "Vectors", channel: "Maths", thumbnail_url: null,
  verification_status: "needs_review", created_at: "2026-12-19T10:00:00Z", ...over,
});
const stats = (over: object = {}) => ({
  total_videos: 3, total_notes: 2, total_resources: 5, active_jobs: 0, failed_jobs: 0, current_job: null,
  recent_videos: [], recent_notes: [note(), note({ id: 10, video_title: "Graphs", verification_status: "verified" })],
  recent_activity: [], ...over,
});
const settingsInfo = {
  ollama_model: "smollm2:135m", ollama_num_ctx: 4096, ollama_max_output_tokens: 1500, chunk_target_words: 600,
  chunk_overlap_segments: 2, ollama_reachable: true, installed_models: ["smollm2:135m"], model_installed: true,
};
const job = (over: object) => ({
  id: 4, video_id: 1, video_title: "RAG for LLMs", channel: "DataCamp", thumbnail_url: null, status: "extracting_information",
  stage: "Extracting information", progress_current: 3, progress_total: 8, error_message: null, ...over,
});

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/generate" element={<p>generate page</p>} />
        <Route path="/library" element={<p>library page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Dashboard", () => {
  it("shows real totals, recent notes with status pills, and the system line", async () => {
    mockApi({ "GET /dashboard": () => stats(), "GET /settings": () => settingsInfo });
    renderDashboard();
    const totals = await screen.findByRole("region", { name: "Totals" });
    expect(within(totals).getByText("Saved resources")).toBeInTheDocument();
    expect(within(totals).getByText("5")).toBeInTheDocument();
    expect(screen.getByText("Needs review")).toBeInTheDocument();
    expect(screen.getByText("Checks passed")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Vectors" })).toHaveAttribute("href", "/library/9");
    expect(screen.getByRole("link", { name: /View all/ })).toHaveAttribute("href", "/library");
    expect(await screen.findByText(/Ollama ready/)).toHaveTextContent("smollm2:135m");
  });

  it("rejects a non-YouTube link and passes a valid one to the Generate page", async () => {
    mockApi({ "GET /dashboard": () => stats(), "GET /settings": () => settingsInfo });
    const user = userEvent.setup();
    renderDashboard();
    const input = await screen.findByLabelText("YouTube link");
    await user.type(input, "https://example.com/video");
    await user.click(screen.getByRole("button", { name: /Start/ }));
    expect(screen.getByRole("alert")).toHaveTextContent("doesn’t look like a YouTube link");
    await user.clear(input);
    await user.type(input, "https://youtu.be/dQw4w9WgXcQ");
    await user.click(screen.getByRole("button", { name: /Start/ }));
    expect(await screen.findByText("generate page")).toBeInTheDocument();
  });

  it("opens a row menu with downloads", async () => {
    mockApi({ "GET /dashboard": () => stats(), "GET /settings": () => settingsInfo });
    const user = userEvent.setup();
    renderDashboard();
    await user.click(await screen.findByRole("button", { name: "Actions for Vectors" }));
    expect(screen.getByRole("menuitem", { name: "Download PDF" })).toHaveAttribute("href", "/api/notes/9/export?format=pdf");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("shows the friendly empty state for a first-time user", async () => {
    mockApi({
      "GET /dashboard": () => stats({ total_videos: 0, total_notes: 0, total_resources: 0, recent_notes: [] }),
      "GET /settings": () => settingsInfo,
    });
    renderDashboard();
    expect(await screen.findByText("No notes yet")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Totals" })).not.toBeInTheDocument();
  });

  it("shows a running job with measurable progress and a cancel link", async () => {
    const calls = mockApi({
      "GET /dashboard": () => stats({ active_jobs: 1, current_job: job({}) }),
      "GET /settings": () => settingsInfo,
      "POST /jobs/4/cancel": () => ({}),
    });
    const user = userEvent.setup();
    renderDashboard();
    expect(await screen.findByText(/Extracting information 3 of 8/)).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "38");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /jobs/4/cancel")).toBe(true));
  });

  it("does not invent a percentage when progress is unknown", async () => {
    mockApi({
      "GET /dashboard": () => stats({ active_jobs: 1, current_job: job({ progress_current: null, progress_total: null }) }),
      "GET /settings": () => settingsInfo,
    });
    renderDashboard();
    const bar = await screen.findByRole("progressbar");
    expect(bar).not.toHaveAttribute("aria-valuenow");
  });

  it("shows a failed job with its reason and a retry button", async () => {
    const calls = mockApi({
      "GET /dashboard": () => stats({ failed_jobs: 1, current_job: job({ status: "failed", error_message: "Ollama is not reachable." }) }),
      "GET /settings": () => settingsInfo,
      "POST /jobs/4/retry": () => ({}),
    });
    const user = userEvent.setup();
    renderDashboard();
    expect(await screen.findByText(/Failed to process/)).toBeInTheDocument();
    expect(screen.getByText("Ollama is not reachable.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /jobs/4/retry")).toBe(true));
  });
});

describe("Library", () => {
  it("searches, filters and deletes after confirmation", async () => {
    const calls = mockApi({
      "GET /notes": () => [summary({}), summary({ id: 2, video_title: "Graph theory", channel: "Maths", generation_mode: "strict" })],
      "DELETE /notes/2": () => ({}),
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const user = userEvent.setup();
    render(<MemoryRouter><Library /></MemoryRouter>);
    expect(await screen.findByText("Intro to embeddings")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Search library"), "graph");
    expect(screen.queryByText("Intro to embeddings")).not.toBeInTheDocument();
    expect(screen.getByText("Graph theory")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /notes/2")).toBe(true));
  });

  it("starts reprocessing with the note's own mode and detail", async () => {
    const calls = mockApi({
      "GET /notes": () => [summary({ generation_mode: "strict", detail_level: "detailed" })],
      "POST /videos/1/generate": () => ({ id: 5 }),
      "GET /jobs": () => [],
    });
    const user = userEvent.setup();
    render(<MemoryRouter><Library /></MemoryRouter>);
    await user.click(await screen.findByRole("button", { name: "Reprocess" }));
    await waitFor(() => expect(calls.find((c) => c.key === "POST /videos/1/generate")?.body).toMatchObject({ mode: "strict", detail: "detailed" }));
  });
});

describe("Queue", () => {
  it("offers retry for failed jobs and shows the reason", async () => {
    const calls = mockApi({
      "GET /jobs": () => [{
        id: 3, video_id: 1, status: "failed", stage: null, error_message: "Ollama is not reachable.",
        progress_current: null, progress_total: null, note_id: null, attempts: 1, cancel_requested: false,
        params: { mode: "organized", detail: "balanced" }, created_at: "2026-12-19T10:00:00Z", updated_at: "2026-12-19T10:00:00Z",
      }],
      "POST /jobs/3/retry": () => ({}),
    });
    const user = userEvent.setup();
    render(<MemoryRouter><Queue /></MemoryRouter>);
    expect(await screen.findByText("Ollama is not reachable.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Retry/ }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /jobs/3/retry")).toBe(true));
  });
});

describe("Settings", () => {
  const info = {
    ollama_model: "qwen2.5:3b-instruct", ollama_num_ctx: 4096, ollama_max_output_tokens: 1500,
    chunk_target_words: 600, chunk_overlap_segments: 2, ollama_reachable: true, installed_models: [], model_installed: false,
  };
  it("explains a missing model and saves changes", async () => {
    const calls = mockApi({
      "GET /settings": () => info,
      "PUT /settings": () => ({ ...info, ollama_model: "phi3:mini" }),
    });
    const user = userEvent.setup();
    render(<Settings />);
    expect(await screen.findByText(/ollama pull qwen2.5:3b-instruct/)).toBeInTheDocument();
    const field = screen.getByLabelText(/^Model/);
    await user.clear(field);
    await user.type(field, "phi3:mini");
    await user.click(screen.getByRole("button", { name: "Save settings" }));
    await waitFor(() => expect(calls.find((c) => c.key === "PUT /settings")?.body).toMatchObject({ ollama_model: "phi3:mini", chunk_target_words: 600 }));
  });
});

describe("NoteEditor", () => {
  const block = {
    type: "paragraph", text: "Maps text to vectors.", items: [], term: null, headers: [], rows: [], emphasis: null,
    uncertain: false, source_segments: [0], verification_status: "supported", verification_notes: [],
  };
  const note = {
    ...summary({}),
    content: {
      metadata: { video_title: "Intro", video_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ", youtube_video_id: "dQw4w9WgXcQ", mode: "organized", detail: "balanced", model: "m", prompt_version: "v1" },
      sections: [{ heading: "Embeddings", start_seconds: 5, end_seconds: 9, blocks: [block] }],
      key_takeaways: [], resources: [], warnings: [], verification_status: "verified", verification: null,
    },
  };

  it("edits a block, saves, re-checks against the transcript and shows the original transcript", async () => {
    const calls = mockApi({
      "GET /notes/1": () => note,
      "GET /notes/1/segments": () => [{ index: 0, text: "An embedding maps text to a vector.", start_seconds: 5, timestamp_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=5s" }],
      "PUT /notes/1": () => note,
      "POST /notes/1/verify": () => note,
    });
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/library/1"]}>
        <Routes><Route path="/library/:noteId" element={<NoteEditor />} /></Routes>
      </MemoryRouter>,
    );
    await user.click(await screen.findByRole("button", { name: "Edit notes" }));
    const box = screen.getByLabelText("paragraph text");
    await user.clear(box);
    await user.type(box, "Edited sentence.");
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(calls.map((c) => c.key)).toEqual(expect.arrayContaining(["PUT /notes/1", "POST /notes/1/verify"])));
    const put = calls.find((c) => c.key === "PUT /notes/1")?.body as { content: typeof note.content };
    expect(put.content.sections[0]?.blocks[0]?.text).toBe("Edited sentence.");

    await user.click(screen.getByRole("button", { name: "Compare with transcript" }));
    const panel = screen.getByRole("complementary", { name: "Original transcript" });
    expect(within(panel).getByText(/An embedding maps text/)).toBeInTheDocument();
  });
});

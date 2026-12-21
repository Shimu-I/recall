import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GenerateNotes } from "./GenerateNotes";

const video = {
  id: 1,
  youtube_video_id: "dQw4w9WgXcQ",
  url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  title: "Intro to embeddings",
  channel: "Study Channel",
  duration_seconds: 3723,
  thumbnail_url: null,
  language: "en",
  created_at: "2026-12-13T00:00:00Z",
  has_transcript: false,
  captions: [{ language: "en", source: "manual", name: null }],
};

const transcript = {
  id: 1,
  video_id: 1,
  acquisition_method: "youtube_manual",
  provenance: "YouTube manual captions",
  language: "en",
  created_at: "2026-12-13T00:00:00Z",
  segment_count: 1,
  has_timestamps: true,
  warnings: [],
  segments: [
    {
      index: 0,
      text: "Embeddings map words to vectors.",
      start_seconds: 83,
      end_seconds: 86,
      timestamp_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=83s",
    },
  ],
};

function json(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

afterEach(() => vi.unstubAllGlobals());

describe("GenerateNotes", () => {
  it("looks up a video, retrieves captions and shows clickable timestamps", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => json(video, 201))
      .mockImplementationOnce(() => json(transcript));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <GenerateNotes />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText("YouTube URL"), video.url);
    await user.click(screen.getByRole("button", { name: "Look up video" }));
    expect(await screen.findByText("Intro to embeddings")).toBeInTheDocument();
    expect(screen.getByText(/1:02:03/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Get YouTube captions" }));
    expect(await screen.findByText("YouTube manual captions")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "1:23" });
    expect(link).toHaveAttribute("href", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=83s");
  });

  it("shows the backend's error message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(() =>
        json({ error: { code: "invalid_youtube_url", message: "Only YouTube video URLs are supported." } }, 422),
      ),
    );
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <GenerateNotes />
      </MemoryRouter>,
    );
    await user.type(screen.getByLabelText("YouTube URL"), "https://example.com/x");
    await user.click(screen.getByRole("button", { name: "Look up video" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("Only YouTube video URLs are supported."),
    );
  });

  it("starts the lookup by itself when opened from the dashboard with a link", async () => {
    const fetchMock = vi.fn().mockImplementation(() => json(video, 201));
    vi.stubGlobal("fetch", fetchMock);
    render(
      <MemoryRouter initialEntries={["/generate?url=https%3A%2F%2Fyoutu.be%2FdQw4w9WgXcQ"]}>
        <GenerateNotes />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Intro to embeddings")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(JSON.parse((fetchMock.mock.calls[0]?.[1] as RequestInit).body as string)).toEqual({
      url: "https://youtu.be/dQw4w9WgXcQ",
    });
    expect(screen.getByLabelText("YouTube URL")).toHaveValue("https://youtu.be/dQw4w9WgXcQ");
  });
});

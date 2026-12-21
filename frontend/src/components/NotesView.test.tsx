import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { NotesDocument } from "../types/notes";
import { NotesView } from "./NotesView";

const doc: NotesDocument = {
  metadata: {
    video_title: "Intro",
    video_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    youtube_video_id: "dQw4w9WgXcQ",
    mode: "organized",
    detail: "balanced",
    model: "m",
    prompt_version: "v1",
  },
  sections: [
    {
      heading: "Embeddings",
      start_seconds: 83,
      end_seconds: 90,
      blocks: [
        {
          type: "paragraph", text: "Maps text to vectors.", items: [], term: null, headers: [], rows: [],
          emphasis: null, uncertain: true, source_segments: [0], verification_status: "unverified", verification_notes: [],
        },
      ],
    },
  ],
  key_takeaways: [],
  resources: [
    { name: null, url: "docs.example.org/a", description: null, source: "transcript", timestamp_seconds: 5, context: null, mentions: 1, verified: null },
  ],
  warnings: [],
  verification_status: "not_verified",
  verification: null,
};

describe("NotesView", () => {
  it("links section timestamps, flags uncertain text and never invents resource descriptions", () => {
    render(<NotesView document={doc} />);
    expect(screen.getByRole("link", { name: "1:23" })).toHaveAttribute("href", `${doc.metadata.video_url}&t=83s`);
    expect(screen.getByText(/Marked uncertain/)).toBeInTheDocument();
    expect(screen.getByText("Description not provided in the transcript.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "docs.example.org/a" })).toHaveAttribute("href", "https://docs.example.org/a");
    expect(screen.getByText(/not verified/)).toBeInTheDocument();
  });

  it("shows the cited transcript text on demand", async () => {
    const user = userEvent.setup();
    render(
      <NotesView
        document={doc}
        segments={[{ index: 0, text: "An embedding maps text to a vector.", start_seconds: 1, timestamp_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=1s" }]}
      />,
    );
    expect(screen.queryByText("An embedding maps text to a vector.")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Show source" }));
    expect(screen.getByText("An embedding maps text to a vector.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "0:01" })).toHaveAttribute("href", expect.stringContaining("&t=1s"));
  });

  it("summarizes verification and flags blocks needing review", () => {
    const flagged = structuredClone(doc);
    flagged.verification_status = "needs_review";
    flagged.verification = { blocks: 3, supported: 2, needs_review: 1, resources_checked: 1, resources_unverified: 1, second_pass_used: false };
    const block = flagged.sections[0]!.blocks[0]!;
    block.verification_status = "needs_review";
    block.verification_notes = ["Number(s) not found in the cited transcript: 768."];
    render(<NotesView document={flagged} />);
    expect(screen.getByText(/2 of 3 blocks passed/)).toBeInTheDocument();
    expect(screen.getByText(/1 link\(s\) not confirmed/)).toBeInTheDocument();
    expect(screen.getByText(/768/)).toBeInTheDocument();
  });
});

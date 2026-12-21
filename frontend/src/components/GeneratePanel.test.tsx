import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GeneratePanel } from "./GeneratePanel";

const job = (over: object) => ({
  id: 7,
  video_id: 1,
  status: "failed",
  stage: null,
  error_message: "Model 'x' is not installed. Install it with: ollama pull x",
  progress_current: null,
  progress_total: null,
  note_id: null,
  cancel_requested: false,
  ...over,
});

afterEach(() => vi.unstubAllGlobals());

describe("GeneratePanel", () => {
  it("sends the chosen mode and detail", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(job({ status: "pending" })), { status: 202 }));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<GeneratePanel videoId={1} onNote={() => {}} />);
    await user.selectOptions(screen.getByLabelText("Mode"), "strict");
    await user.selectOptions(screen.getByLabelText("Detail"), "detailed");
    await user.click(screen.getByRole("button", { name: "Generate notes" }));
    expect(await screen.findByText("Waiting in the queue")).toBeInTheDocument();
    const body = JSON.parse((fetchMock.mock.calls[0]?.[1] as RequestInit).body as string);
    expect(body).toMatchObject({ mode: "strict", detail: "detailed" });
    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
  });

  it("shows the failure reason and offers retry", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(job({})), { status: 202 })));
    const user = userEvent.setup();
    render(<GeneratePanel videoId={1} onNote={() => {}} />);
    await user.click(screen.getByRole("button", { name: "Generate notes" }));
    expect(await screen.findByText(/ollama pull x/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry/ })).toBeInTheDocument();
  });
});

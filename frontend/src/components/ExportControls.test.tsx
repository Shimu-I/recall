import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ExportControls } from "./ExportControls";

afterEach(() => vi.restoreAllMocks());

describe("ExportControls", () => {
  it("downloads every selected format and nothing else", async () => {
    const hrefs: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      hrefs.push(this.getAttribute("href") ?? "");
    });
    const user = userEvent.setup();
    render(<ExportControls noteId={4} />);
    await user.click(screen.getByLabelText("PDF"));
    await user.click(screen.getByLabelText("Word (DOCX)"));
    await user.click(screen.getByRole("button", { name: /Export selected/ }));
    expect(hrefs.sort()).toEqual([
      "/api/notes/4/export?format=docx",
      "/api/notes/4/export?format=md",
      "/api/notes/4/export?format=pdf",
    ]);
  });

  it("disables export when no format is chosen", async () => {
    const user = userEvent.setup();
    render(<ExportControls noteId={4} />);
    await user.click(screen.getByLabelText("Markdown"));
    expect(screen.getByRole("button", { name: /Export selected/ })).toBeDisabled();
  });
});

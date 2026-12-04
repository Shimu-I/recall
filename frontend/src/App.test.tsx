import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
});

describe("App navigation", () => {
  it("renders all six main navigation areas", async () => {
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const label of [
      "Dashboard",
      "Generate Notes",
      "My Library",
      "Processing Queue",
      "Settings",
      "About",
    ]) {
      expect(nav).toHaveTextContent(label);
    }
    // Let the dashboard's (failed) status requests settle so state updates finish inside the test.
    await waitFor(() => expect(screen.getAllByRole("alert").length).toBeGreaterThan(0));
  });
});

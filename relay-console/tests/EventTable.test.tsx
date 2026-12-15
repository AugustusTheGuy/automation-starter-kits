import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { EventTable } from "@/components/EventTable";
import { parseLog } from "@/lib/events";
import { readFileSync } from "node:fs";
import path from "node:path";

const { events } = parseLog(readFileSync(path.join(__dirname, "..", "fixtures", "runs.jsonl"), "utf8"));

describe("EventTable", () => {
  it("shows all rows, then filters to failures and by search", () => {
    render(<EventTable events={events} />);
    expect(screen.getAllByTestId("row")).toHaveLength(5);
    fireEvent.change(screen.getByLabelText("filter"), { target: { value: "failed" } });
    expect(screen.getAllByTestId("row")).toHaveLength(1);
    expect(screen.getByText("downstream status 503")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("filter"), { target: { value: "all" } });
    fireEvent.change(screen.getByLabelText("search"), { target: { value: "nothing-matches" } });
    expect(screen.queryAllByTestId("row")).toHaveLength(0);
    expect(screen.getByText("No matching events.")).toBeTruthy();
  });
});

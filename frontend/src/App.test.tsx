import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import App from "./App";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

test("shows the primary prompt and every required top-level destination", () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify([]), { status: 200 })
  );
  render(<App />);

  expect(screen.getByRole("heading", { name: "今天想做什么？" })).toBeInTheDocument();
  expect(screen.getByPlaceholderText("描述任务、项目、资料或问题…")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "学会这里面的东西" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "反馈结果" })).toBeInTheDocument();
  for (const label of [
    "Home",
    "Inbox",
    "Projects",
    "Knowledge",
    "Experience",
    "Capabilities",
    "Activity",
    "Brain Health",
    "Settings"
  ]) {
    expect(screen.getByRole("button", { name: label })).toBeInTheDocument();
  }
  expect(screen.queryByText("98%")).not.toBeInTheDocument();
});

test("renders honest loading and empty state from the projects API", async () => {
  let resolveRequest: ((response: Response) => void) | undefined;
  vi.spyOn(globalThis, "fetch").mockImplementation(
    () => new Promise((resolve) => { resolveRequest = resolve; })
  );
  render(<App />);

  fireEvent.click(screen.getByRole("button", { name: "Projects" }));
  expect(screen.getByText("Loading Projects…")).toBeInTheDocument();
  resolveRequest?.(new Response(JSON.stringify([]), { status: 200 }));
  expect(await screen.findByText("No projects yet.")).toBeInTheDocument();
});

test("reports an API error instead of inventing knowledge", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("offline"));
  render(<App />);

  fireEvent.click(screen.getByRole("button", { name: "Knowledge" }));
  expect(await screen.findByText("Unable to load Knowledge.")).toBeInTheDocument();
  expect(screen.queryByText(/knowledge items/i)).not.toBeInTheDocument();
});

test("submits the home question to the real ask endpoint", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(
      JSON.stringify({
        status: "available",
        answer: "Local canonical search found 1 matching object(s).",
        results: [{ object_id: "knw_1", title: "Context" }]
      }),
      { status: 200 }
    )
  );
  render(<App />);
  fireEvent.change(screen.getByPlaceholderText("描述任务、项目、资料或问题…"), {
    target: { value: "What do I know about context?" }
  });
  fireEvent.click(screen.getByRole("button", { name: "问我的第二大脑" }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
    "/api/ask",
    expect.objectContaining({ method: "POST" })
  ));
  expect(await screen.findByText("Local canonical search found 1 matching object(s)."))
    .toBeInTheDocument();
});

test("records bound positive feedback through the feedback API", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ id: "exp_1", type: "success" }), { status: 201 })
  );
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "反馈结果" }));
  fireEvent.change(screen.getByLabelText("Project ID"), {
    target: { value: "prj_0123456789abcdef0123456789abcdef" }
  });
  fireEvent.change(screen.getByLabelText("Task ID"), {
    target: { value: "task_0123456789abcdef0123456789abcdef" }
  });
  fireEvent.change(screen.getByLabelText("Feedback title"), {
    target: { value: "Scoped work succeeded" }
  });
  fireEvent.change(screen.getByLabelText("Actual result"), {
    target: { value: "Tests passed" }
  });
  fireEvent.change(screen.getByLabelText("Lesson"), {
    target: { value: "Keep the allowlist" }
  });
  fireEvent.click(screen.getByRole("button", { name: "保存反馈" }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
    "/api/feedback",
    expect.objectContaining({ method: "POST" })
  ));
  expect(await screen.findByText("Feedback saved as canonical Experience."))
    .toBeInTheDocument();
});

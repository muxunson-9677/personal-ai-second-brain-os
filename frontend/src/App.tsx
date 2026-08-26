import { FormEvent, useEffect, useState } from "react";

type Page =
  | "Home"
  | "Inbox"
  | "Projects"
  | "Knowledge"
  | "Experience"
  | "Capabilities"
  | "Activity"
  | "Brain Health"
  | "Settings";

type JsonRecord = Record<string, unknown>;
type ViewState =
  | { status: "loading" }
  | { status: "ready"; data: unknown }
  | { status: "error" };

const navigation: Page[] = [
  "Home",
  "Inbox",
  "Projects",
  "Knowledge",
  "Experience",
  "Capabilities",
  "Activity",
  "Brain Health",
  "Settings"
];

const endpoints: Exclude<Page, "Home"> extends infer _Unused
  ? Record<Exclude<Page, "Home">, string>
  : never = {
  Inbox: "/api/inbox",
  Projects: "/api/projects",
  Knowledge: "/api/knowledge",
  Experience: "/api/experience",
  Capabilities: "/api/capabilities",
  Activity: "/api/audit",
  "Brain Health": "/api/health",
  Settings: "/api/settings"
};

const emptyMessages: Partial<Record<Page, string>> = {
  Inbox: "Inbox is clear.",
  Projects: "No projects yet.",
  Knowledge: "No knowledge yet.",
  Experience: "No experiences yet.",
  Capabilities: "No capabilities yet.",
  Activity: "No activity yet."
};

async function requestJson(url: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }
  return response.json();
}

function recordTitle(record: JsonRecord): string {
  for (const key of ["title", "name", "question", "id", "object_id"]) {
    const value = record[key];
    if (typeof value === "string" && value) return value;
  }
  return "Canonical record";
}

function DataView({ page, state }: { page: Page; state: ViewState | null }) {
  if (!state || state.status === "loading") {
    return <p className="state-message">Loading {page}…</p>;
  }
  if (state.status === "error") {
    return <p className="state-message error">Unable to load {page}.</p>;
  }
  if (Array.isArray(state.data)) {
    if (state.data.length === 0) {
      return <p className="state-message">{emptyMessages[page] ?? "No records yet."}</p>;
    }
    return (
      <div className="record-list">
        {state.data.map((item, index) => {
          const record = item as JsonRecord;
          return (
            <article className="record-card" key={String(record.id ?? record.object_id ?? index)}>
              <h3>{recordTitle(record)}</h3>
              <pre>{JSON.stringify(record, null, 2)}</pre>
            </article>
          );
        })}
      </div>
    );
  }
  const record = state.data as JsonRecord;
  return (
    <article className="record-card detail-card">
      {typeof record.detail === "string" && <p>{record.detail}</p>}
      <pre>{JSON.stringify(record, null, 2)}</pre>
    </article>
  );
}

type FeedbackFields = {
  projectId: string;
  taskId: string;
  title: string;
  actual: string;
  lesson: string;
  expected: string;
  resolution: string;
  ruleName: string;
  ruleText: string;
  taskType: string;
  keywords: string;
};

const emptyFeedback: FeedbackFields = {
  projectId: "",
  taskId: "",
  title: "",
  actual: "",
  lesson: "",
  expected: "",
  resolution: "",
  ruleName: "",
  ruleText: "",
  taskType: "",
  keywords: ""
};

function FeedbackForm() {
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<"success" | "error">("success");
  const [fields, setFields] = useState<FeedbackFields>(emptyFeedback);
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");

  function update(key: keyof FeedbackFields, value: string) {
    setFields((current) => ({ ...current, [key]: value }));
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setStatus("saving");
    const base = {
      kind,
      project_id: fields.projectId,
      task_id: fields.taskId,
      title: fields.title,
      context: "Feedback submitted from Home",
      actual: fields.actual,
      lesson: fields.lesson
    };
    const payload = kind === "success"
      ? { ...base, evidence: [] }
      : {
          ...base,
          expected: fields.expected,
          root_causes: [],
          resolution: fields.resolution,
          rule_name: fields.ruleName,
          rule_text: fields.ruleText,
          task_types: fields.taskType ? [fields.taskType] : [],
          keywords: fields.keywords.split(",").map((value) => value.trim()).filter(Boolean),
          severity: "required"
        };
    try {
      await requestJson("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  }

  return (
    <section className="feedback-section">
      <button className="feedback-toggle" onClick={() => setOpen((value) => !value)} type="button">
        反馈结果
      </button>
      {open && (
        <form className="feedback-form" onSubmit={save}>
          <div className="feedback-heading">
            <h2>沉淀一次真实结果</h2>
            <select aria-label="Feedback kind" onChange={(event) => setKind(event.target.value as "success" | "error")} value={kind}>
              <option value="success">成功经验</option>
              <option value="error">错误与防复发规则</option>
            </select>
          </div>
          <div className="field-grid">
            <label>Project ID<input required value={fields.projectId} onChange={(event) => update("projectId", event.target.value)} /></label>
            <label>Task ID<input required value={fields.taskId} onChange={(event) => update("taskId", event.target.value)} /></label>
          </div>
          <label>Feedback title<input required value={fields.title} onChange={(event) => update("title", event.target.value)} /></label>
          <label>Actual result<textarea required rows={2} value={fields.actual} onChange={(event) => update("actual", event.target.value)} /></label>
          <label>Lesson<textarea required rows={2} value={fields.lesson} onChange={(event) => update("lesson", event.target.value)} /></label>
          {kind === "error" && (
            <div className="error-fields">
              <label>Expected result<input required value={fields.expected} onChange={(event) => update("expected", event.target.value)} /></label>
              <label>Resolution<input required value={fields.resolution} onChange={(event) => update("resolution", event.target.value)} /></label>
              <div className="field-grid">
                <label>Rule name<input required value={fields.ruleName} onChange={(event) => update("ruleName", event.target.value)} /></label>
                <label>Task type<input required value={fields.taskType} onChange={(event) => update("taskType", event.target.value)} /></label>
              </div>
              <label>Rule text<textarea required rows={2} value={fields.ruleText} onChange={(event) => update("ruleText", event.target.value)} /></label>
              <label>Keywords<input placeholder="sidebar, locked" value={fields.keywords} onChange={(event) => update("keywords", event.target.value)} /></label>
            </div>
          )}
          <button className="save-feedback" disabled={status === "saving"} type="submit">保存反馈</button>
          {status === "saved" && <p className="feedback-status">Feedback saved as canonical Experience.</p>}
          {status === "error" && <p className="feedback-status error">Feedback could not be saved.</p>}
        </form>
      )}
    </section>
  );
}

function Home() {
  const [input, setInput] = useState("");
  const [working, setWorking] = useState(false);
  const [result, setResult] = useState<JsonRecord | null>(null);
  const [error, setError] = useState(false);

  async function submit(kind: "task" | "continue" | "ingest" | "learn" | "ask") {
    if (!input.trim()) return;
    setWorking(true);
    setError(false);
    try {
      let output: unknown;
      if (kind === "task") {
        output = await requestJson("/api/tasks", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            request: input,
            goal: input,
            project_id: null,
            constraints: [],
            risk_level: "low",
            acceptance_criteria: [],
            permissions: [],
            prohibited_actions: []
          })
        });
      } else if (kind === "continue") {
        output = await requestJson(`/api/projects/${encodeURIComponent(input)}`);
      } else if (kind === "ingest" || kind === "learn") {
        output = await requestJson("/api/ingest", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ location: input, kind: "file", promote: kind === "learn" })
        });
      } else {
        output = await requestJson("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: input })
        });
      }
      setResult(output as JsonRecord);
    } catch {
      setError(true);
      setResult(null);
    } finally {
      setWorking(false);
    }
  }

  function preventSubmit(event: FormEvent) {
    event.preventDefault();
    void submit("task");
  }

  return (
    <section className="home-view">
      <p className="eyebrow">PERSONAL AI SECOND BRAIN</p>
      <h1>今天想做什么？</h1>
      <p className="intro">从任务、项目、资料或一个问题开始。所有结果都来自本地规范文件。</p>
      <form className="prompt-shell" onSubmit={preventSubmit}>
        <textarea
          aria-label="Second Brain input"
          onChange={(event) => setInput(event.target.value)}
          placeholder="描述任务、项目、资料或问题…"
          rows={4}
          value={input}
        />
        <div className="actions">
          <button className="primary" disabled={working} type="submit">开始任务</button>
          <button disabled={working} onClick={() => void submit("continue")} type="button">继续项目</button>
          <button disabled={working} onClick={() => void submit("ingest")} type="button">收进第二大脑</button>
          <button disabled={working} onClick={() => void submit("learn")} type="button">学会这里面的东西</button>
          <button disabled={working} onClick={() => void submit("ask")} type="button">问我的第二大脑</button>
        </div>
      </form>
      {working && <p className="state-message">Working with the local Brain…</p>}
      {error && <p className="state-message error">The request could not be completed.</p>}
      {result && (
        <article className="result-card" aria-live="polite">
          {typeof result.answer === "string" && <p className="answer">{result.answer}</p>}
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </article>
      )}
      <FeedbackForm />
    </section>
  );
}

export default function App() {
  const [page, setPage] = useState<Page>("Home");
  const [view, setView] = useState<ViewState | null>(null);

  useEffect(() => {
    if (page === "Home") {
      setView(null);
      return;
    }
    let active = true;
    setView({ status: "loading" });
    requestJson(endpoints[page])
      .then((data) => active && setView({ status: "ready", data }))
      .catch(() => active && setView({ status: "error" }));
    return () => {
      active = false;
    };
  }, [page]);

  return (
    <div className="app-shell">
      <aside>
        <div className="brand" aria-label="Second Brain">
          <span className="brand-mark">SB</span>
          <span>Second Brain</span>
        </div>
        <nav aria-label="Primary">
          {navigation.map((item) => (
            <button
              aria-current={page === item ? "page" : undefined}
              className={page === item ? "active" : ""}
              key={item}
              onClick={() => setPage(item)}
              type="button"
            >
              {item}
            </button>
          ))}
        </nav>
        <p className="storage-note">Files are canonical<br />SQLite is a projection</p>
      </aside>
      <main>
        {page === "Home" ? (
          <Home />
        ) : (
          <section className="data-view">
            <p className="eyebrow">CANONICAL VIEW</p>
            <h1>{page}</h1>
            <DataView page={page} state={view} />
          </section>
        )}
      </main>
    </div>
  );
}

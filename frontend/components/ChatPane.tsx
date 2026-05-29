"use client";

import { useState } from "react";

type Building = {
  id: string;
  name: string;
  city: string;
  asset_class: string;
  year_built: number;
  size_sqm: number;
  occupancy_pct: number;
};

type Answer = { question: string; answer: string; buildings: Building[] };

const newThreadId = () => crypto.randomUUID();

export default function ChatPane() {
  const [threadId, setThreadId] = useState<string>(newThreadId);
  const [input, setInput] = useState("");
  const [steps, setSteps] = useState<string[]>([]);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [ask, setAsk] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function handleEvent(evt: { state: string; message: unknown }) {
    switch (evt.state) {
      case "working":
        setSteps((s) => [...s, String(evt.message)]);
        break;
      case "input-required":
        setAsk(String(evt.message));
        break;
      case "completed": {
        const m = evt.message as { result?: Answer };
        if (m?.result) setAnswer(m.result);
        break;
      }
      case "failed":
        setSteps((s) => [...s, `failed: ${JSON.stringify(evt.message)}`]);
        break;
    }
  }

  async function stream(tid: string, query: string, userInput: string | null) {
    setBusy(true);
    setAsk(null);
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ query, threadId: tid, userInput }),
    });
    if (!res.ok || !res.body) {
      setSteps((s) => [...s, `error: ${res.status}`]);
      setBusy(false);
      return;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split(/\n\n/);
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const line = block.split(/\n/).find((l) => l.startsWith("data:"));
        if (line) handleEvent(JSON.parse(line.slice(5).trim()));
      }
    }
    setBusy(false);
  }

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const value = input.trim();
    if (!value || busy) return;
    setInput("");
    if (ask) {
      // Answering the discovery agent's clarifying question — resume the same thread.
      setSteps((s) => [...s, `you: ${value}`]);
      stream(threadId, "", value);
    } else {
      const tid = newThreadId();
      setThreadId(tid);
      setSteps([`you: ${value}`]);
      setAnswer(null);
      stream(tid, value, null);
    }
  }

  return (
    <div>
      <form className="row" onSubmit={onSubmit}>
        <input
          type="text"
          value={input}
          placeholder={ask ?? "Ask about your buildings, e.g. 'how many office buildings in Berlin?'"}
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" disabled={busy}>{busy ? "…" : ask ? "Reply" : "Ask"}</button>
      </form>

      {ask && <div className="card ask">{ask}</div>}

      <div className="timeline">
        {steps.map((s, i) => (
          <div className="step" key={i}>{s}</div>
        ))}
      </div>

      {answer && (
        <div className="card">
          <div className="answer">{answer.answer}</div>
          {answer.buildings.length > 0 && (
            <table>
              <thead>
                <tr><th>id</th><th>name</th><th>city</th><th>class</th><th>built</th><th>m²</th><th>occ%</th></tr>
              </thead>
              <tbody>
                {answer.buildings.map((b) => (
                  <tr key={b.id}>
                    <td>{b.id}</td><td>{b.name}</td><td>{b.city}</td><td>{b.asset_class}</td>
                    <td>{b.year_built}</td><td>{b.size_sqm}</td><td>{b.occupancy_pct}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

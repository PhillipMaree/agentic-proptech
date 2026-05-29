import { auth } from "@/auth";

export const dynamic = "force-dynamic";

const ORCHESTRATOR_URL = process.env.ORCHESTRATOR_URL ?? "http://agent-orchestrator:10000";

type ClientEvent = { state: string; message: unknown };

function sse(event: ClientEvent): Uint8Array {
  return new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`);
}

/** Pull state + message out of an A2A JSON-RPC result object. */
function project(result: Record<string, any> | undefined): ClientEvent | null {
  if (!result) return null;
  const status = result.status ?? result;
  const state: string | undefined = status?.state;
  if (!state) return null;
  const part = status?.message?.parts?.[0];
  let message: unknown = `task ${state}`;
  if (part) message = part.kind === "data" ? part.data : part.text;
  return { state, message };
}

export async function POST(req: Request) {
  const session = await auth();
  const accessToken = (session as Record<string, any> | null)?.accessToken;
  if (!accessToken) {
    return new Response("unauthenticated", { status: 401 });
  }

  const { query, threadId, userInput } = await req.json();

  const payload = {
    jsonrpc: "2.0",
    id: 1,
    method: "message/stream",
    params: {
      message: {
        role: "user",
        kind: "message",
        messageId: crypto.randomUUID(),
        contextId: threadId,
        parts: [{ kind: "text", text: query ?? "" }],
        metadata: { user_input: userInput ?? null, access_token: accessToken },
      },
    },
  };

  const upstream = await fetch(`${ORCHESTRATOR_URL}/`, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      accept: "text/event-stream",
      authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });

  if (!upstream.ok || !upstream.body) {
    const text = await upstream.text().catch(() => "");
    return new Response(`orchestrator error ${upstream.status}: ${text}`, { status: 502 });
  }

  const reader = upstream.body.getReader();
  const decoder = new TextDecoder();

  const stream = new ReadableStream({
    async start(controller) {
      let buffer = "";
      try {
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          // SSE events are separated by a blank line.
          const events = buffer.split(/\r?\n\r?\n/);
          buffer = events.pop() ?? "";
          for (const block of events) {
            for (const line of block.split(/\r?\n/)) {
              if (!line.startsWith("data:")) continue;
              const data = line.slice(5).trim();
              if (!data) continue;
              try {
                const obj = JSON.parse(data);
                const projected = project(obj.result);
                if (projected) controller.enqueue(sse(projected));
              } catch {
                /* ignore keep-alives / partials */
              }
            }
          }
        }
      } catch (e) {
        controller.enqueue(sse({ state: "failed", message: `${e}` }));
      } finally {
        controller.close();
      }
    },
  });

  return new Response(stream, {
    headers: {
      "content-type": "text/event-stream",
      "cache-control": "no-cache, no-transform",
      connection: "keep-alive",
    },
  });
}

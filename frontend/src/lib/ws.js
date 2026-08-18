export const WS_BASE = import.meta.env.VITE_WS_BASE || "ws://localhost:8015";

const PING_INTERVAL_MS = 25000;
const MAX_BACKOFF_MS = 30000;

export class WorkspaceSocket {
  constructor(workspaceId) {
    this.workspaceId = workspaceId;
    this.handlers = new Map();
    this.socket = null;
    this.closedByUser = false;
    this.retries = 0;
    this.pingTimer = null;
    this.reconnectTimer = null;
  }

  connect() {
    const token = localStorage.getItem("banter.access");
    if (!token) return;
    this.closedByUser = false;
    this.socket = new WebSocket(
      `${WS_BASE}/ws/workspaces/${this.workspaceId}/?token=${token}`
    );

    this.socket.onopen = () => {
      this.retries = 0;
      this.pingTimer = setInterval(() => this.send({ type: "ping" }), PING_INTERVAL_MS);
    };

    this.socket.onmessage = (raw) => {
      let event;
      try {
        event = JSON.parse(raw.data);
      } catch {
        return;
      }
      if (!event?.type || event.type === "pong") return;
      this.emit(event.type, event);
      this.emit("*", event);
    };

    this.socket.onclose = () => {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
      if (this.closedByUser) return;
      const backoff =
        Math.min(MAX_BACKOFF_MS, 1000 * 2 ** this.retries++) + Math.random() * 500;
      this.reconnectTimer = setTimeout(() => this.connect(), backoff);
    };
  }

  on(type, callback) {
    if (!this.handlers.has(type)) this.handlers.set(type, []);
    this.handlers.get(type).push(callback);
    return () => this.off(type, callback);
  }

  off(type, callback) {
    const list = this.handlers.get(type) || [];
    const index = list.indexOf(callback);
    if (index !== -1) list.splice(index, 1);
  }

  emit(type, event) {
    for (const callback of this.handlers.get(type) || []) callback(event);
  }

  send(payload) {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(payload));
    }
  }

  typing(conversationId) {
    this.send({ type: "typing", conversation_id: conversationId });
  }

  subscribe(conversationId) {
    this.send({ type: "subscribe", conversation_id: conversationId });
  }

  unsubscribe(conversationId) {
    this.send({ type: "unsubscribe", conversation_id: conversationId });
  }

  close() {
    this.closedByUser = true;
    clearInterval(this.pingTimer);
    clearTimeout(this.reconnectTimer);
    this.socket?.close();
    this.socket = null;
    this.handlers.clear();
  }
}

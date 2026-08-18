import DOMPurify from "dompurify";
import { marked } from "marked";

marked.setOptions({ gfm: true, breaks: true });

/**
 * Render message markdown to sanitized HTML, highlighting @mentions of known
 * workspace members. `membersByUsername` maps lowercase username -> member.
 */
export function renderMessage(content, membersByUsername = {}) {
  let html = marked.parse(content || "");
  html = html.replace(/@([a-zA-Z0-9_.-]+)/g, (match, username) =>
    membersByUsername[username.toLowerCase()]
      ? `<span class="mention">@${username}</span>`
      : match
  );
  html = html.replace(/<a /g, '<a target="_blank" rel="noopener noreferrer" ');
  return DOMPurify.sanitize(html, { ADD_ATTR: ["class", "target", "rel"] });
}

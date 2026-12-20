import { t } from "@/i18n";
import { highlight } from "./highlight";

const ESCAPES: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

const MEDIA_MARK =
  /[\[［【]\s*(表情包|表情|贴图|sticker|语音|声音|音声|voice|audio)\s*[:：]\s*([^\[\]［］【】\n]*?)\s*[\]］】]/gi;

/** 转义 & < > " ' */
export function esc(value: unknown): string {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ESCAPES[ch] ?? ch);
}

/** 把已转义文本中的媒体标记换成标签 */
function mediaTags(escaped: string): string {
  return escaped.replace(MEDIA_MARK, (_match, word: string, value: string) => {
    const kind = /语音|声音|音声|voice|audio/i.test(word) ? "voice" : "sticker";
    const label = kind === "voice" ? t("qvq.media.kind.voice") : t("qvq.media.kind.sticker");
    return `<span class="md-media" data-kind="${kind}">${label}${value ? "：" + value : ""}</span>`;
  });
}

function inline(escaped: string): string {
  return mediaTags(escaped)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*\w])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}

function cells(row: string): string[] {
  return row
    .replace(/^\s*\|/, "")
    .replace(/\|\s*$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function table(rows: string[]): string {
  const head = rows.length ? cells(rows[0] ?? "") : [];
  if (!head.length) return "";
  const body = rows.slice(1).filter((row) => !/^\s*\|?[\s|:-]+\|?\s*$/.test(row));
  const out = ['<div class="md-table-wrap"><table class="md-table"><thead><tr>'];
  for (const cell of head) out.push(`<th>${inline(esc(cell))}</th>`);
  out.push("</tr></thead><tbody>");
  for (const row of body) {
    out.push("<tr>");
    for (const cell of cells(row)) out.push(`<td>${inline(esc(cell))}</td>`);
    out.push("</tr>");
  }
  out.push("</tbody></table></div>");
  return out.join("");
}

function codeBlock(raw: string): string {
  const newline = raw.indexOf("\n");
  const lang = (newline >= 0 ? raw.slice(0, newline) : "").trim();
  const body = newline >= 0 ? raw.slice(newline + 1).replace(/\n$/, "") : "";
  return (
    `<div class="md-code"><div class="md-code-head"><span class="md-code-lang">${esc(lang || "text")}</span>` +
    `<button type="button" class="md-copy">${esc(t("chat_copy"))}</button></div>` +
    `<pre><code>${highlight(body, lang)}</code></pre></div>`
  );
}

function isList(line: string): boolean {
  return /^\s*[-*+]\s+/.test(line) || /^\s*\d+[.)]\s+/.test(line);
}

function listTag(line: string): "ul" | "ol" {
  return /^\s*\d+[.)]\s+/.test(line) ? "ol" : "ul";
}

function block(lines: string[]): string {
  const out: string[] = [];
  let list: "ul" | "ol" | null = null;
  let quote: string[] = [];
  let paragraph: string[] = [];

  const flushParagraph = (): void => {
    if (!paragraph.length) return;
    out.push(`<p>${inline(esc(paragraph.join("\n")))}</p>`);
    paragraph = [];
  };
  const flushQuote = (): void => {
    if (!quote.length) return;
    out.push(`<blockquote><p>${inline(esc(quote.join("\n")))}</p></blockquote>`);
    quote = [];
  };
  const flushList = (): void => {
    if (!list) return;
    out.push(`</${list}>`);
    list = null;
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i] ?? "";
    const heading = /^(#{1,6})\s+(.*)$/.exec(line);
    if (heading) {
      flushParagraph();
      flushQuote();
      flushList();
      const level = (heading[1] ?? "").length;
      out.push(`<h${level}>${inline(esc(heading[2] ?? ""))}</h${level}>`);
      continue;
    }
    if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(line)) {
      flushParagraph();
      flushQuote();
      flushList();
      out.push("<hr />");
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(line)) {
      flushParagraph();
      flushQuote();
      flushList();
      const rows: string[] = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i] ?? "")) {
        rows.push((lines[i] ?? "").trim());
        i++;
      }
      i--;
      out.push(table(rows));
      continue;
    }
    const quoted = /^\s*>\s?(.*)$/.exec(line);
    if (quoted) {
      flushParagraph();
      flushList();
      quote.push(quoted[1] ?? "");
      continue;
    }
    if (isList(line)) {
      flushParagraph();
      flushQuote();
      const tag = listTag(line);
      if (list !== tag) {
        flushList();
        out.push(`<${tag}>`);
        list = tag;
      }
      out.push(`<li>${inline(esc(line.replace(/^\s*(?:[-*+]|\d+[.)])\s+/, "")))}</li>`);
      continue;
    }
    flushQuote();
    flushList();
    if (line.trim()) paragraph.push(line);
    else flushParagraph();
  }
  flushParagraph();
  flushQuote();
  flushList();
  return out.join("");
}

/**
 * Markdown 转 HTML。全部文本先经 esc 转义再套标签。
 * streamFix 为 true 时，代码围栏为奇数个则在末尾补一个闭合围栏。
 */
export function mdRender(text: string | null | undefined, streamFix = false): string {
  let src = String(text ?? "");
  if (streamFix && ((src.match(/```/g) ?? []).length % 2 === 1)) src += "\n```";
  if (!src.trim()) return "";
  const segments = src.split("```");
  const out: string[] = [];
  segments.forEach((segment, index) => {
    out.push(index % 2 === 1 ? codeBlock(segment) : block(segment.split("\n")));
  });
  return out.join("");
}

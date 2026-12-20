import { describe, expect, it } from "vitest";

import { mdRender } from "./md";

describe("mdRender", () => {
  it("先转义再套标签", () => {
    expect(mdRender("a <b> & 'c'")).toBe('<p>a &lt;b&gt; &amp; &#39;c&#39;</p>');
    expect(mdRender('<img src=x onerror="alert(1)">')).toBe('<p>&lt;img src=x onerror=&quot;alert(1)&quot;&gt;</p>');
  });

  it("空文本返回空串", () => {
    expect(mdRender("")).toBe("");
    expect(mdRender("  \n ")).toBe("");
    expect(mdRender(null)).toBe("");
  });

  it("行内标记", () => {
    expect(mdRender("`code` **b** *i* [t](https://a.b)")).toBe(
      '<p><code>code</code> <strong>b</strong> <em>i</em> <a href="https://a.b" target="_blank" rel="noopener">t</a></p>',
    );
    expect(mdRender("[t](javascript:alert(1))")).toBe("<p>[t](javascript:alert(1))</p>");
  });

  it("标题、分隔线、引用、列表、表格", () => {
    expect(mdRender("## 标题")).toBe("<h2>标题</h2>");
    expect(mdRender("---")).toBe("<hr />");
    expect(mdRender("> 引用一\n> 引用二")).toBe("<blockquote><p>引用一\n引用二</p></blockquote>");
    expect(mdRender("- a\n- b")).toBe("<ul><li>a</li><li>b</li></ul>");
    expect(mdRender("1. a\n2. b")).toBe("<ol><li>a</li><li>b</li></ol>");
    expect(mdRender("| a | b |\n|---|---|\n| 1 | 2 |")).toBe(
      '<div class="md-table-wrap"><table class="md-table"><thead><tr><th>a</th><th>b</th></tr></thead><tbody><tr><td>1</td><td>2</td></tr></tbody></table></div>',
    );
  });

  it("代码块保留原文并带复制按钮", () => {
    const html = mdRender("```py\n<x>\n```");
    expect(html).toContain('<span class="md-code-lang">py</span>');
    expect(html).toContain('<button type="button" class="md-copy">');
    expect(html).toContain("<pre><code>&lt;x&gt;</code></pre>");
  });

  it("未闭合的代码围栏按代码块渲染，streamFix 只补闭合围栏", () => {
    const plain = mdRender("```js\nlet a");
    const fixed = mdRender("```js\nlet a", true);
    expect(plain).toContain('<span class="md-code-lang">js</span>');
    expect(plain).toContain('<span class="hljs-keyword">let</span> a');
    expect(fixed).toContain('<span class="hljs-keyword">let</span> a');
  });

  it("媒体标记转成标签", () => {
    const html = mdRender("好[表情:猫]和[语音:你好]");
    expect(html).toContain('data-kind="sticker"');
    expect(html).toContain('data-kind="voice"');
    expect(html).not.toContain("[表情:");
  });
});

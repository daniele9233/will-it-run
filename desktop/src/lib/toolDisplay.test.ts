import { describe, expect, it } from "vitest";

import { createdLines, editLines, toolDetail, toolFacts, toolLineCount, toolOutput, toolTitle } from "./toolDisplay";

describe("tool display", () => {
  it("names a tool in words, never as its wire name", () => {
    expect(toolTitle("write_file")).toBe("Write file");
    expect(toolTitle("run_python")).toBe("Run Python");
    expect(toolTitle("something_new")).toBe("Something new");
  });

  it("puts the path or command on one line and never the file text", () => {
    const code = "import os\nprint('hello')";
    expect(toolDetail("write_file", { path: "sistema.py", content: code })).toBe("sistema.py");
    // A script shows what it does, not its imports.
    expect(toolDetail("run_python", { code })).toBe("print('hello')");
    expect(toolLineCount("run_python", { code })).toBe(2);
    expect(toolDetail("powershell", { command: "Get-Date" })).toBe("Get-Date");
    expect(toolLineCount("write_file", { content: code })).toBe(2);
    expect(toolLineCount("read_file", { path: "a.txt" })).toBeNull();
  });

  it("keeps the long arguments out of the readable facts", () => {
    const facts = toolFacts({ path: "a.py", content: "import os", old: "a", new: "b" });
    expect(facts).toEqual([{ key: "path", value: "a.py" }]);
  });

  it("shows a new file as additions and an edit as a diff", () => {
    expect(createdLines("a\nb")).toEqual([
      { kind: "add", text: "a" },
      { kind: "add", text: "b" },
    ]);
    expect(editLines("a\nb\nc", "a\nB\nc")).toEqual([
      { kind: "same", text: "a" },
      { kind: "del", text: "b" },
      { kind: "add", text: "B" },
      { kind: "same", text: "c" },
    ]);
  });

  it("reads the last tool output, not the running one", () => {
    expect(toolOutput([{ payload: { output: "old" } }, { payload: { output: "new" } }])).toBe("new");
    expect(toolOutput([{ payload: { status: "running" } }])).toBeNull();
  });
});

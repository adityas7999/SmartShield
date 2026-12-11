import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
vi.mock("monaco-editor", () => ({}));
vi.mock("@monaco-editor/react", () => ({
  loader: { config: vi.fn() },
  DiffEditor: ({ loading }) => loading ?? null,
}));
import App from "./App.jsx";
const rules = ["TXO-001", "REN-001", "ACC-001", "UEC-001", "TMP-001"];
const report = {
  schemaVersion: "1.0.0",
  reportVersion: "1.0.0",
  status: "completed",
  source: { fileName: "Contract.sol" },
  ruleResults: rules.map((ruleId) => ({
    ruleId,
    status: "completed",
    reasons: [],
  })),
  findings: [],
  summary: {
    total: 0,
    byRule: Object.fromEntries(rules.map((r) => [r, 0])),
    bySeverity: { high: 0, medium: 0, low: 0 },
  },
  analysisLimitations: ["Zero findings is not a security guarantee."],
};
afterEach(() => {
  cleanup();
  window.sessionStorage.clear();
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
it("reports exact completed coverage for empty results", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(JSON.stringify(report))),
  );
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  expect(
    await screen.findByText(
      /No findings reported. Completed checks: TXO-001, REN-001, ACC-001, UEC-001, TMP-001/,
    ),
  ).toBeInTheDocument();
});
it("shows compiler diagnostics and recovers with another submission", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            detail: {
              code: "parse_failed",
              message: "Solidity compilation failed.",
              diagnostics: ["ParserError"],
              report: {
                ...report,
                status: "compilation_error",
                ruleResults: rules.map((ruleId) => ({
                  ruleId,
                  status: "failed",
                  reasons: ["Compiler failed"],
                })),
              },
            },
          }),
          { status: 422 },
        ),
      )
      .mockResolvedValueOnce(new Response(JSON.stringify(report))),
  );
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  expect(
    await screen.findByRole("heading", { name: "Compilation failed" }),
  ).toBeInTheDocument();
  expect(screen.getByText("ParserError")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  expect(await screen.findByText(/No findings reported/)).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
it("shows analyzer errors separately", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: { code: "analyzer_failure", message: "Engine failed" },
          }),
          { status: 502 },
        ),
      ),
  );
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  expect(await screen.findByText("Engine failed")).toBeInTheDocument();
  expect(screen.queryByText(/No findings reported/)).not.toBeInTheDocument();
});
it("keeps all same-line occurrences and prints all findings despite filters", async () => {
  const span = {
    available: true,
    file: "Contract.sol",
    line: 4,
    endLine: 4,
    column: 1,
    endColumn: 2,
    offset: 1,
    length: 1,
  };
  const findings = ["a", "b", "c"].map((id, i) => ({
    id,
    ruleId: i === 2 ? "TXO-001" : "UEC-001",
    title: `Finding ${id}`,
    severity: i === 2 ? "high" : "medium",
    confidence: "high",
    contract: "T",
    function: "f",
    primarySpan: span,
    evidence: [{ description: `Evidence ${id}`, span }],
    explanation: `Reason ${id}`,
    remediation: `Fix ${id}`,
    limitations: ["Bounded"],
  }));
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({
            ...report,
            findings,
            summary: { ...report.summary, total: 3 },
          }),
        ),
      ),
  );
  const print = vi.spyOn(window, "print").mockImplementation(() => {});
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("3 findings");
  expect(
    screen.getAllByRole("button", { name: /Select .* on line 4/ }),
  ).toHaveLength(3);
  fireEvent.change(screen.getByLabelText("Rule"), {
    target: { value: "UEC-001" },
  });
  expect(
    within(screen.getByRole("navigation", { name: "Findings" })).getAllByRole(
      "button",
    ),
  ).toHaveLength(2);
  expect(document.querySelectorAll(".print-findings article")).toHaveLength(3);
  fireEvent.click(screen.getByRole("button", { name: "Print report" }));
  expect(print).toHaveBeenCalledOnce();
});
it("invalidates the report when source identity changes", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(JSON.stringify(report))),
  );
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText(/No findings reported/);
  fireEvent.change(screen.getByLabelText("File name"), {
    target: { value: "Other.sol" },
  });
  expect(
    screen.queryByRole("region", { name: "Analysis report" }),
  ).not.toBeInTheDocument();
});

const sampleSpan = {
  available: true,
  file: "Contract.sol",
  line: 4,
  endLine: 4,
  column: 1,
  endColumn: 2,
  offset: 1,
  length: 1,
};

function makeFinding(ruleId = "TXO-001", id = "TXO-1") {
  return {
    id,
    ruleId,
    title: "Transaction origin used for authorization",
    severity: "high",
    confidence: "high",
    contract: "Vault",
    function: "withdraw",
    primarySpan: sampleSpan,
    evidence: [{ description: "Origin identity used", span: sampleSpan }],
    explanation: "tx.origin used in require",
    remediation: "Use msg.sender instead",
    limitations: ["Bounded"],
  };
}

function makeReportWithFinding(finding) {
  return {
    ...report,
    findings: [finding],
    summary: {
      ...report.summary,
      total: 1,
      byRule: { ...report.summary.byRule, [finding.ruleId]: 1 },
    },
  };
}

it("navigates to remediation comparison view, toggles unified diff, and flags new finding IDs", async () => {
  const finding = makeFinding("TMP-001", "TMP-1");
  const reportWithFinding = makeReportWithFinding(finding);

  const remediationResponse = {
    status: "verified",
    findingId: "TMP-1",
    ruleId: "TMP-001",
    function: "withdraw",
    fileName: "Contract.sol",
    explanation: "Replaced == with >= for timestamp check.",
    originalSource: "require(block.timestamp == deadline);",
    patchedSource: "require(block.timestamp >= deadline);",
    diff: "--- a/Contract.sol\n+++ b/Contract.sol\n- require(block.timestamp == deadline);\n+ require(block.timestamp >= deadline);",
    compilationPassed: true,
    targetEliminated: true,
    remainingFindingsCount: 1,
    reverified: true,
    beforeStatus: "completed",
    afterStatus: "partial",
    beforeRuleResults: rules.map((ruleId) => ({ ruleId, status: "completed", reasons: [] })),
    afterRuleResults: rules.map((ruleId) => ({
      ruleId,
      status: ruleId === "ACC-001" ? "unsupported" : "completed",
      reasons: [],
    })),
    beforeSummary: reportWithFinding.summary,
    afterSummary: {
      total: 1,
      byRule: { ...report.summary.byRule, "ACC-001": 1 },
      bySeverity: { high: 1, medium: 0, low: 0 },
    },
    beforeFindings: [{ id: "TMP-1", ruleId: "TMP-001", function: "withdraw", title: finding.title }],
    afterFindings: [{ id: "ACC-NEW-99", ruleId: "ACC-001", function: "withdraw", title: "New finding" }],
  };

  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (url) => {
      if (String(url).endsWith("/api/remediate")) {
        return new Response(JSON.stringify(remediationResponse));
      }
      return new Response(JSON.stringify(reportWithFinding));
    }),
  );

  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("1 finding");

  const editorBefore = screen.getByLabelText("Solidity source code").value;
  const remediateBtn = await screen.findByRole("button", { name: "Auto-remediate" });
  fireEvent.click(remediateBtn);

  expect(await screen.findByRole("heading", { name: "Remediation Comparison" })).toBeInTheDocument();
  expect(screen.getByText("Detector cleared")).toBeInTheDocument();
  expect(screen.getByText(/TMP-001 · withdraw · Contract\.sol/)).toBeInTheDocument();
  expect(screen.getByText(/Detector cleared\. Behavior is not verified\. Review this patch before use\./)).toBeInTheDocument();
  expect(screen.getByText(/This patch can change contract behavior\./)).toBeInTheDocument();

  // Verification panel checks
  const verif = screen.getByRole("complementary", { name: "Verification" });
  expect(within(verif).getAllByText("yes")).toHaveLength(2);
  expect(within(verif).getByText("completed → partial")).toBeInTheDocument();
  expect(within(verif).getByText(/ACC-NEW-99/)).toBeInTheDocument();

  // Toggle unified diff
  const toggleBtn = screen.getByRole("button", { name: "Unified diff" });
  fireEvent.click(toggleBtn);
  expect(screen.getByLabelText("Unified diff")).toHaveTextContent("- require(block.timestamp == deadline);");

  // Discard keeps original untouched
  fireEvent.click(screen.getByRole("button", { name: "Discard" }));
  expect(await screen.findByLabelText("Solidity source code")).toHaveValue(editorBefore);
});

it("applies patch to editor and supports undo", async () => {
  const finding = makeFinding("TXO-001", "TXO-1");
  const reportWithFinding = makeReportWithFinding(finding);
  const patchedCode = "// patched\ncontract Patched {}";

  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (url) => {
      if (String(url).endsWith("/api/remediate")) {
        return new Response(
          JSON.stringify({
            status: "verified",
            findingId: "TXO-1",
            ruleId: "TXO-001",
            function: "withdraw",
            fileName: "Contract.sol",
            explanation: "Replaced tx.origin with msg.sender.",
            originalSource: "original",
            patchedSource: patchedCode,
            diff: "--- a/Contract.sol\n+++ b/Contract.sol\n- tx.origin\n+ msg.sender",
            compilationPassed: true,
            targetEliminated: true,
            remainingFindingsCount: 0,
            reverified: true,
            beforeStatus: "completed",
            afterStatus: "completed",
            beforeRuleResults: [],
            afterRuleResults: [],
            beforeSummary: reportWithFinding.summary,
            afterSummary: report.summary,
            beforeFindings: [{ id: "TXO-1", ruleId: "TXO-001", function: "withdraw" }],
            afterFindings: [],
          }),
        );
      }
      return new Response(JSON.stringify(reportWithFinding));
    }),
  );

  render(<App />);
  const initialSource = screen.getByLabelText("Solidity source code").value;
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("1 finding");
  fireEvent.click(await screen.findByRole("button", { name: "Auto-remediate" }));

  const applyBtn = await screen.findByRole("button", { name: "Apply patch" });
  expect(document.activeElement).toBe(applyBtn);
  fireEvent.click(applyBtn);

  const editor = await screen.findByLabelText("Solidity source code");
  expect(editor).toHaveValue(patchedCode);

  const undoBtn = screen.getByRole("button", { name: "Undo patch" });
  fireEvent.click(undoBtn);
  expect(screen.getByLabelText("Solidity source code")).toHaveValue(initialSource);
});

it.each([
  [
    "no patch generated",
    {
      status: "unverified",
      diff: "",
      compilationPassed: false,
      targetEliminated: false,
      error: "No patch could be safely generated for this finding.",
    },
    "No patch generated",
    "No patch could be safely generated for this finding.",
  ],
  [
    "compilation_failed",
    {
      status: "compilation_failed",
      diff: "--- a\n+++ b",
      compilationPassed: false,
      targetEliminated: false,
      error: "ParserError: Expected ';' at line 12",
    },
    "Patch failed Solidity compilation",
    "ParserError: Expected ';' at line 12",
  ],
  [
    "target still detected",
    {
      status: "unverified",
      diff: "--- a\n+++ b\n- x\n+ y",
      compilationPassed: true,
      targetEliminated: false,
      remainingFindingsCount: 1,
      afterFindings: [
        { id: "TXO-1", ruleId: "TXO-001", function: "withdraw", title: "Still flagged", primarySpan: { line: 10 } },
      ],
    },
    "Target finding still detected",
    "Still flagged",
  ],
  [
    "analyzer_failed",
    {
      status: "analyzer_failed",
      diff: "--- a\n+++ b",
      compilationPassed: true,
      targetEliminated: false,
      error: "Re-verification analyzer check failed: timeout",
    },
    "Re-verification analyzer failed",
    "Re-verification analyzer check failed: timeout",
  ],
])("handles failure state: %s", async (_name, remPayload, headingText, detailText) => {
  const finding = makeFinding("TXO-001", "TXO-1");
  const reportWithFinding = makeReportWithFinding(finding);

  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (url) => {
      if (String(url).endsWith("/api/remediate")) {
        return new Response(
          JSON.stringify({
            findingId: "TXO-1",
            ruleId: "TXO-001",
            function: "withdraw",
            fileName: "Contract.sol",
            ...remPayload,
          }),
        );
      }
      return new Response(JSON.stringify(reportWithFinding));
    }),
  );

  render(<App />);
  const originalValue = screen.getByLabelText("Solidity source code").value;
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("1 finding");
  fireEvent.click(await screen.findByRole("button", { name: "Auto-remediate" }));

  expect(await screen.findByRole("heading", { name: headingText })).toBeInTheDocument();
  expect(screen.getByText(new RegExp(detailText.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))).toBeInTheDocument();
  expect(screen.getByText("Original code remains untouched.")).toBeInTheDocument();

  const backBtn = screen.getByRole("button", { name: "Back to findings" });
  expect(document.activeElement).toBe(backBtn);
  fireEvent.click(backBtn);
  expect(await screen.findByLabelText("Solidity source code")).toHaveValue(originalValue);
});

it("recovers comparison state across refresh and shows expired message when storage is missing", async () => {
  const finding = makeFinding("TXO-001", "TXO-1");
  const reportWithFinding = makeReportWithFinding(finding);

  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (url) => {
      if (String(url).endsWith("/api/remediate")) {
        return new Response(
          JSON.stringify({
            status: "verified",
            findingId: "TXO-1",
            ruleId: "TXO-001",
            function: "withdraw",
            fileName: "Contract.sol",
            explanation: "Replaced tx.origin.",
            originalSource: "orig",
            patchedSource: "patched",
            diff: "--- a\n+++ b\n- orig\n+ patched",
            compilationPassed: true,
            targetEliminated: true,
            remainingFindingsCount: 0,
            reverified: true,
          }),
        );
      }
      return new Response(JSON.stringify(reportWithFinding));
    }),
  );

  const { unmount } = render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("1 finding");
  fireEvent.click(await screen.findByRole("button", { name: "Auto-remediate" }));
  await screen.findByRole("heading", { name: "Remediation Comparison" });

  // Simulate browser refresh with sessionStorage intact
  unmount();
  render(<App />);
  expect(screen.getByRole("heading", { name: "Remediation Comparison" })).toBeInTheDocument();

  // Simulate refresh with lost sessionStorage
  cleanup();
  window.sessionStorage.clear();
  window.location.hash = "#remediation";
  render(<App />);
  expect(screen.getByRole("heading", { name: "Result expired, re-run remediation" })).toBeInTheDocument();
});

it("collective remediate-all: renders per-finding statuses, default-unchecks ACC-001/TMP-001, recomputes on checkbox toggle, and supports Apply selected and Discard", async () => {
  const f1 = makeFinding("TXO-001", "TXO-1");
  const f2 = makeFinding("REN-001", "REN-1");
  const f3 = makeFinding("ACC-001", "ACC-1");
  const f4 = makeFinding("UEC-001", "UEC-1");
  const multiReport = {
    ...report,
    findings: [f1, f2, f3, f4],
    summary: {
      total: 4,
      byRule: { "TXO-001": 1, "REN-001": 1, "ACC-001": 1, "UEC-001": 1, "TMP-001": 0 },
      bySeverity: { high: 3, medium: 1, low: 0 },
    },
  };

  const makeCollectiveResp = (excluded = []) => ({
    status: "verified",
    fileName: "Contract.sol",
    originalSource: "// orig",
    finalPatchedSource: excluded.includes("TXO-1") ? "// patched-without-txo" : "// patched-safe-3",
    combinedDiff: excluded.includes("TXO-1") ? "--- a\n+++ b\n+ patched-without-txo" : "--- a\n+++ b\n+ patched-safe-3",
    perFinding: [
      { findingId: "TXO-1", ruleId: "TXO-001", function: "withdraw", status: excluded.includes("TXO-1") ? "skipped_conflict" : "applied", reason: "Cleared", diffHunk: "@@ -1,1 +1,1 @@", riskNote: "" },
      { findingId: "REN-1", ruleId: "REN-001", function: "withdraw", status: "applied", reason: "Cleared", diffHunk: "@@ -5,1 +5,1 @@", riskNote: "" },
      { findingId: "ACC-1", ruleId: "ACC-001", function: "setOwner", status: excluded.includes("ACC-1") ? "skipped_conflict" : "applied", reason: "Cleared", diffHunk: "@@ -9,1 +9,1 @@", riskNote: "This patch can change contract behavior." },
      { findingId: "UEC-1", ruleId: "UEC-001", function: "forward", status: "no_patch", reason: "Call structure not recognized.", diffHunk: "", riskNote: "" },
    ],
    compiles: true,
    beforeStatus: "completed",
    afterStatus: "completed",
    beforeRuleResults: [],
    afterRuleResults: [],
    beforeSummary: multiReport.summary,
    afterSummary: { total: 1, byRule: { "TXO-001": excluded.includes("TXO-1") ? 1 : 0, "REN-001": 0, "ACC-001": 1, "UEC-001": 1, "TMP-001": 0 }, bySeverity: { high: 1, medium: 0, low: 0 } },
    beforeFindings: multiReport.findings,
    afterFindings: [{ id: "ACC-1", ruleId: "ACC-001", function: "setOwner" }],
    newFindingIds: [],
    remainingFindingsCount: 1,
    counts: { attempted: 4, applied: excluded.includes("TXO-1") ? 1 : 2, failed: 1 },
  });

  const fetchMock = vi.fn().mockImplementation(async (url, opts) => {
    if (String(url).endsWith("/api/remediate/all")) {
      const body = JSON.parse(opts.body);
      return new Response(JSON.stringify(makeCollectiveResp(body.excludedFindingIds || [])));
    }
    return new Response(JSON.stringify(multiReport));
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<App />);
  const origEditorVal = screen.getByLabelText("Solidity source code").value;
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("4 findings");

  fireEvent.click(await screen.findByRole("button", { name: "Auto-remediate all" }));
  expect(await screen.findByRole("heading", { name: "Collective Remediation Comparison" })).toBeInTheDocument();

  // ACC-001 should be unchecked by default; TXO-001 and REN-001 checked; UEC-001 has no_patch (no checkbox)
  const txoBox = screen.getByRole("checkbox", { name: /Include TXO-001 patch/ });
  const renBox = screen.getByRole("checkbox", { name: /Include REN-001 patch/ });
  const accBox = screen.getByRole("checkbox", { name: /Include ACC-001 patch/ });
  expect(txoBox).toBeChecked();
  expect(renBox).toBeChecked();
  expect(accBox).not.toBeChecked();
  expect(screen.getByText(/Call structure not recognized/)).toBeInTheDocument();

  // Uncheck TXO-001 -> triggers backend recompute
  fireEvent.click(txoBox);
  await screen.findByText((_, el) => el?.tagName === "DIV" && el?.textContent === "Applied: 1");

  // Discard leaves original source unchanged
  fireEvent.click(screen.getByRole("button", { name: "Discard" }));
  expect(await screen.findByLabelText("Solidity source code")).toHaveValue(origEditorVal);

  // Re-run and Apply selected
  fireEvent.click(await screen.findByRole("button", { name: "Auto-remediate all" }));
  await screen.findByRole("heading", { name: "Collective Remediation Comparison" });
  fireEvent.click(screen.getByRole("button", { name: "Apply selected" }));
  expect(await screen.findByLabelText("Solidity source code")).toHaveValue("// patched-safe-3");
});

it("collective remediate-all: shows combined_failed fallback action", async () => {
  const f1 = makeFinding("TXO-001", "TXO-1");
  const multiReport = makeReportWithFinding(f1);

  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (url) => {
      if (String(url).endsWith("/api/remediate/all")) {
        return new Response(
          JSON.stringify({
            status: "combined_failed",
            error: "Combined compilation error: duplicate symbol",
            fileName: "Contract.sol",
            originalSource: "// orig",
            finalPatchedSource: "// broken",
            lastCompilingSource: "// last-compiling",
            combinedDiff: "--- a\n+++ b",
            perFinding: [{ findingId: "TXO-1", ruleId: "TXO-001", function: "withdraw", status: "applied", reason: "Cleared", diffHunk: "", riskNote: "" }],
            compiles: false,
            counts: { attempted: 1, applied: 1, failed: 0 },
          }),
        );
      }
      return new Response(JSON.stringify(multiReport));
    }),
  );

  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analyze contract" }));
  await screen.findByText("1 finding");
  fireEvent.click(await screen.findByRole("button", { name: "Auto-remediate all" }));

  expect(await screen.findByRole("heading", { name: "Combined patched source failed to compile" })).toBeInTheDocument();
  expect(screen.getByText(/Combined compilation error: duplicate symbol/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Apply only patches that compile individually" }));
  expect(await screen.findByLabelText("Solidity source code")).toHaveValue("// last-compiling");
});

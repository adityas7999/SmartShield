import { useEffect, useRef, useState } from "react";
import { DiffEditor, loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";

loader.config({ monaco });

const RULES = ["TXO-001", "REN-001", "ACC-001", "UEC-001", "TMP-001"];

const COLLECTIVE_STATUS_META = {
  applied: { className: "badge-cleared", icon: "✓", label: "Applied (detector cleared)" },
  no_patch: { className: "badge-warning", icon: "!", label: "No patch" },
  compile_failed: { className: "badge-failed", icon: "✕", label: "Compile failed" },
  still_detected: { className: "badge-warning", icon: "⚠", label: "Still detected" },
  analyzer_failed: { className: "badge-failed", icon: "✕", label: "Analyzer failed" },
  skipped_conflict: { className: "badge-warning", icon: "⊘", label: "Skipped / Deselected" },
};

function getFailureKind(result) {
  if (!result) return null;
  if (result.status === "network_error" || result.status === "analyzer_failed") {
    return "analyzer_or_network";
  }
  if (result.status === "compilation_failed") {
    return "compilation_failed";
  }
  if (result.status === "unverified" && (!result.diff || !result.diff.trim())) {
    return "no_patch";
  }
  if (
    (result.status === "unverified" && result.targetEliminated === false) ||
    (result.compilationPassed && result.targetEliminated === false)
  ) {
    return "target_still_detected";
  }
  if (result.status !== "verified" && result.status !== "clean") {
    return "analyzer_or_network";
  }
  return null;
}

function getStatusBadge(result, failureKind) {
  if (!failureKind && result?.status === "verified") {
    return {
      className: "badge-cleared",
      icon: "✓",
      label: "Detector cleared",
    };
  }
  if (failureKind === "compilation_failed") {
    return {
      className: "badge-failed",
      icon: "✕",
      label: "Compilation failed",
    };
  }
  if (failureKind === "target_still_detected") {
    return {
      className: "badge-warning",
      icon: "⚠",
      label: "Target still detected",
    };
  }
  if (failureKind === "no_patch") {
    return {
      className: "badge-warning",
      icon: "!",
      label: "No patch generated",
    };
  }
  return {
    className: "badge-failed",
    icon: "✕",
    label: "Analyzer failed",
  };
}

function parseHunkLine(diffHunk) {
  if (!diffHunk) return 1;
  const m = diffHunk.match(/@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,\d+)?\s+@@/);
  return m ? Number(m[1]) : 1;
}

function SideBySideFallback({ originalSource, patchedSource }) {
  const origLines = (originalSource || "").split("\n");
  const patchLines = (patchedSource || "").split("\n");
  const maxLines = Math.max(origLines.length, patchLines.length);

  return (
    <div className="side-by-side-fallback" aria-label="Side-by-side diff">
      <div className="diff-pane">
        <div className="diff-pane-title">Original</div>
        <pre className="diff-pre">
          {Array.from({ length: maxLines }, (_, i) => {
            const line = origLines[i] ?? "";
            const changed = origLines[i] !== patchLines[i];
            return (
              <div
                key={`orig-${i}`}
                className={`diff-line ${changed ? "diff-del" : ""}`}
              >
                <span className="diff-ln">{i + 1}</span>
                <span>{line || " "}</span>
              </div>
            );
          })}
        </pre>
      </div>
      <div className="diff-pane">
        <div className="diff-pane-title">Patched</div>
        <pre className="diff-pre">
          {Array.from({ length: maxLines }, (_, i) => {
            const line = patchLines[i] ?? "";
            const changed = origLines[i] !== patchLines[i];
            return (
              <div
                key={`patch-${i}`}
                id={`patched-line-${i + 1}`}
                className={`diff-line ${changed ? "diff-add" : ""}`}
              >
                <span className="diff-ln">{i + 1}</span>
                <span>{line || " "}</span>
              </div>
            );
          })}
        </pre>
      </div>
    </div>
  );
}

function CollectiveComparisonView({
  state,
  onApplyPatch,
  onDiscard,
  onRecomputeCollective,
}) {
  const [unifiedMode, setUnifiedMode] = useState(false);
  const [copied, setCopied] = useState(false);
  const [recomputing, setRecomputing] = useState(false);
  const [recomputeError, setRecomputeError] = useState(null);
  const primaryActionRef = useRef(null);
  const diffEditorRef = useRef(null);

  const result = state.result;
  const applicableIds = state.applicableIds || [];
  const checkedIds = state.checkedIds || [];
  const checkedSet = new Set(checkedIds);
  const applicableSet = new Set(applicableIds);

  const perFinding = Array.isArray(result.perFinding) ? result.perFinding : [];
  const counts = result.counts || {
    attempted: perFinding.length,
    applied: perFinding.filter((p) => p.status === "applied").length,
    failed: perFinding.filter((p) =>
      ["no_patch", "compile_failed", "still_detected", "analyzer_failed"].includes(p.status),
    ).length,
  };

  const isNetworkOrAnalyzer =
    result.status === "network_error" || result.status === "analyzer_failed";
  const isCombinedFailed = result.status === "combined_failed";
  const isNothingPatched =
    !isNetworkOrAnalyzer &&
    !isCombinedFailed &&
    counts.applied === 0 &&
    (result.status === "clean" ||
      (perFinding.length > 0 && perFinding.every((p) => p.status === "no_patch")));
  const isAllFailed =
    !isNetworkOrAnalyzer &&
    !isCombinedFailed &&
    !isNothingPatched &&
    counts.applied === 0 &&
    applicableIds.length === 0;

  const hasCollectiveFailure =
    isNetworkOrAnalyzer || isCombinedFailed || isNothingPatched || isAllFailed;

  useEffect(() => {
    primaryActionRef.current?.focus();
  }, [hasCollectiveFailure]);

  const beforeSummary = result.beforeSummary?.byRule ?? {};
  const afterSummary = result.afterSummary?.byRule ?? {};
  const newFindingIds = Array.isArray(result.newFindingIds)
    ? result.newFindingIds
    : [];

  function scrollToHunk(diffHunk) {
    const line = parseHunkLine(diffHunk);
    if (diffEditorRef.current?.getModifiedEditor) {
      diffEditorRef.current.getModifiedEditor().revealLineInCenter(line);
      return;
    }
    document
      .getElementById(`patched-line-${line}`)
      ?.scrollIntoView?.({ behavior: "smooth", block: "center" });
  }

  async function handleToggleCheckbox(findingId) {
    const nextChecked = checkedSet.has(findingId)
      ? checkedIds.filter((id) => id !== findingId)
      : [...checkedIds, findingId];
    const excludedIds = applicableIds.filter((id) => !nextChecked.includes(id));

    setRecomputing(true);
    setRecomputeError(null);
    try {
      await onRecomputeCollective(nextChecked, excludedIds);
    } catch (err) {
      setRecomputeError(err?.message || "Failed to recompute combined patch.");
    } finally {
      setRecomputing(false);
    }
  }

  async function handleCopyCombinedDiff() {
    const text = result.combinedDiff || result.finalPatchedSource || "";
    try {
      await navigator.clipboard?.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  const badge = isNetworkOrAnalyzer
    ? { className: "badge-failed", icon: "✕", label: "Analyzer failed" }
    : isCombinedFailed
      ? { className: "badge-failed", icon: "✕", label: "Combined compile failed" }
      : isNothingPatched || isAllFailed
        ? { className: "badge-warning", icon: "!", label: "No patches applied" }
        : { className: "badge-cleared", icon: "✓", label: "Detector cleared" };

  return (
    <section
      className="remediation-comparison-view"
      aria-label="Remediation comparison"
    >
      <header className="comparison-header">
        <div className="comparison-meta">
          <div className="eyebrow">
            COLLECTIVE REMEDIATION · {result.fileName || state.fileName || "Contract.sol"}
          </div>
          <h2>Collective Remediation Comparison</h2>
        </div>
        <span className={`status-badge ${badge.className}`}>
          <span aria-hidden="true">{badge.icon}</span> {badge.label}
        </span>
      </header>

      <div className="permanent-notice" role="note">
        <strong>Notice:</strong> Detector cleared. Behavior is not verified.
        Review before use.
      </div>

      {recomputing && (
        <div className="recomputing-banner" role="status" aria-live="polite">
          <span className="spinner-dot" aria-hidden="true" /> Recomputing combined patch and re-verifying…
        </div>
      )}

      {recomputeError && (
        <div className="remediation-error-msg" role="alert">
          ✕ {recomputeError}
        </div>
      )}

      {hasCollectiveFailure ? (
        <div className="remediation-failure-card" role="alert">
          {isNothingPatched && (
            <>
              <h3>Nothing could be patched</h3>
              <p>
                No automated patch templates matched the remaining findings in this contract.
              </p>
            </>
          )}
          {isAllFailed && (
            <>
              <h3>All patches failed</h3>
              <p>
                Every candidate patch failed compilation or did not clear its target detector.
              </p>
            </>
          )}
          {isCombinedFailed && (
            <>
              <h3>Combined patched source failed to compile</h3>
              <p>
                Individual patches compiled separately, but the combined result failed Solidity compilation.
              </p>
              <details className="compiler-error-details">
                <summary>Compiler error details</summary>
                <pre>{result.error || "Unknown compilation error."}</pre>
              </details>
            </>
          )}
          {isNetworkOrAnalyzer && (
            <>
              <h3>
                {result.status === "network_error"
                  ? "Network or server error"
                  : "Re-verification analyzer failed"}
              </h3>
              <p>
                <strong>Backend reason:</strong>{" "}
                {result.error || "Unable to complete collective remediation."}
              </p>
            </>
          )}

          {perFinding.length > 0 && (
            <ul className="collective-per-finding-list">
              {perFinding.map((item) => {
                const meta =
                  COLLECTIVE_STATUS_META[item.status] ||
                  COLLECTIVE_STATUS_META.analyzer_failed;
                return (
                  <li key={item.findingId} className="collective-finding-item">
                    <span className={`status-badge ${meta.className}`}>
                      <span aria-hidden="true">{meta.icon}</span> {meta.label}
                    </span>{" "}
                    <strong>{item.ruleId}</strong> ({item.function}) — {item.reason}
                  </li>
                );
              })}
            </ul>
          )}

          <p className="untouched-note">Original code remains untouched.</p>
          <div className="comparison-actions">
            {isCombinedFailed && result.lastCompilingSource && (
              <button
                ref={primaryActionRef}
                type="button"
                className="primary-button"
                onClick={() => onApplyPatch(result.lastCompilingSource)}
              >
                Apply only patches that compile individually
              </button>
            )}
            <button
              ref={!isCombinedFailed || !result.lastCompilingSource ? primaryActionRef : undefined}
              type="button"
              className={isCombinedFailed ? "secondary-button" : "primary-button"}
              onClick={onDiscard}
            >
              Back to findings
            </button>
          </div>
        </div>
      ) : (
        <>
          <div className="collective-summary-bar" aria-label="Collective summary">
            <div>
              <strong>Attempted:</strong> {counts.attempted}
            </div>
            <div>
              <strong>Applied:</strong> {counts.applied}
            </div>
            <div>
              <strong>Failed:</strong> {counts.failed}
            </div>
            <div>
              <strong>Compiles:</strong> {result.compiles ? "yes" : "no"}
            </div>
            <div>
              <strong>Coverage:</strong> {result.beforeStatus ?? "unknown"} →{" "}
              {result.afterStatus ?? "unavailable"}
            </div>
            <div>
              <strong>New findings:</strong>{" "}
              {newFindingIds.length > 0 ? (
                <span className="status-badge badge-warning">
                  <span aria-hidden="true">⚠</span> {newFindingIds.join(", ")}
                </span>
              ) : (
                "None"
              )}
            </div>
          </div>

          <div className="comparison-grid">
            <div className="diff-section">
              <div className="diff-toolbar">
                <span>
                  {unifiedMode
                    ? "Combined Unified Diff"
                    : "Combined Side-by-Side Diff (Monaco)"}
                </span>
                <button
                  type="button"
                  className="secondary-button"
                  aria-pressed={unifiedMode}
                  onClick={() => setUnifiedMode((prev) => !prev)}
                >
                  {unifiedMode ? "Side-by-side diff" : "Unified diff"}
                </button>
              </div>

              {unifiedMode ? (
                <pre className="diff-pre" aria-label="Unified diff">
                  {(result.combinedDiff || "")
                    .split("\n")
                    .map((line, idx) => {
                      let cls = "diff-line";
                      if (line.startsWith("+") && !line.startsWith("+++"))
                        cls += " diff-add";
                      else if (line.startsWith("-") && !line.startsWith("---"))
                        cls += " diff-del";
                      else if (line.startsWith("@@")) cls += " diff-meta";
                      return (
                        <div key={idx} className={cls}>
                          {line || " "}
                        </div>
                      );
                    })}
                </pre>
              ) : (
                <div className="monaco-diff-wrapper">
                  <DiffEditor
                    height="400px"
                    language="sol"
                    original={result.originalSource || ""}
                    modified={result.finalPatchedSource || ""}
                    keepCurrentOriginalModel={true}
                    keepCurrentModifiedModel={true}
                    onMount={(editor) => {
                      diffEditorRef.current = editor;
                    }}
                    options={{
                      readOnly: true,
                      renderSideBySide: true,
                      minimap: { enabled: false },
                      scrollBeyondLastLine: false,
                    }}
                    loading={
                      <SideBySideFallback
                        originalSource={result.originalSource}
                        patchedSource={result.finalPatchedSource}
                      />
                    }
                  />
                </div>
              )}
            </div>

            <aside className="verification-panel" aria-label="Verification">
              <h3>Findings & Patches</h3>
              <ul className="collective-per-finding-list">
                {perFinding.map((item) => {
                  const hasCheckbox = applicableSet.has(item.findingId);
                  const isChecked = checkedSet.has(item.findingId);
                  const meta =
                    COLLECTIVE_STATUS_META[item.status] ||
                    COLLECTIVE_STATUS_META.analyzer_failed;
                  return (
                    <li key={item.findingId} className="collective-finding-item">
                      <div className="collective-item-row">
                        {hasCheckbox && (
                          <input
                            type="checkbox"
                            aria-label={`Include ${item.ruleId} patch for ${item.function}`}
                            checked={isChecked}
                            disabled={recomputing}
                            onChange={() => handleToggleCheckbox(item.findingId)}
                          />
                        )}
                        <button
                          type="button"
                          className="text-button collective-item-btn"
                          onClick={() => scrollToHunk(item.diffHunk)}
                        >
                          <strong>{item.ruleId}</strong> · {item.function}
                        </button>
                        <span className={`status-badge ${meta.className}`}>
                          <span aria-hidden="true">{meta.icon}</span> {meta.label}
                        </span>
                      </div>
                      {item.status !== "applied" && item.reason && (
                        <div className="collective-item-reason">{item.reason}</div>
                      )}
                      {item.riskNote && (
                        <div className="behavior-warning compact">
                          <span aria-hidden="true">⚠</span> {item.riskNote}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>

              <h4>Findings before → after per rule</h4>
              <table className="verification-table">
                <thead>
                  <tr>
                    <th>Rule</th>
                    <th>Before</th>
                    <th>After</th>
                  </tr>
                </thead>
                <tbody>
                  {RULES.map((r) => (
                    <tr key={r}>
                      <td>
                        <code>{r}</code>
                      </td>
                      <td>{beforeSummary[r] ?? 0}</td>
                      <td>{afterSummary[r] ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </aside>
          </div>

          <div className="comparison-actions">
            <button
              ref={primaryActionRef}
              type="button"
              className="primary-button"
              disabled={recomputing || checkedIds.length === 0}
              onClick={() => onApplyPatch(result.finalPatchedSource)}
            >
              Apply selected
            </button>
            <button
              type="button"
              className="secondary-button"
              disabled={recomputing}
              onClick={onDiscard}
            >
              Discard
            </button>
            <button
              type="button"
              className="secondary-button"
              onClick={handleCopyCombinedDiff}
            >
              {copied ? "Copied diff" : "Copy combined diff"}
            </button>
          </div>
        </>
      )}
    </section>
  );
}

export default function RemediationComparisonView({
  state,
  onApplyPatch,
  onDiscard,
  onRecomputeCollective,
}) {
  const [unifiedMode, setUnifiedMode] = useState(false);
  const [copied, setCopied] = useState(false);
  const primaryActionRef = useRef(null);

  const expired = Boolean(state?.expired);
  const isCollective = state?.mode === "collective" && !expired && state?.result;
  const result = state?.result ?? null;
  const failureKind = expired || isCollective ? null : getFailureKind(result);
  const isSuccess = !expired && !isCollective && !failureKind && result?.status === "verified";

  useEffect(() => {
    if (!isCollective) {
      primaryActionRef.current?.focus();
    }
  }, [expired, isCollective, isSuccess, failureKind]);

  if (expired || !result) {
    return (
      <section
        className="remediation-comparison-view"
        aria-label="Remediation comparison"
      >
        <div className="remediation-failure-card" role="alert">
          <div className="comparison-header">
            <div>
              <span className="status-badge badge-warning">
                <span aria-hidden="true">!</span> Result expired
              </span>
              <h2>Result expired, re-run remediation</h2>
            </div>
          </div>
          <p>
            The remediation comparison state is no longer available in this
            session. Your original contract source has not been modified.
          </p>
          <div className="comparison-actions">
            <button
              ref={primaryActionRef}
              type="button"
              className="primary-button"
              onClick={onDiscard}
            >
              Back to findings
            </button>
          </div>
        </div>
      </section>
    );
  }

  if (isCollective) {
    return (
      <CollectiveComparisonView
        state={state}
        onApplyPatch={onApplyPatch}
        onDiscard={onDiscard}
        onRecomputeCollective={onRecomputeCollective}
      />
    );
  }

  const ruleId = result.ruleId || state.ruleId || "Unknown rule";
  const funcName = result.function || state.functionName || "Contract-level";
  const fileName = result.fileName || state.fileName || "Contract.sol";
  const badge = getStatusBadge(result, failureKind);

  const beforeFindings = Array.isArray(result.beforeFindings)
    ? result.beforeFindings
    : [];
  const afterFindings = Array.isArray(result.afterFindings)
    ? result.afterFindings
    : [];
  const beforeIds = new Set(beforeFindings.map((f) => f.id).filter(Boolean));
  const newFindingIds = afterFindings
    .map((f) => f.id)
    .filter((id) => id && !beforeIds.has(id));

  const beforeByRule = result.beforeSummary?.byRule ?? {};
  const afterByRule = result.afterSummary?.byRule ?? {};
  const beforeRuleMap = Object.fromEntries(
    (result.beforeRuleResults || []).map((r) => [r.ruleId, r.status]),
  );
  const afterRuleMap = Object.fromEntries(
    (result.afterRuleResults || []).map((r) => [r.ruleId, r.status]),
  );

  const remainingTargetFindings = afterFindings.filter(
    (f) =>
      f.id === result.findingId ||
      (f.ruleId === ruleId && f.function === funcName),
  );

  async function handleCopyDiff() {
    const textToCopy = result.diff || result.patchedSource || "";
    try {
      await navigator.clipboard?.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <section
      className="remediation-comparison-view"
      aria-label="Remediation comparison"
    >
      <header className="comparison-header">
        <div className="comparison-meta">
          <div className="eyebrow">
            {ruleId} · {funcName} · {fileName}
          </div>
          <h2>Remediation Comparison</h2>
        </div>
        <span className={`status-badge ${badge.className}`}>
          <span aria-hidden="true">{badge.icon}</span> {badge.label}
        </span>
      </header>

      <div className="permanent-notice" role="note">
        <strong>Notice:</strong> Detector cleared. Behavior is not verified.
        Review this patch before use.
      </div>

      {(ruleId === "TMP-001" || ruleId === "ACC-001") && (
        <div className="behavior-warning" role="alert">
          <span aria-hidden="true">⚠</span> This patch can change contract
          behavior.
        </div>
      )}

      {failureKind && (
        <div className="remediation-failure-card" role="alert">
          {failureKind === "no_patch" && (
            <>
              <h3>No patch generated</h3>
              <p>
                <strong>Backend reason:</strong>{" "}
                {result.error ||
                  result.explanation ||
                  "No patch could be generated for this finding."}
              </p>
            </>
          )}

          {failureKind === "compilation_failed" && (
            <>
              <h3>Patch failed Solidity compilation</h3>
              <p>
                <strong>Backend reason:</strong> Candidate patch did not compile.
                Original source remains untouched.
              </p>
              <details className="compiler-error-details">
                <summary>Compiler error details</summary>
                <pre>{result.error || "Unknown compilation error."}</pre>
              </details>
            </>
          )}

          {failureKind === "target_still_detected" && (
            <>
              <h3>Target finding still detected</h3>
              <p>
                <strong>Backend reason:</strong>{" "}
                {result.error ||
                  `Target rule ${ruleId} was still detected after re-scanning the patched source.`}
              </p>
              {remainingTargetFindings.length > 0 ? (
                <ul className="remaining-findings-list">
                  {remainingTargetFindings.map((f, idx) => (
                    <li key={f.id || idx}>
                      <code>{f.ruleId}</code> in <code>{f.function}</code>:{" "}
                      {f.title || f.id}
                      {f.primarySpan?.line
                        ? ` (line ${f.primarySpan.line})`
                        : ""}
                    </li>
                  ))}
                </ul>
              ) : (
                <p>
                  Remaining findings count:{" "}
                  {result.remainingFindingsCount ?? afterFindings.length}
                </p>
              )}
            </>
          )}

          {failureKind === "analyzer_or_network" && (
            <>
              <h3>
                {result.status === "network_error"
                  ? "Network or server error"
                  : "Re-verification analyzer failed"}
              </h3>
              <p>
                <strong>Backend reason:</strong>{" "}
                {result.error ||
                  "Unable to complete remediation re-verification."}
              </p>
            </>
          )}

          <p className="untouched-note">Original code remains untouched.</p>
          <div className="comparison-actions">
            <button
              ref={!isSuccess ? primaryActionRef : undefined}
              type="button"
              className="primary-button"
              onClick={onDiscard}
            >
              Back to findings
            </button>
          </div>
        </div>
      )}

      {isSuccess && (
        <>
          {result.explanation && (
            <p className="remediation-explanation">{result.explanation}</p>
          )}

          <div className="comparison-grid">
            <div className="diff-section">
              <div className="diff-toolbar">
                <span>
                  {unifiedMode ? "Unified Diff" : "Side-by-Side Diff (Monaco)"}
                </span>
                <button
                  type="button"
                  className="secondary-button"
                  aria-pressed={unifiedMode}
                  onClick={() => setUnifiedMode((prev) => !prev)}
                >
                  {unifiedMode ? "Side-by-side diff" : "Unified diff"}
                </button>
              </div>

              {unifiedMode ? (
                <pre className="diff-pre" aria-label="Unified diff">
                  {(result.diff || "")
                    .split("\n")
                    .map((line, idx) => {
                      let cls = "diff-line";
                      if (line.startsWith("+") && !line.startsWith("+++"))
                        cls += " diff-add";
                      else if (line.startsWith("-") && !line.startsWith("---"))
                        cls += " diff-del";
                      else if (line.startsWith("@@")) cls += " diff-meta";
                      return (
                        <div key={idx} className={cls}>
                          {line || " "}
                        </div>
                      );
                    })}
                </pre>
              ) : (
                <div className="monaco-diff-wrapper">
                  <DiffEditor
                    height="380px"
                    language="sol"
                    original={result.originalSource || ""}
                    modified={result.patchedSource || ""}
                    keepCurrentOriginalModel={true}
                    keepCurrentModifiedModel={true}
                    options={{
                      readOnly: true,
                      renderSideBySide: true,
                      minimap: { enabled: false },
                      scrollBeyondLastLine: false,
                    }}
                    loading={
                      <SideBySideFallback
                        originalSource={result.originalSource}
                        patchedSource={result.patchedSource}
                      />
                    }
                  />
                </div>
              )}
            </div>

            <aside className="verification-panel" aria-label="Verification">
              <h3>Verification</h3>
              <dl className="verification-facts">
                <div>
                  <dt>Compiles after patch</dt>
                  <dd>{result.compilationPassed ? "yes" : "no"}</dd>
                </div>
                <div>
                  <dt>Target finding cleared (SmartShield re-scan)</dt>
                  <dd>{result.targetEliminated ? "yes" : "no"}</dd>
                </div>
                <div>
                  <dt>Remaining findings count</dt>
                  <dd>{result.remainingFindingsCount ?? afterFindings.length}</dd>
                </div>
                <div>
                  <dt>Analysis coverage (before → after)</dt>
                  <dd>
                    {result.beforeStatus ?? "unknown"} →{" "}
                    {result.afterStatus ?? "unavailable"}
                  </dd>
                </div>
              </dl>

              <h4>Findings & coverage per rule (before → after)</h4>
              <table className="verification-table">
                <thead>
                  <tr>
                    <th>Rule</th>
                    <th>Findings</th>
                    <th>Coverage</th>
                  </tr>
                </thead>
                <tbody>
                  {RULES.map((r) => {
                    const beforeCount =
                      beforeByRule[r] ??
                      beforeFindings.filter((f) => f.ruleId === r).length;
                    const afterCount =
                      afterByRule[r] ??
                      afterFindings.filter((f) => f.ruleId === r).length;
                    const beforeCov = beforeRuleMap[r] ?? "—";
                    const afterCov = afterRuleMap[r] ?? "—";
                    return (
                      <tr key={r}>
                        <td>
                          <code>{r}</code>
                        </td>
                        <td>
                          {beforeCount} → {afterCount}
                        </td>
                        <td>
                          {beforeCov} → {afterCov}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>

              <div className="new-findings-check">
                <strong>New finding IDs:</strong>{" "}
                {newFindingIds.length > 0 ? (
                  <span className="status-badge badge-warning">
                    <span aria-hidden="true">⚠</span> {newFindingIds.join(", ")}
                  </span>
                ) : (
                  <span>None</span>
                )}
              </div>
            </aside>
          </div>

          <div className="comparison-actions">
            <button
              ref={primaryActionRef}
              type="button"
              className="primary-button"
              onClick={() => onApplyPatch(result.patchedSource)}
            >
              Apply patch
            </button>
            <button
              type="button"
              className="secondary-button"
              onClick={onDiscard}
            >
              Discard
            </button>
            <button
              type="button"
              className="secondary-button"
              onClick={handleCopyDiff}
            >
              {copied ? "Copied diff" : "Copy diff"}
            </button>
          </div>
        </>
      )}
    </section>
  );
}

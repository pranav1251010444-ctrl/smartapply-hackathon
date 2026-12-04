const HONORIFICS = new Set(["mr", "mrs", "ms", "miss", "dr", "shri", "smt", "kumari"]);
const RELATION_WORDS = new Set(["s", "d", "w", "c", "o", "son", "daughter", "wife", "care", "of"]);

function nameTokens(value) {
  if (!value || typeof value !== "string") return [];
  const tokens = value
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase("en-IN")
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .split(/\s+/u)
    .filter(Boolean);
  const result = [];
  for (const token of tokens) {
    if (RELATION_WORDS.has(token)) break;
    if (!HONORIFICS.has(token)) result.push(token);
  }
  return result;
}

export function namesAgree(a, b) {
  const left = nameTokens(a);
  const right = nameTokens(b);
  if (!left.length || !right.length) return false;

  const setLeft = new Set(left);
  const setRight = new Set(right);
  if (setLeft.size === setRight.size && [...setLeft].every(token => setRight.has(token))) {
    return true;
  }

  const [short, long] = left.length <= right.length ? [left, right] : [right, left];
  if (short.length >= 3 && short.every(token => long.includes(token))) return true;
  if (short.length !== 2 || long.length < 3) return false;

  return (
    (short[0] === long[0] && short[1] === long.at(-1)) ||
    (short[0] === long.at(-1) && short[1] === long[0])
  );
}

function issueKey(field, documents = []) {
  return `${field}:${[...documents].sort().join("|")}`;
}

// Keep the UI consistent when an older backend response still labels a clear
// capitalization or first+last-name match as an issue.
export function normalizeNameMismatchPayload(data) {
  if (!data || !Array.isArray(data.comparisons)) return data;

  const normalizedKeys = new Set();
  const comparisons = data.comparisons.map(comparison => {
    const field = String(comparison.field || "").toLowerCase();
    if (!(["name", "father_name", "mother_name", "guardian_name", "spouse_name"].includes(field))) {
      return comparison;
    }
    const first = comparison.valA ?? comparison.values?.[0];
    const second = comparison.valB ?? comparison.values?.[1];
    if (!namesAgree(first, second)) return comparison;

    normalizedKeys.add(issueKey(field, [comparison.docA, comparison.docB]));
    return {
      ...comparison,
      result: "Match",
      ...(comparison.status ? { status: "match" } : {}),
      verdict: "match",
      similarity: 1,
      explanation: "Names match ignoring capitalization and omitted middle names.",
    };
  });

  if (!normalizedKeys.size) return data;

  const issues = (data.issues || []).filter(issue =>
    !normalizedKeys.has(issueKey(String(issue.field || "").toLowerCase(), issue.documents || []))
  );
  const unresolvedDocumentNames = new Set(issues.flatMap(issue => issue.documents || []));
  const documents = Array.isArray(data.documents)
    ? data.documents.map(document => {
        if (document.status !== "Mismatch") return document;
        const labels = [document.chosenOption, document.docName, document.requirement].filter(Boolean);
        return labels.some(label => unresolvedDocumentNames.has(label))
          ? document
          : { ...document, status: "Verified" };
      })
    : data.documents;
  const resultCounts = {
    matches: comparisons.filter(item => item.result === "Match").length,
    possibleMismatches: comparisons.filter(item => item.result === "Possible Mismatch").length,
    mismatches: comparisons.filter(item => item.result === "Mismatch").length,
    unableToCompare: comparisons.filter(item => item.result === "Unable to Compare").length,
  };
  const unresolved = comparisons.some(item => item.verdict === "needs_review" || item.verdict === "partial_match");
  const hasRequiredMatches = ["name", "dob"].every(field =>
    comparisons.some(item => item.field === field && item.result === "Match")
  );
  const verificationStatus = issues.length
    ? "issues_found"
    : unresolved
      ? "partially_verified"
      : hasRequiredMatches
        ? "verified"
        : "partially_verified";

  return {
    ...data,
    comparisons,
    issues,
    ...(documents ? { documents } : {}),
    issuesFound: issues.length,
    summary: { ...(data.summary || {}), totalComparisons: comparisons.length, ...resultCounts },
    verifiedFieldCount: resultCounts.matches,
    unverifiedFieldCount: comparisons.length - resultCounts.matches,
    verificationStatus,
    clean: issues.length === 0 && verificationStatus === "verified",
  };
}

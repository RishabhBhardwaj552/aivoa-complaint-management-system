const TONE_MAP = {
  critical: "critical",
  high: "critical",
  major: "major",
  medium: "major",
  minor: "minor",
  low: "minor",
};

function toneFor(label) {
  if (!label) return "neutral";
  return TONE_MAP[label.toLowerCase()] || "info";
}

export default function StatusBadge({ label, prefix }) {
  if (!label) return null;
  const tone = toneFor(label);
  return (
    <span className={`badge badge--${tone}`}>
      {prefix ? `${prefix}: ` : ""}
      {label}
    </span>
  );
}

// Only a complete, current plan can be released as a dispatch manifest.
permit (
  principal == Role::"Dispatcher",
  action == Action::"IssueManifest",
  resource is Plan
) when {
  context.current &&
  context.assigned > 0 &&
  context.remainingSites == 0 &&
  context.minimumCentiC >= context.targetCentiC &&
  context.transportPaise <= context.capPaise
};

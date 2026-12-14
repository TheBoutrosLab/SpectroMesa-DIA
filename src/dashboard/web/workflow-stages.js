// List stages in workflow order. Prefixes match output directories across releases.
const stageNames = [
  ["convert-MSData-", "Data conversion"],
  ["reconstruct-ProteomicMSMS-", "MS/MS reconstruction"],
  ["search-ProteomicDIA-", "Database search"],
  ["search-ProteomicMSMS-", "Database search"],
  ["validate-ProteomicPSM-", "PSM validation"],
  ["generate-ProteomicSpectralLibrary-", "Spectral library"],
  ["quantitate-ProteomicDIA-", "Quantitation"],
  ["qc-ProteomicDIA-", "Quality control"],
  ["ProteoVault", "ProteoVault"],
];

/** Resolve the display label and sort position for a stage directory. */
export function describeStage(name) {
  const index = stageNames.findIndex(([prefix]) => name.startsWith(prefix));
  return {
    title: stageNames[index]?.[1] || name,
    order: index < 0 ? stageNames.length : index,
  };
}

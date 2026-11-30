/* Branch illustrations: authored line drawings, drawn in currentColor so they sit on the branch colour field. */
window.ART = {
  // Organic: a phenanthrene-like fused ring skeleton with an OH and a side chain
  ORG: `<svg viewBox="0 0 160 140" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><g transform="translate(26 24)">
    <path d="M38.0,71.0 L21.5,61.5 L21.5,42.5 L38.0,33.0 L54.5,42.5 L54.5,61.5Z M70.9,71.0 L54.5,61.5 L54.5,42.5 L70.9,33.0 L87.4,42.5 L87.4,61.5Z M87.4,99.5 L70.9,90.0 L70.9,71.0 L87.4,61.5 L103.8,71.0 L103.8,90.0Z"/><path d="M26.2,56.8 L26.2,47.2 M39.8,39.3 L48.1,44.1 M48.1,59.9 L39.8,64.7 M69.1,64.7 L60.8,59.9 M82.8,47.2 L82.8,56.8 M85.6,93.2 L77.3,88.4 M77.3,72.6 L85.6,67.8 M99.2,75.7 L99.2,85.3" stroke-width="2" opacity=".8"/>
    <path d="M21.5,42.5 L5.5,51.5"/><text x="-9.5" y="56.5" font-size="13" font-weight="700" fill="currentColor" stroke="none" font-family="inherit">HO</text>
    <path d="M103.8,90.0 L118.8,81.0 L133.8,90.0"/></g></svg>`,
  // Spectroscopy: an NMR-style trace with a singlet, a doublet and a triplet over a ruler
  SPC: `<svg viewBox="0 0 160 140" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M8 112h146"/><path d="M14 112v5M34 112v5M54 112v5M74 112v5M94 112v5M114 112v5M134 112v5M154 112v5" stroke-width="1.6" opacity=".7"/>
    <path d="M8 108h18c3 0 4-62 7-62s4 62 7 62h20c2 0 3-34 5-34s3 34 5 34c2 0 3-34 5-34s3 34 5 34h18c2 0 3-20 4.5-20s2.5 20 4.5 20c2 0 3-40 4.5-40s2.5 40 4.5 40c2 0 3-20 4.5-20s2.5 20 4.5 20h12"/>
    <path d="M28 34c0-6 10-6 10 0" opacity=".7"/><path d="M118 52v-8" opacity=".7"/></svg>`,
  // Organometallic: ferrocene, two Cp rings sandwiching Fe
  OMC: `<svg viewBox="0 0 160 140" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
    <path d="M52 34l28-12 28 12-10 16H62z"/><path d="M52 106l28 12 28-12-10-16H62z"/>
    <circle cx="80" cy="70" r="13"/><text x="80" y="75" text-anchor="middle" font-size="14" font-weight="700" fill="currentColor" stroke="none" font-family="inherit">Fe</text>
    <path d="M68 50l6 8M92 50l-6 8M68 90l6-8M92 90l-6-8M80 22v4M80 118v-4" stroke-dasharray="3 4" opacity=".8"/></svg>`,
  // Inorganic: an octahedral complex ML6 with wedge and hashed bonds
  INO: `<svg viewBox="0 0 160 140" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
    <circle cx="80" cy="70" r="12"/><text x="80" y="75" text-anchor="middle" font-size="14" font-weight="700" fill="currentColor" stroke="none" font-family="inherit">M</text>
    <path d="M80 58V22M80 82v36"/><path d="M68 70H34M92 70h34"/>
    <path d="M90 78l22 18-4 4z" fill="currentColor"/><path d="M71 62l-20-16M67 64l-15-12M63 66l-10-8" stroke-width="2"/>
    <circle cx="80" cy="16" r="6"/><circle cx="80" cy="124" r="6"/><circle cx="28" cy="70" r="6"/><circle cx="132" cy="70" r="6"/><circle cx="116" cy="102" r="6"/><circle cx="46" cy="40" r="6"/></svg>`
};

export const steps = [
  { key: 'policy', question: 'Hi! What kind of health insurance policy is it?', options: [['individual', 'Individual'], ['floater', 'Family floater'], ['group', 'Group / employer'], ['senior', 'Senior citizen']] },
  { key: 'patient', question: 'Who was treated?', options: [['self', 'Me (the proposer)'], ['spouse', 'Spouse'], ['child', 'Child'], ['parent', 'Parent']] },
  { key: 'route', question: 'Is this a cashless claim or a reimbursement claim?', options: [['cashless', 'Cashless'], ['reimb', 'Reimbursement']] },
  { key: 'admission', question: 'What kind of hospitalisation was it?', options: [['planned', 'Planned'], ['emergency', 'Emergency'], ['daycare', 'Day-care procedure']] },
  { key: 'flags', question: 'Do any of these apply? Select all that fit, then tap Done.', options: [['surg', 'Surgery / implant'], ['acc', 'Accident'], ['mat', 'Maternity'], ['pre', 'Pre/post-hospital bills'], ['multi', 'Second policy']] },
  { key: 'amount', question: 'Roughly how big is the bill? Pick a range or enter an amount in INR.', options: [[30000, 'Under ₹50,000'], [75000, '₹50,000 to under ₹1 lakh'], [250000, '₹1 lakh to under ₹5 lakh'], [500000, '₹5 lakh or more']] },
  { key: 'discharge_date', question: 'When was the patient discharged? I’ll check the sample submission deadline.' },
];

export function indiaDate() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date());
  const value = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${value.year}-${value.month}-${value.day}`;
}

export function nextStep(claim) {
  return steps.find(({ key }) => (key !== 'discharge_date' || claim.route === 'reimb') && claim[key] == null);
}

export function parseAmount(text) {
  const match = text.trim().match(/^(?:₹|INR\s+)?\s*((?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?)\s*(k|thousand|l|lac|lakh|lakhs|cr|crore)?$/i);
  if (!match) return null;
  const unit = match[2]?.toLowerCase();
  const multiplier = /^(k|thousand)$/.test(unit) ? 1000 : /^(l|lac|lakh|lakhs)$/.test(unit) ? 100000 : /^(cr|crore)$/.test(unit) ? 10000000 : 1;
  const amount = Math.round(Number(match[1].replaceAll(',', '')) * multiplier);
  return amount > 0 && amount <= 1_000_000_000 ? amount : null;
}

const normalize = (text) => ` ${text.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()} `;

export function matchFilename(name, items) {
  const filename = normalize(name.replace(/\.[^.]+$/, ''));
  const ranked = items.filter((item) => item.applies).map((item) => ({
    id: item.id,
    score: Math.max(0, ...item.aliases.map((alias) => filename.includes(normalize(alias)) ? alias.length : 0)),
  })).sort((a, b) => b.score - a.score);
  return ranked[0]?.score && ranked[0].score !== ranked[1]?.score ? ranked[0].id : null;
}

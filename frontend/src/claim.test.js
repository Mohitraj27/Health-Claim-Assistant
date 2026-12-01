import assert from 'node:assert/strict';
import test from 'node:test';
import { matchFilename, nextStep, parseAmount } from './claim.js';

test('Indian currency input preserves rule thresholds and rejects ambiguous amounts', () => {
  assert.equal(parseAmount('1 lakh'), 100000);
  assert.equal(parseAmount('₹5,00,000'), 500000);
  assert.equal(parseAmount('99,999'), 99999);
  assert.equal(parseAmount('1,,000'), null);
  assert.equal(parseAmount('I paid 5 lakh'), null);
});

test('only reimbursement asks for a discharge date', () => {
  const claim = { policy: 'individual', patient: 'self', admission: 'planned', flags: [], amount: 30000 };
  assert.equal(nextStep({ ...claim, route: 'reimb' }).key, 'discharge_date');
  assert.equal(nextStep({ ...claim, route: 'cashless' }), undefined);
});

test('filename matching prefers specific active documents and rejects equal matches', () => {
  const items = [
    { id: 'R23', applies: true, aliases: ['bill', 'invoice'] },
    { id: 'R26', applies: true, aliases: ['pharmacy bills', 'invoice'] },
    { id: 'R32', applies: false, aliases: ['fir'] },
  ];
  assert.equal(matchFilename('pharmacy_bills_bill.pdf', items), 'R26');
  assert.equal(matchFilename('invoice.pdf', items), null);
  assert.equal(matchFilename('fir.pdf', items), null);
  assert.equal(matchFilename('billsmith.pdf', items), null);
});

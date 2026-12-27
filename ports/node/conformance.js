#!/usr/bin/env node
// sf-smartfallback — Node port: eligibility decision + signed hash-chained audit.
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const GENESIS = '0'.repeat(64);
const hmacHex = (keyHex, msg) =>
  crypto.createHmac('sha256', Buffer.from(keyHex, 'hex')).update(Buffer.from(msg, 'utf8')).digest('hex');
const sha256Hex = (s) => crypto.createHash('sha256').update(Buffer.from(s, 'utf8')).digest('hex');

function eligible(candPresent, candAttested, candConsent, candRegion,
                  primPresent, primConsent, primRegion, regionLocked) {
  if (!candPresent) return [0, 'unknown_target'];
  if (!primPresent) return [0, 'unknown_primary'];
  if (!candAttested) return [0, 'not_attested'];
  if (candConsent < primConsent) return [0, 'weaker_consent'];
  if (regionLocked && candRegion !== primRegion) return [0, 'region_violation'];
  return [1, 'eligible'];
}

const B = (s) => s === 'True';
const tsv = fs.readFileSync(path.join(__dirname, '..', 'conformance', 'vectors.tsv'), 'utf8');
let pass = 0, fail = 0, prev = GENESIS;
for (const line of tsv.split('\n')) {
  if (!line || line.startsWith('#')) continue;
  const f = line.split('\t');
  if (f[0] === 'ELIGIBLE') {
    const [, cp, ca, cc, cr, pp, pc, pr, locked, , wantOk, wantReason] = f;
    const [ok, reason] = eligible(B(cp), B(ca), Number(cc), cr, B(pp), Number(pc), pr, B(locked));
    if (String(ok) === wantOk && reason === wantReason) pass++;
    else { fail++; console.error(`ELIGIBLE FAIL want=${wantOk}/${wantReason} got=${ok}/${reason}`); }
  } else if (f[0] === 'AUDIT') {
    const [, secretHex, canon, , wantSig, wantHash] = f;
    const sig = hmacHex(secretHex, canon);
    const hash = sha256Hex(prev + sig);
    if (sig === wantSig && hash === wantHash) pass++;
    else { fail++; console.error(`AUDIT FAIL want=${wantSig}/${wantHash} got=${sig}/${hash}`); }
    prev = hash;
  }
}
console.log(`node: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);

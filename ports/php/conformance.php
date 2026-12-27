<?php
// sf-smartfallback — PHP port: eligibility + signed hash-chained audit.
const GENESIS = "0000000000000000000000000000000000000000000000000000000000000000";

function hmac_hex($keyHex, $msg) { return hash_hmac('sha256', $msg, hex2bin($keyHex)); }
function sha256_hex($s) { return hash('sha256', $s); }
function b($s) { return $s === 'True'; }

function eligible($cp, $ca, $cc, $cr, $pp, $pc, $pr, $locked) {
    if (!$cp) return ['0', 'unknown_target'];
    if (!$pp) return ['0', 'unknown_primary'];
    if (!$ca) return ['0', 'not_attested'];
    if ($cc < $pc) return ['0', 'weaker_consent'];
    if ($locked && $cr !== $pr) return ['0', 'region_violation'];
    return ['1', 'eligible'];
}

$path = __DIR__ . '/../conformance/vectors.tsv';
$pass = 0; $fail = 0; $prev = GENESIS;
foreach (explode("\n", file_get_contents($path)) as $line) {
    if ($line === '' || $line[0] === '#') continue;
    $f = explode("\t", $line);
    if ($f[0] === 'ELIGIBLE') {
        [$ok, $reason] = eligible(b($f[1]), b($f[2]), intval($f[3]), $f[4],
                                  b($f[5]), intval($f[6]), $f[7], b($f[8]));
        if ($ok === $f[10] && $reason === $f[11]) $pass++;
        else { $fail++; echo "ELIGIBLE FAIL want={$f[10]}/{$f[11]} got=$ok/$reason\n"; }
    } elseif ($f[0] === 'AUDIT') {
        $sig = hmac_hex($f[1], $f[2]);
        $hash = sha256_hex($prev . $sig);
        if ($sig === $f[4] && $hash === $f[5]) $pass++;
        else { $fail++; echo "AUDIT FAIL want={$f[4]}/{$f[5]} got=$sig/$hash\n"; }
        $prev = $hash;
    }
}
echo "php: $pass passed, $fail failed\n";
exit($fail > 0 ? 1 : 0);

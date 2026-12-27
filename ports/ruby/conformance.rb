#!/usr/bin/env ruby
# sf-smartfallback — Ruby port: eligibility + signed hash-chained audit.
require "openssl"
require "digest"

GENESIS = "0" * 64

def hmac_hex(key_hex, msg)
  OpenSSL::HMAC.hexdigest("SHA256", [key_hex].pack("H*"), msg)
end
def sha256_hex(s) = Digest::SHA256.hexdigest(s)
def b(s) = s == "True"

def eligible(cp, ca, cc, cr, pp, pc, pr, locked)
  return ["0", "unknown_target"]   unless cp
  return ["0", "unknown_primary"]  unless pp
  return ["0", "not_attested"]     unless ca
  return ["0", "weaker_consent"]   if cc < pc
  return ["0", "region_violation"] if locked && cr != pr
  ["1", "eligible"]
end

path = File.join(__dir__, "..", "conformance", "vectors.tsv")
pass = 0; fail = 0; prev = GENESIS
File.read(path).each_line do |line|
  line = line.chomp
  next if line.empty? || line.start_with?("#")
  f = line.split("\t", -1)
  case f[0]
  when "ELIGIBLE"
    ok, reason = eligible(b(f[1]), b(f[2]), f[3].to_i, f[4], b(f[5]), f[6].to_i, f[7], b(f[8]))
    if ok == f[10] && reason == f[11] then pass += 1
    else fail += 1; warn "ELIGIBLE FAIL want=#{f[10]}/#{f[11]} got=#{ok}/#{reason}" end
  when "AUDIT"
    sig = hmac_hex(f[1], f[2])
    hash = sha256_hex(prev + sig)
    if sig == f[4] && hash == f[5] then pass += 1
    else fail += 1; warn "AUDIT FAIL want=#{f[4]}/#{f[5]} got=#{sig}/#{hash}" end
    prev = hash
  end
end
puts "ruby: #{pass} passed, #{fail} failed"
exit(fail > 0 ? 1 : 0)

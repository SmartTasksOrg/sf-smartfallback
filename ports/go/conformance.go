// sf-smartfallback — Go port: eligibility + signed hash-chained audit.
package main

import (
	"bufio"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

const genesis = "0000000000000000000000000000000000000000000000000000000000000000"

func hmacHex(keyHex, msg string) string {
	key, _ := hex.DecodeString(keyHex)
	m := hmac.New(sha256.New, key)
	m.Write([]byte(msg))
	return hex.EncodeToString(m.Sum(nil))
}
func sha256Hex(s string) string {
	h := sha256.Sum256([]byte(s))
	return hex.EncodeToString(h[:])
}

func eligible(cp, ca bool, cc int, cr string, pp bool, pc int, pr string, locked bool) (int, string) {
	if !cp {
		return 0, "unknown_target"
	}
	if !pp {
		return 0, "unknown_primary"
	}
	if !ca {
		return 0, "not_attested"
	}
	if cc < pc {
		return 0, "weaker_consent"
	}
	if locked && cr != pr {
		return 0, "region_violation"
	}
	return 1, "eligible"
}

func b(s string) bool { return s == "True" }

func main() {
	dir, _ := os.Getwd()
	fh, err := os.Open(filepath.Join(dir, "..", "conformance", "vectors.tsv"))
	if err != nil {
		fmt.Println(err)
		os.Exit(2)
	}
	defer fh.Close()
	pass, fail := 0, 0
	prev := genesis
	sc := bufio.NewScanner(fh)
	sc.Buffer(make([]byte, 1024*1024), 1024*1024)
	for sc.Scan() {
		line := sc.Text()
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		f := strings.Split(line, "\t")
		switch f[0] {
		case "ELIGIBLE":
			cc, _ := strconv.Atoi(f[3])
			pc, _ := strconv.Atoi(f[6])
			ok, reason := eligible(b(f[1]), b(f[2]), cc, f[4], b(f[5]), pc, f[7], b(f[8]))
			if strconv.Itoa(ok) == f[10] && reason == f[11] {
				pass++
			} else {
				fail++
				fmt.Printf("ELIGIBLE FAIL want=%s/%s got=%d/%s\n", f[10], f[11], ok, reason)
			}
		case "AUDIT":
			sig := hmacHex(f[1], f[2])
			hash := sha256Hex(prev + sig)
			if sig == f[4] && hash == f[5] {
				pass++
			} else {
				fail++
				fmt.Printf("AUDIT FAIL want=%s/%s got=%s/%s\n", f[4], f[5], sig, hash)
			}
			prev = hash
		}
	}
	fmt.Printf("go: %d passed, %d failed\n", pass, fail)
	if fail > 0 {
		os.Exit(1)
	}
}

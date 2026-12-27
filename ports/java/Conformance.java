// sf-smartfallback — Java port: eligibility + signed hash-chained audit.
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class Conformance {
    static final String GENESIS = "0".repeat(64);

    static byte[] unhex(String s) {
        byte[] b = new byte[s.length() / 2];
        for (int i = 0; i < b.length; i++)
            b[i] = (byte) Integer.parseInt(s.substring(2*i, 2*i+2), 16);
        return b;
    }
    static String hex(byte[] b) {
        StringBuilder sb = new StringBuilder();
        for (byte x : b) sb.append(String.format("%02x", x));
        return sb.toString();
    }
    static String hmacHex(String keyHex, String msg) throws Exception {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(unhex(keyHex), "HmacSHA256"));
        return hex(m.doFinal(msg.getBytes(StandardCharsets.UTF_8)));
    }
    static String sha256Hex(String s) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8)));
    }
    static boolean b(String s) { return s.equals("True"); }

    static String[] eligible(boolean cp, boolean ca, int cc, String cr,
                             boolean pp, int pc, String pr, boolean locked) {
        if (!cp) return new String[]{"0", "unknown_target"};
        if (!pp) return new String[]{"0", "unknown_primary"};
        if (!ca) return new String[]{"0", "not_attested"};
        if (cc < pc) return new String[]{"0", "weaker_consent"};
        if (locked && !cr.equals(pr)) return new String[]{"0", "region_violation"};
        return new String[]{"1", "eligible"};
    }

    public static void main(String[] args) throws Exception {
        Path path = Paths.get(System.getProperty("user.dir"), "..", "conformance", "vectors.tsv");
        int pass = 0, fail = 0;
        String prev = GENESIS;
        for (String line : Files.readAllLines(path)) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] f = line.split("\t", -1);
            if (f[0].equals("ELIGIBLE")) {
                String[] r = eligible(b(f[1]), b(f[2]), Integer.parseInt(f[3]), f[4],
                                      b(f[5]), Integer.parseInt(f[6]), f[7], b(f[8]));
                if (r[0].equals(f[10]) && r[1].equals(f[11])) pass++;
                else { fail++; System.out.println("ELIGIBLE FAIL want=" + f[10] + "/" + f[11] + " got=" + r[0] + "/" + r[1]); }
            } else if (f[0].equals("AUDIT")) {
                String sig = hmacHex(f[1], f[2]);
                String hash = sha256Hex(prev + sig);
                if (sig.equals(f[4]) && hash.equals(f[5])) pass++;
                else { fail++; System.out.println("AUDIT FAIL want=" + f[4] + "/" + f[5] + " got=" + sig + "/" + hash); }
                prev = hash;
            }
        }
        System.out.println("java: " + pass + " passed, " + fail + " failed");
        System.exit(fail > 0 ? 1 : 0);
    }
}

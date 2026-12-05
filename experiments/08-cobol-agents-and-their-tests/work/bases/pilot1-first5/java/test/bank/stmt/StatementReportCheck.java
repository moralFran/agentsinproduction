package bank.stmt;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Integration check across the COBOL/Java boundary: reads the STMT file that POSTTXN wrote, with the Java
 * StatementReader, and compares what Java sees with the control totals that EODCLOSE wrote in REPORT.
 * If the two sides disagree on the layout, the counts or sums stop matching.
 * Usage: java bank.stmt.StatementReportCheck <STMT> <REPORT>
 */
public final class StatementReportCheck {
    public static void main(String[] args) throws IOException {
        List<StatementLine> lines = StatementReader.read(Path.of(args[0]));
        List<String> report = Files.readAllLines(Path.of(args[1]), StandardCharsets.US_ASCII);
        int failures = 0;
        failures += compare(lines, report, 'C', "CREDITS");
        failures += compare(lines, report, 'D', "DEBITS");
        if (failures > 0) {
            System.out.println("StatementReportCheck: " + failures + " mismatch(es) in " + args[0]);
            System.exit(1);
        }
        System.out.println("StatementReportCheck: ok (" + lines.size() + " statement lines)");
    }

    private static int compare(List<StatementLine> lines, List<String> report, char type, String label) {
        long count = lines.stream().filter(l -> l.type() == type).count();
        BigDecimal sum = lines.stream().filter(l -> l.type() == type).map(StatementLine::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        for (String r : report) {
            if (r.length() >= 46 && r.substring(0, 20).trim().equals(label)) {
                long rc = Long.parseLong(r.substring(20, 29));
                BigDecimal rv = new BigDecimal(r.substring(29, 46).replace("+", ""));
                if (rc != count || rv.compareTo(sum) != 0) {
                    System.out.println("MISMATCH " + label + ": statement " + count + " / " + sum
                            + ", report " + rc + " / " + rv);
                    return 1;
                }
                return 0;
            }
        }
        System.out.println("MISSING report line " + label);
        return 1;
    }
}

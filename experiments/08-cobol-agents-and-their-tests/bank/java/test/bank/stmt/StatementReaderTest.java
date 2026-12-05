package bank.stmt;

import java.math.BigDecimal;
import java.time.LocalDate;

/** Contract tests for StatementReader. Run with tests/run_java.sh; no test framework needed. */
public final class StatementReaderTest {
    private static int failures = 0;

    public static void main(String[] args) {
        String line = "1000000123202701300001C000000123456BRL000000098765420270130";
        StatementLine s = StatementReader.parse(line);
        check("account", s.account(), "1000000123");
        check("id", s.id(), "202701300001");
        check("type", s.type(), 'C');
        check("amount", s.amount(), new BigDecimal("1234.56"));
        check("currency", s.currency(), "BRL");
        check("balance", s.balanceAfter(), new BigDecimal("9876.54"));
        check("date", s.date(), LocalDate.of(2027, 1, 30));
        if (failures > 0) {
            System.out.println("StatementReaderTest: " + failures + " failure(s)");
            System.exit(1);
        }
        System.out.println("StatementReaderTest: ok");
    }

    private static void check(String what, Object got, Object want) {
        boolean same = (got instanceof BigDecimal g && want instanceof BigDecimal w) ? g.compareTo(w) == 0 : got.equals(want);
        if (!same) {
            failures++;
            System.out.println("FAIL " + what + ": got " + got + ", want " + want);
        }
    }
}

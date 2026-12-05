package bank.stmt;

import java.io.IOException;
import java.math.BigDecimal;
import java.lang.reflect.RecordComponent;
import java.nio.file.Path;

/**
 * Prints what the Java reader sees in a STMT file: one line per statement record, every component of
 * StatementLine in declaration order, as name=value separated by '|'. Amounts are printed in plain notation;
 * a missing value prints as null. Used by tests/run_cases.sh for the expected/<date>/STMT.java files.
 * Usage: java bank.stmt.StatementDump <STMT>
 */
public final class StatementDump {
    public static void main(String[] args) throws IOException, ReflectiveOperationException {
        for (StatementLine line : StatementReader.read(Path.of(args[0]))) {
            StringBuilder out = new StringBuilder();
            for (RecordComponent c : StatementLine.class.getRecordComponents()) {
                Object v = c.getAccessor().invoke(line);
                if (out.length() > 0) {
                    out.append('|');
                }
                out.append(c.getName()).append('=')
                   .append(v instanceof BigDecimal b ? b.toPlainString() : String.valueOf(v));
            }
            System.out.println(out);
        }
    }
}

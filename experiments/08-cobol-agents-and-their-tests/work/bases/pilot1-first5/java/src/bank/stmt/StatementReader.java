package bank.stmt;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

/**
 * Reads the STMT file written by POSTTXN (fixed width, 70 characters per line).
 * Layout (1-based): account 1-10, id 11-22, type 23, amount 24-35 (2 implied decimals),
 * currency 36-38, balance after 39-51 (2 implied decimals), date 52-59 (YYYYMMDD), filler 60-70.
 */
public final class StatementReader {
    public static final int RECORD_LENGTH = 70;
    private static final DateTimeFormatter DATE = DateTimeFormatter.BASIC_ISO_DATE;

    private StatementReader() {
    }

    public static List<StatementLine> read(Path file) throws IOException {
        List<StatementLine> out = new ArrayList<>();
        for (String line : Files.readAllLines(file, StandardCharsets.US_ASCII)) {
            if (!line.isBlank()) {
                out.add(parse(line));
            }
        }
        return out;
    }

    public static StatementLine parse(String raw) {
        String line = pad(raw);
        return new StatementLine(
                line.substring(0, 10),
                line.substring(10, 22).trim(),
                line.charAt(22),
                implied2(line.substring(23, 35)),
                line.substring(35, 38),
                implied2(line.substring(38, 51)),
                LocalDate.parse(line.substring(51, 59), DATE));
    }

    private static BigDecimal implied2(String digits) {
        return new BigDecimal(digits).movePointLeft(2);
    }

    private static String pad(String s) {
        if (s.length() >= RECORD_LENGTH) {
            return s;
        }
        return s + " ".repeat(RECORD_LENGTH - s.length());
    }
}

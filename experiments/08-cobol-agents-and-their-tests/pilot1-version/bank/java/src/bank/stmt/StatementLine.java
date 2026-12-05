package bank.stmt;

import java.math.BigDecimal;
import java.time.LocalDate;

/** One line of the STMT file: a posted transaction and the account balance right after it. */
public record StatementLine(String account, String id, char type, BigDecimal amount, String currency,
                            BigDecimal balanceAfter, LocalDate date) {
}

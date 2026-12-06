package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

/** Symbol names and subject IDs from frozen data still find their drawing. */
public final class SymbolsTest {
  @Test
  public void theOldLanguageNameFindsTheLanguageSymbol() {
    assertEquals(R.drawable.symbol_language, Symbols.named("french"));
    assertEquals(R.drawable.symbol_language, Symbols.named("language"));
    assertEquals(R.drawable.symbol_language, Symbols.forSubject("french"));
    assertEquals(0, Symbols.named("science"));
  }
}

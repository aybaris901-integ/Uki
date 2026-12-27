package online.getuki.core;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class BatteryTempTest {
    @Test
    public void staleValueReadsAsNaN() {
        BatteryTemp b = new BatteryTemp();
        assertNull(b.get(0));
        b.onReading(33.5, 100, false);
        assertEquals(33.5, b.get(400), 0);
        assertTrue(Double.isNaN(b.get(401)));
        b.onReading(33.5, 500, false); // the same number from a new broadcast is a measurement again
        assertEquals(33.5, b.get(800), 0);
    }

    @Test
    public void stickyBroadcastIsTrustedBrieflyAndNeverRefreshes() {
        BatteryTemp b = new BatteryTemp();
        b.onReading(30, 0, true);
        assertEquals(30, b.get(90), 0);
        assertTrue(Double.isNaN(b.get(91)));
        b.onReading(31, 1000, true);
        assertTrue(Double.isNaN(b.get(1000)));
    }
}

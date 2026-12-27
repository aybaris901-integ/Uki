package online.getuki.core;

/**
 * Battery temperature with an age. Some phones stop publishing it when the battery is full and the screen is off
 * (Samsung A50, Android 11, night of 2026-12-26: the same value for 171 minutes under load), while the sticky
 * broadcast keeps returning the old number. A value nobody refreshed is not a measurement: after {@link #STALE_S} it
 * reads as NaN, which the governor treats as hot (duty of the "severe" level) and the log writes as missing.
 */
public final class BatteryTemp {
    /** While the sensor was live on that phone it changed at least every 2 minutes. [PROPOSAL] */
    public static final double STALE_S = 300.0;
    /** A sticky broadcast has an unknown age: trust it only briefly. */
    public static final double INITIAL_TRUST_S = 90.0;

    private Double tempC;
    private double freshUntilS = Double.NEGATIVE_INFINITY;

    public synchronized void onReading(double tempC, double nowS, boolean initialSticky) {
        if (!Double.isFinite(tempC)) {
            return;
        }
        if (initialSticky && this.tempC != null) {
            return; // an old broadcast never refreshes a value we already track
        }
        this.tempC = tempC;
        this.freshUntilS = nowS + (initialSticky ? INITIAL_TRUST_S : STALE_S);
    }

    /** null = never reported (the governor has no guard then); NaN = reported once but stale. */
    public synchronized Double get(double nowS) {
        if (tempC == null) {
            return null;
        }
        return nowS <= freshUntilS ? tempC : Double.NaN;
    }
}

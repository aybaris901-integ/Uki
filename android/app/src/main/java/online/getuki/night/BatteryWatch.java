package online.getuki.night;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.SystemClock;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import online.getuki.core.BatteryTemp;

/**
 * Live battery temperature for one night. Listens to battery broadcasts to know how old the last value is and, where
 * the firmware lets apps read it, polls the kernel's battery sensor directly (many phones forbid that).
 */
final class BatteryWatch extends BroadcastReceiver {
    private final Context ctx;
    private final BatteryTemp temp = new BatteryTemp();
    private final List<File> sysfs = new ArrayList<>();
    private double lastS = Double.NaN;

    BatteryWatch(Context ctx) {
        this.ctx = ctx.getApplicationContext();
    }

    void start() {
        List<File> found = new ArrayList<>();
        found.add(new File("/sys/class/power_supply/battery/temp"));
        File[] zones = new File("/sys/class/thermal").listFiles((d, n) -> n.startsWith("thermal_zone"));
        if (zones != null) {
            for (File z : zones) {
                String type = text(new File(z, "type"));
                if (type != null && type.toLowerCase(Locale.ROOT).contains("batt")) {
                    found.add(new File(z, "temp"));
                }
            }
        }
        for (File f : found) {
            if (celsius(f) != null) {
                sysfs.add(f);
            }
        }
        ctx.registerReceiver(this, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
    }

    void stop() {
        ctx.unregisterReceiver(this);
    }

    private static double nowS() {
        return SystemClock.elapsedRealtime() / 1000.0;
    }

    @Override
    public void onReceive(Context c, Intent i) {
        int tenths = i.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Integer.MIN_VALUE);
        if (tenths != Integer.MIN_VALUE) {
            boolean sticky = isInitialStickyBroadcast();
            temp.onReading(tenths / 10.0, nowS(), sticky);
            if (!sticky) {
                lastS = nowS();
            }
        }
    }

    /** null = the phone never reported it; NaN = it stopped reporting. */
    Double read() {
        for (File f : sysfs) {
            Double t = celsius(f);
            if (t != null) {
                return t;
            }
        }
        return temp.get(nowS());
    }

    String describe() {
        if (!sysfs.isEmpty()) {
            return "прямой";
        }
        return Double.isNaN(lastS) ? "ждём обновления" : String.format(Locale.ROOT, "обновлён %.0f мин назад",
                (nowS() - lastS) / 60);
    }

    private static String text(File f) {
        try {
            return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).trim();
        } catch (IOException | SecurityException e) {
            return null; // not readable for apps on this firmware
        }
    }

    /** Kernel drivers use °C, 0.1 °C or 0.001 °C; anything outside 5..90 °C is not a battery reading. */
    private static Double celsius(File f) {
        String s = text(f);
        if (s == null) {
            return null;
        }
        try {
            double v = Long.parseLong(s);
            v = v > 1000 ? v / 1000 : v > 90 ? v / 10 : v;
            return v >= 5 && v <= 90 ? v : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }
}

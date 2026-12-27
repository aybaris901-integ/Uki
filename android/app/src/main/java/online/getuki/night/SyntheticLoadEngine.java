package online.getuki.night;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

/**
 * Sustained CPU load shaped like a training step: vectorized float matrix products on {@code threads} threads plus a
 * pass over main memory, in native code ({@code cpp/load.c}). It trains nothing. It exists to measure heat, governor
 * behaviour, OS kills and a 6-hour night on a real phone before the trainer is ported. The first version was plain
 * Java and used a small part of the CPU, so its nights understate heat ("synthetic-load" vs "synthetic-load-v2").
 * "Tokens" are a nominal 256 per step; nights are marked synthetic and Gate 2 never counts them.
 */
final class SyntheticLoadEngine implements Engine {
    static final long TOKENS_PER_STEP = 256;
    private static final int REPS = 8;
    private static final int STREAM_FLOATS = 4 << 20; // 16 MB per thread, larger than any phone cache
    private final int threads;
    private final int n; // matrix side; ~2 n^3 flops per product
    private ExecutorService pool;
    private long[] work;
    private File dir;
    private long steps;
    private volatile float sink;

    SyntheticLoadEngine(int threads, int n) {
        if (threads < 1 || threads > 16 || n < 32 || n > 1024 || n % 16 != 0) {
            throw new IllegalArgumentException("threads 1..16, n 32..1024 and a multiple of 16");
        }
        this.threads = threads;
        this.n = n;
    }

    @Override
    public String modelStep() {
        return "synthetic-load-v2";
    }

    @Override
    public boolean synthetic() {
        return true;
    }

    @Override
    public void open(File dir) throws IOException {
        this.dir = dir;
        if (!dir.isDirectory() && !dir.mkdirs()) {
            throw new IOException("cannot create " + dir);
        }
        File f = new File(dir, "steps.txt");
        steps = f.exists() ? Long.parseLong(new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).trim()) : 0;
        pool = Executors.newFixedThreadPool(threads);
        work = new long[threads];
        for (int t = 0; t < threads; t++) {
            work[t] = create(n, STREAM_FLOATS);
            if (work[t] == 0) {
                throw new IOException("не хватило памяти для нагрузки");
            }
        }
    }

    @Override
    public long step() throws IOException {
        List<Future<?>> fs = new ArrayList<>();
        for (int t = 0; t < threads; t++) {
            final long h = work[t];
            fs.add(pool.submit(() -> {
                sink = work(h, REPS);
            }));
        }
        try {
            for (Future<?> f : fs) {
                f.get();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException("interrupted", e);
        } catch (java.util.concurrent.ExecutionException e) {
            throw new IOException("step failed", e);
        }
        steps++;
        return TOKENS_PER_STEP;
    }

    static {
        System.loadLibrary("ukiload");
    }

    private static native long create(int n, int streamFloats);

    private static native float work(long handle, int reps);

    private static native void destroy(long handle);

    @Override
    public void checkpoint() throws IOException {
        File tmp = new File(dir, "steps.txt.tmp");
        Files.write(tmp.toPath(), Long.toString(steps).getBytes(StandardCharsets.UTF_8));
        if (!tmp.renameTo(new File(dir, "steps.txt"))) {
            throw new IOException("checkpoint rename failed");
        }
    }

    @Override
    public void close() {
        if (pool != null) {
            pool.shutdown();
            boolean idle = false;
            try {
                idle = pool.awaitTermination(30, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            if (!idle) {
                return; // a worker may still use the buffers: leak them rather than free memory in use
            }
        }
        if (work != null) {
            for (long h : work) {
                if (h != 0) {
                    destroy(h);
                }
            }
            work = null;
        }
    }
}

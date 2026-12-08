package android.os;
import java.util.concurrent.LinkedBlockingQueue;
public class Handler {
    public static final LinkedBlockingQueue<Runnable> callbacks = new LinkedBlockingQueue<>();
    public Handler(Looper ignored) {}
    public boolean post(Runnable callback) { return callbacks.offer(callback); }
}

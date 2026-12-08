package android.util;

import java.util.LinkedHashMap;
import java.util.Map;

/** Minimal test-only SparseArray shim for exercising the actual hook helper on a host JVM. */
public class SparseArray<E> implements Cloneable {
    private final LinkedHashMap<Integer, E> values = new LinkedHashMap<>();
    public E get(int key) { return values.get(key); }
    public void put(int key, E value) { values.put(key, value); }
    @Override public SparseArray<E> clone() {
        SparseArray<E> copy = new SparseArray<>();
        for (Map.Entry<Integer, E> item : values.entrySet()) copy.put(item.getKey(), item.getValue());
        return copy;
    }
}
